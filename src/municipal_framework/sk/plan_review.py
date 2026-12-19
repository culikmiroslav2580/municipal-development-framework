"""Offline screening of the Handlová amendment proposal, separate from legal capacity."""

import argparse
import json
import re
from importlib.resources import files
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from pypdf import PdfReader

from .housing_analysis import canonical, digest


def proposed(text):
    blocks = re.findall(r"FPB\s+(\d+-\d+-\d+)\s+IBV\b", text)
    expected = {"6-2-24"} | {f"9-1-{i}" for i in range(52, 68) if i != 60}
    if set(blocks) != expected or len(blocks) != len(expected):
        raise ValueError("Check proposal page 16")
    return blocks


def network_inputs(blocks, water, power):
    """Design assumptions only. Never impute demand for a missing block."""
    residents = re.findall(r"\b(\d+-\d+-\d+)\s+(\d+)\s+\d+,", water)
    units = re.findall(r"(\d+-\d+-\d+)\s+Bývanie\s*-IBV\s+(\d+)\s+b\s+x", power)
    for rows in (residents, units):
        if not rows or len(dict(rows)) != len(rows) or not set(dict(rows)) <= set(blocks):
            raise ValueError("Check network table rows")
    population = {k: int(v) for k, v in residents}
    dwellings = {k: int(v) for k, v in units}
    return dict(
        water_residents_p21={k: population.get(k) for k in blocks},
        power_units_p23={k: dwellings.get(k) for k in blocks},
        missing_water=sorted(set(blocks) - population.keys()),
        missing_power=sorted(set(blocks) - dwellings.keys()),
        listed_power_units=sum(dwellings.values()),
        listed_water_residents=sum(population.values()),
    )


def checked(archive, pins):
    names = archive.namelist()
    for name, pin in pins.items():
        if names.count(name) != 1:
            raise ValueError("Missing or repeated attachment")
        raw = archive.read(name)
        if digest(raw) != pin:
            raise ValueError("Changed attachment")
        yield name, raw


def footprint(page):
    from shapely.geometry import Polygon

    def area(view):
        x, y, u, v = view["/BBox"]
        return (u - x) * (v - y)

    view = max(page["/VP"], key=area)
    measure = view["/Measure"]
    pts = measure["/GPTS"]
    if measure["/Subtype"] != "/GEO" or len(pts) != 8:
        raise ValueError("Invalid geographic viewport")
    geom = Polygon([(float(x), float(y)) for y, x in zip(pts[::2], pts[1::2], strict=True)])
    if (
        not geom.is_valid
        or geom.is_empty
        or not all(48 < y < 49 and 18 < x < 19 for x, y in geom.exterior.coords)
    ):
        raise ValueError("Unexpected map location")
    return geom


def review(path, boundary):
    import geopandas as gpd
    import shapely as sh

    assets = files("municipal_framework").joinpath("assets")
    pins = json.loads(assets.joinpath("sk-zad4.json").read_bytes())
    city_pin = json.loads(assets.joinpath("sk-housing.json").read_bytes())["obec.gml"]
    raw = boundary.read_bytes()
    if digest(canonical("obec.gml", raw)) != city_pin["content_sha256"]:
        raise ValueError("Changed boundary")
    city = gpd.read_file(raw)
    if len(city) != 1 or city.crs.to_epsg() != 5514 or str(city.iloc[0]["Číslo_obce"]) != "513997":
        raise ValueError("Wrong boundary")
    shapes = {}
    blocks = []
    with ZipFile(path) as archive:
        for name, data in checked(archive, pins["members"]):
            if "regulativ" in name:
                shapes[name[-6:-4]] = footprint(PdfReader(BytesIO(data)).pages[0])
            elif "sprievodna" in name:
                pages = PdfReader(BytesIO(data)).pages
                blocks = proposed(pages[15].extract_text())
                networks = network_inputs(
                    blocks, pages[20].extract_text(), pages[22].extract_text()
                )
    if len(shapes) != 19 or not blocks:
        raise ValueError("Incomplete map series")
    projected = gpd.GeoSeries(list(shapes.values()), crs=4326).to_crs(5514)
    geom = city.geometry.iloc[0]
    ratio = sh.union_all(projected).intersection(geom).area / geom.area
    return dict(
        status="partial",
        municipality="513997",
        edition="ZaD4 proposal",
        adoption="unverified",
        proposed_ibv=blocks,
        design_inputs=networks,
        selector="B.3.2.2 p.16",
        sheets=sorted(shapes),
        approx_map_extent_pct=round(100 * ratio, 2),
        verified_zone_coverage=None,
        available_units=None,
        boundary_sha256=city_pin["content_sha256"],
        sources=pins,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("boundary", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            review(args.archive, args.boundary), sort_keys=True, ensure_ascii=False, indent=2
        )
    )


if __name__ == "__main__":
    main()

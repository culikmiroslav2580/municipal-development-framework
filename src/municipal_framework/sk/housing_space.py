"""Measure coverage separately in each register. Never distribute parcel features."""

import json

ZONES = {"815608": "Handlová", "838501": "Morovno", "841803": "Nová Lehota"}


def features(data):
    if data["crs"]["properties"]["name"] != "urn:ogc:def:crs:EPSG::4326":
        raise ValueError("Unexpected parcel CRS")
    if len(data["features"]) != data["numberReturned"]:
        raise ValueError("Short page")
    return data["features"]


def parcels(read, names, register):
    from shapely.geometry import shape

    seen = set()
    selected = []
    references = set()
    total = None
    for name in names:
        data = json.loads(read(name))
        if total is not None and total != data["numberMatched"]:
            raise ValueError("Changing page count")
        total = data["numberMatched"]
        for item in features(data):
            key = item["properties"]["inspireId"]["localId"]
            if item["id"] in seen or not key.endswith("." + register):
                raise ValueError("Duplicate or incompatible parcel")
            seen.add(item["id"])
            zone = key.split("_")[0]
            if zone in ZONES:
                references.add(key)
                selected.append(shape(item["geometry"]))
    if not selected or len(seen) != total:
        raise ValueError("Incomplete register")
    return selected, len(references)


def coverage(polygons, boundary):
    import shapely as sh

    if not boundary.is_valid or boundary.area <= 0:
        raise ValueError("Invalid municipality")
    valid = sh.is_valid(polygons) & ~sh.is_empty(polygons) & (sh.area(polygons) > 0)
    good = [p for p, v in zip(polygons, valid, strict=True) if v]
    if not good:
        raise ValueError("No valid polygons")
    union = sh.union_all(good)
    inside = union.intersection(boundary).area
    return dict(
        count=len(polygons),
        excluded=len(polygons) - len(good),
        overlap_m2=round(max(0, sum(sh.area(good)) - union.area), 2),
        outside_m2=round(union.area - inside, 2),
        coverage_pct=round(100 * inside / boundary.area, 5),
    ), union


def spatial(read, pins):
    import geopandas as gpd
    from shapely.geometry import shape

    city = gpd.read_file(read("obec.gml"))
    if (
        len(city) != 1
        or city.crs.to_epsg() != 5514
        or str(city.iloc[0]["Číslo_obce"]) != "513997"
        or city.iloc[0]["Názov_obce"] != "Handlová"
    ):
        raise ValueError("Invalid municipality or CRS")
    boundary = city.geometry.iloc[0]
    result = dict(
        crs="EPSG:5514",
        municipal_area_m2=round(boundary.area, 2),
        registry_area_m2=int(city.iloc[0]["Výmera_z_registra"]),
        zones=ZONES,
    )
    unions = []
    for prefix, register in (("cp", "C"), ("cp_uo", "E")):
        zones = {}
        page = json.loads(read(prefix + "Zone.json"))
        if page["numberMatched"] != page["numberReturned"]:
            raise ValueError("Incomplete zones")
        for item in features(page):
            props = item["properties"]
            key = props["inspireId"]["localId"]
            if key in ZONES:
                if key in zones or props["label"] != ZONES[key]:
                    raise ValueError("Zone mismatch")
                zones[key] = shape(item["geometry"])
        if zones.keys() != ZONES.keys():
            raise ValueError("Missing zone")
        names = sorted(n for n in pins if n.startswith(prefix + "-"))
        plots, refs = parcels(read, names, register)
        result[register + "_unique_references"] = refs
        for label, geoms in (("zones", list(zones.values())), ("parcels", plots)):
            projected = gpd.GeoSeries(geoms, crs=4326).to_crs(5514)
            stats, union = coverage(projected, boundary)
            result[register + "_" + label] = stats
            if label == "parcels":
                unions.append(union)
    result["shared_ce_m2"] = round(unions[0].intersection(unions[1]).intersection(boundary).area, 2)
    return result

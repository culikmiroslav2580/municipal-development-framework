"""Public census and RÚIAN housing attributes with explicit units and missingness."""

import csv
import re
from collections import Counter, defaultdict
from io import TextIOWrapper
from xml.etree import ElementTree
from zipfile import ZipFile

from shapely import Point, Polygon, union_all


def number(value):
    if not value or value.strip() in {"-", ".", "x", "X", "NA"}:
        return None
    if not re.fullmatch(r"[0-9]+(?:\.0+)?", value.strip()):
        raise ValueError(f"Unexpected count representation {value!r}")
    return int(value.split(".")[0])


def attribute_row(
    code, source, unit, metric, group, value, *, part="", denominator=None, status="observed"
):
    return dict(
        municipality_code=code,
        settlement_part_code=part,
        source_id=source,
        unit=unit,
        indicator=metric,
        category=group,
        value=value,
        denominator=denominator,
        evidence_status="unknown" if value is None else status,
    )


def census_age_2021(path, codes, buildings=False):
    totals = defaultdict(list)
    source = "census_2021_building_age" if buildings else "census_2021_dwelling_age"
    rule, type_field, unit = (
        ("2409", "druh_txt", "occupied_building")
        if buildings
        else ("2607", "druhdomu_txt", "occupied_dwelling")
    )
    geography = {("43", c) for c in codes} | {("97", "19")}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            code = row["uzemi_kod"]
            if (row["uzemi_cis"], code) not in geography:
                continue
            if row["ukaz_kod"] != rule or row["sldb_datum"] != "2021-03-26":
                raise ValueError("Unexpected 2021 census housing indicator or vintage")
            group = row[type_field] or "all"
            totals[code, group].append((row["obdobi_txt"], number(row["hodnota"])))
    for (code, group), cells in sorted(totals.items()):
        if len(cells) != 10 or len({band for band, _ in cells}) != 10:
            raise ValueError(f"Incomplete 2021 census period dimensions for {code}/{group}")
        counts = [n for _, n in cells if n is not None]
        denominator = sum(counts) if len(counts) == len(cells) else None
        for period, count in cells:
            yield {
                **attribute_row(
                    code,
                    source,
                    unit,
                    "construction_or_major_reconstruction_period",
                    period,
                    count,
                    denominator=denominator,
                ),
                "building_type": group,
            }


CENSUS_2011_AGE = {
    "717": "1919 a dříve",
    "718": "1920-1970",
    "719": "1971-1980",
    "7110": "1981-1990",
    "7111": "1991-2000",
    "7112": "2001-2011",
}
CENSUS_TYPES = {
    "1": "all",
    "2": "Rodinné domy",
    "3": "Bytové domy",
    "4": "Ostatní budovy (bez rodinných a bytových domů)",
}
CENSUS_2011_DWELLINGS = {
    "811": ("occupancy", "occupied"),
    "812": ("tenure", "owner_of_building"),
    "813": ("tenure", "owner_of_dwelling"),
    "814": ("tenure", "rental"),
    "815": ("tenure", "cooperative"),
    "816": ("habitable_rooms_2011", "1"),
    "817": ("habitable_rooms_2011", "2"),
    "818": ("habitable_rooms_2011", "3"),
    "819": ("habitable_rooms_2011", "4"),
    "8110": ("habitable_rooms_2011", "5+"),
}


def census_houses_2011(path, codes):
    characteristics, ages = [], []
    source = "census_2011_houses_dwellings"
    geography = {("43", c) for c in codes} | {("97", "19")}
    with (
        ZipFile(path) as archive,
        TextIOWrapper(archive.open("SLDB_DOMYBYTY.CSV"), encoding="cp1250") as stream,
    ):
        for row in csv.DictReader(stream):
            code = row["uzkod"]
            if (row["uzcis"], code) not in geography:
                continue
            for suffix, building_type in CENSUS_TYPES.items():
                occupied = number(row[f"vse712{suffix}"])
                bands = {
                    period: number(row[f"vse{key}{suffix}"])
                    for key, period in CENSUS_2011_AGE.items()
                }
                if occupied is not None and all(n is not None for n in bands.values()):
                    residual = occupied - sum(bands.values())
                    if residual < 0:
                        raise ValueError(f"2011 building ages exceed occupied stock for {code}")
                    bands["Nezjištěno – residual"] = residual
                for period, count in bands.items():
                    ages.append(
                        {
                            **attribute_row(
                                code,
                                source,
                                "occupied_building",
                                "construction_or_reconstruction_period",
                                period,
                                count,
                                denominator=occupied,
                                status="calculated" if "residual" in period else "observed",
                            ),
                            "building_type": building_type,
                        }
                    )
                denominator = number(row[f"vse811{suffix}"])
                for key, (metric, category) in CENSUS_2011_DWELLINGS.items():
                    characteristics.append(
                        {
                            **attribute_row(
                                code,
                                source,
                                "occupied_dwelling",
                                metric,
                                category,
                                number(row[f"vse{key}{suffix}"]),
                                denominator=denominator,
                            ),
                            "building_type": building_type,
                        }
                    )
    return characteristics, ages


CODELISTS = {
    "DruhKonstrukceKod": "DruhyKonstrukce",
    "PripojeniKanalizaceKod": "PripojeniKanalizace",
    "PripojeniPlynKod": "PripojeniPlynu",
    "PripojeniVodovodKod": "PripojeniVody",
    "VybaveniVytahemKod": "VybaveniVytahu",
    "ZpusobVytapeniKod": "ZpusobyVytapeni",
    "ZpusobVyuzitiKod": "ZpusobyVyuzitiObjektu",
}


def xml_root(path):
    with ZipFile(path) as archive:
        files = [n for n in archive.namelist() if n.lower().endswith(".xml")]
        if len(files) != 1:
            raise ValueError(f"Unexpected VFR archive members: {files}")
        return ElementTree.parse(archive.open(files[0])).getroot()


def vfr_codes(path):
    data = xml_root(path).find("./{*}Data")
    output = {}
    for field, collection in CODELISTS.items():
        rows = data.find(f"{{*}}{collection}")
        if rows is None:
            raise ValueError(f"Missing VFR codelist {collection}")
        output[field] = {r.findtext("{*}Kod"): r.findtext("{*}Nazev") for r in rows}
    return output


def coordinates(text):
    values = tuple(map(float, text.split()))
    if len(values) % 2:
        raise ValueError("Unexpected VFR coordinate dimension")
    return list(zip(values[::2], values[1::2], strict=True))


def vfr_geometry(element):
    geom = element.find("{*}Geometrie")
    if geom is None:
        return None, None, "footprint_missing"
    point = geom.find("./{*}DefinicniBod/{*}Point")
    surface = geom.find("./{*}OriginalniHranice/{*}MultiSurface")
    for item in (point, surface):
        if item is not None and item.get("srsName") != "urn:ogc:def:crs:EPSG::5514":
            raise ValueError("Unexpected VFR coordinate system")
    position = Point(coordinates(point.findtext("{*}pos"))[0]) if point is not None else None
    if surface is None:
        return position, None, "footprint_missing"
    if surface.find(".//{*}ArcString") is not None:
        return position, None, "curved_footprint_excluded"
    polygons = []
    for poly in surface.findall(".//{*}Polygon"):
        outside = poly.findtext("./{*}exterior/{*}LinearRing/{*}posList")
        if outside is None or poly.find(".//{*}Ring") is not None:
            return position, None, "unsupported_footprint_excluded"
        holes = [
            coordinates(x.text) for x in poly.findall("./{*}interior/{*}LinearRing/{*}posList")
        ]
        p = Polygon(coordinates(outside), holes)
        if not p.is_valid:
            return position, None, "invalid_footprint_excluded"
        polygons.append(p)
    return (
        position,
        union_all(polygons) if polygons else None,
        ("verified_polygon" if polygons else "footprint_missing"),
    )


def vfr_buildings(path, codes, geometry=False):
    data = xml_root(path).find("./{*}Data/{*}StavebniObjekty")
    buildings = []
    seen = set()
    for element in data:
        identifier = element.findtext("{*}Kod")
        if not identifier or identifier in seen:
            raise ValueError("Missing or repeated VFR building identifier")
        seen.add(identifier)
        fields = {}
        for attribute, definitions in codes.items():
            raw = element.findtext(f"{{*}}{attribute}")
            if raw is not None and raw not in definitions:
                raise ValueError(f"Unknown VFR codelist value {attribute}={raw}")
            name = definitions.get(raw)
            fields[attribute] = None if name and name.casefold().startswith("nezji") else name
        point, footprint, geometry_status = (
            vfr_geometry(element) if geometry else (None, None, "not_loaded")
        )
        buildings.append(
            dict(
                id=identifier,
                part=element.findtext("./{*}CastObce/{*}Kod"),
                residential_type={"6": "apartment", "7": "family", "3": "residential_other"}.get(
                    element.findtext("{*}ZpusobVyuzitiKod")
                ),
                completion_year=number((element.findtext("{*}Dokonceni") or "")[:4]),
                dwelling_count=number(element.findtext("{*}PocetBytu")),
                floor_count=number(element.findtext("{*}PocetPodlazi")),
                footprint_area_m2=number(element.findtext("{*}ZastavenaPlocha")),
                point=point,
                footprint=footprint,
                geometry_status=geometry_status,
                **fields,
            )
        )
    return buildings


def registry_summary(code, buildings, parts=False):
    variables = [
        *CODELISTS,
        "completion_year",
        "dwelling_count",
        "floor_count",
        "footprint_area_m2",
        "geometry_status",
    ]
    groups = defaultdict(list)
    for r in buildings:
        if r["residential_type"] is None:
            continue
        groups["", "all"].append(r)
        groups["", r["residential_type"]].append(r)
        if parts and r["part"]:
            groups[r["part"], "all"].append(r)
            groups[r["part"], r["residential_type"]].append(r)
    for (part, form), items in sorted(groups.items()):
        for variable in variables:
            values = Counter(r[variable] for r in items)
            yield {
                **attribute_row(
                    code,
                    f"vfr_{code}",
                    "registered_building",
                    variable,
                    "coverage",
                    len(items) - values[None],
                    part=part,
                    denominator=len(items),
                    status="calculated",
                ),
                "building_type": form,
            }
            for value, n in sorted(values.items(), key=lambda x: str(x[0])):
                row = attribute_row(
                    code,
                    f"vfr_{code}",
                    "registered_building",
                    variable,
                    value if value is not None else "unknown",
                    n,
                    part=part,
                    denominator=len(items),
                )
                yield {**row, "building_type": form}


def census_dwelling_characteristics(path, codes, field, metric, source):
    """Keep distinct denominators for room distributions and reported mean rooms."""
    groups = defaultdict(list)
    geography = {("43", c) for c in codes} | {("97", "19")}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            code = row["uzemi_kod"]
            if (row["uzemi_cis"], code) not in geography:
                continue
            if row["sldb_datum"] != "2021-03-26":
                raise ValueError("Unexpected dwelling reference date")
            indicator = row["ukaz_kod"]
            if indicator == "2416" and field == "mistnosti":
                yield {
                    **attribute_row(
                        code,
                        source,
                        "rooms_per_occupied_dwelling",
                        "mean_habitable_rooms_2021",
                        "all",
                        float(row["hodnota"]) if row["hodnota"] else None,
                    ),
                    "building_type": "all",
                }
            elif indicator == "2607":
                groups[code].append((row[field + "_txt"] or "all", number(row["hodnota"])))
            else:
                raise ValueError(f"Unrecognized indicator {indicator} in {source}")
    for code, values in sorted(groups.items()):
        unique = dict(values)
        if len(unique) != len(values) or "all" not in unique:
            raise ValueError(f"Missing total or duplicate characteristic in {source}: {code}")
        total = unique["all"]
        if total is not None and all(n is not None for n in unique.values()):
            if sum(n for k, n in values if k != "all") != total:
                raise ValueError(f"Characteristic totals fail to reconcile in {source}: {code}")
        for category, count in values:
            yield {
                **attribute_row(
                    code, source, "occupied_dwelling", metric, category, count, denominator=total
                ),
                "building_type": "all",
            }

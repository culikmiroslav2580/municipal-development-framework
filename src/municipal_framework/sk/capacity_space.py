"""Geometry calculations for reviewed plan inputs in metric EPSG:5514.

No inference that uncovered land is free of restrictions.
"""

import math


def polygon(raw):
    from shapely.geometry import shape

    geom = shape(raw)
    if (
        geom.geom_type not in {"Polygon", "MultiPolygon"}
        or geom.is_empty
        or not geom.is_valid
        or not math.isfinite(geom.area)
        or geom.area <= 0
    ):
        raise ValueError("Invalid polygon")
    return geom


def calculate(spec):
    """Illustrative area bounds on a reviewed supplement, not a legal decision."""
    import shapely as sh

    if spec["crs"] != "EPSG:5514" or spec["municipality"] != "513997":
        raise ValueError("Wrong territory or CRS")
    if not spec["source"] or not spec["edition"] or not spec["selector"]:
        raise ValueError("Missing plan evidence")
    zones = {}
    for row in spec["zones"]:
        key = row["id"]
        if not key or key in zones:
            raise ValueError("Duplicate zone")
        zones[key] = polygon(row["geometry"])
    if not zones:
        raise ValueError("Missing zones")
    union = sh.union_all(list(zones.values()))
    if sum(g.area for g in zones.values()) - union.area > 0.01:
        raise ValueError("Overlapping zones")
    required = {
        "flood",
        "nature",
        "soil",
        "heritage",
        "landslide",
        "infrastructure",
        "existing_buildings",
    }
    layers = spec["layers"]
    if set(layers) != required:
        raise ValueError("Missing coverage status")
    covered = union
    exclusions = []
    for layer in layers.values():
        if layer["status"] == "unavailable":
            if layer.get("coverage") or layer.get("excluded"):
                raise ValueError("Unavailable layer contains geometry")
            covered = sh.Polygon()
            continue
        if layer["status"] != "reviewed" or not layer["source"] or not layer["selector"]:
            raise ValueError("Invalid constraint source")
        extent = polygon(layer["coverage"])
        excluded = [polygon(g) for g in layer["excluded"]]
        for g in excluded:
            if g.difference(extent).area > 0.01:
                raise ValueError("Exclusion outside coverage")
        covered = covered.intersection(extent)
        exclusions += excluded
    buildings = {}
    for b in spec["buildings"]:
        if not b["id"] or b["id"] in buildings:
            raise ValueError("Duplicate building")
        geom = polygon(b["geometry"])
        overlap = sorted(((geom.intersection(g).area, k) for k, g in zones.items()), reverse=True)
        a, k = overlap[0]
        tied = len(overlap) > 1 and abs(a - overlap[1][0]) < 0.01
        buildings[b["id"]] = None if a <= 0 or tied else k
        exclusions.append(geom)
    blocked = sh.union_all(exclusions)
    result = []
    for key, g in sorted(zones.items()):
        upper = g.difference(blocked)
        lower = upper.intersection(covered)
        result.append(
            dict(
                id=key,
                gross_m2=round(g.area, 2),
                net_lower_m2=round(lower.area, 2),
                net_upper_m2=round(upper.area, 2),
                unknown_m2=round(upper.area - lower.area, 2),
            )
        )
    return dict(
        status="illustrative_user_supplied",
        zones=result,
        building_assignment=buildings,
        complete_coverage=union.difference(covered).area < 0.01,
    )

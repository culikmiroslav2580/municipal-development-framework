"""Shared components extracted from edition interactive."""

from __future__ import annotations

import json
import statistics
from pathlib import Path


def rnd(value, digits):
    if value is None:
        return None
    value = round(float(value), digits)
    return int(value) if digits == 0 else value


def band(values: list) -> dict | None:
    present = [v for v in values if v is not None]
    if len(present) < 4:
        return None
    q1, median, q3 = statistics.quantiles(present, n=4, method="inclusive")
    return {"median": median, "q1": q1, "q3": q3, "n": len(present)}


def bands_for(values: dict, members: dict, years: list, digits: int) -> dict:
    out = {}
    for group, codes in members.items():
        series = {"median": [], "q1": [], "q3": [], "n": []}
        for i, _ in enumerate(years):
            stats = band([values.get(c, [None] * len(years))[i] for c in codes])
            for key in ("median", "q1", "q3"):
                series[key].append(rnd(stats[key], digits) if stats else None)
            series["n"].append(stats["n"] if stats else 0)
        out[group] = series
    return out


def _variant(values: dict, members: dict, years: list, unit: str, digits: int, groups=True):
    rounded = {c: [rnd(v, digits) for v in vals] for c, vals in values.items()}
    variant = {"unit": unit, "digits": digits, "values": rounded}
    if groups:
        variant["bands"] = bands_for(values, members, years, digits)
    return variant


def _path(geom, origin, tolerance) -> str:
    minx, maxy = origin
    geom = geom.simplify(tolerance, preserve_topology=True)
    polys = [geom] if geom.geom_type == "Polygon" else list(getattr(geom, "geoms", []))
    parts = []
    for poly in polys:
        if poly.geom_type != "Polygon" or poly.is_empty:
            continue
        for ring in (poly.exterior, *poly.interiors):
            coords = [(round(x - minx), round(maxy - y)) for x, y in ring.coords]
            if len(coords) < 4:
                continue
            parts.append("M" + "L".join(f"{x} {y}" for x, y in coords[:-1]) + "Z")
    return "".join(parts)


def limit_extract(dataset: dict) -> dict:
    """Keep individual series only for the featured towns.

    The full panel (every municipality of the comparison group, every year) would republish a
    substantial part of the ČSÚ and MF MONITOR datasets, whose redistribution terms are not
    approved by the consuming project. The group statistics
    (median and quartiles) are derived aggregates and stay; they are computed above from the
    full panel before this step, so they are unchanged.
    """
    keep = set(dataset["featured"]) | {dataset["highlight"]}
    dataset["entities"] = {c: n for c, n in dataset["entities"].items() if c in keep}
    for indicator in dataset["indicators"].values():
        for variant in indicator["variants"].values():
            variant["values"] = {c: v for c, v in variant["values"].items() if c in keep}
    dataset["extract_policy"] = (
        "individual series only for the featured towns; group statistics from the full panel"
    )
    return dataset


def write(out: Path, datasets: dict) -> dict[str, str]:
    folder = out / "assets" / "data"
    folder.mkdir(parents=True, exist_ok=True)
    written = {}
    for name, data in datasets.items():
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        path = folder / f"{name}.js"
        path.write_text(
            "window.LVD=window.LVD||{};LVD.data=LVD.data||{};"
            f"LVD.data[{json.dumps(name)}]={text};\n",
            encoding="utf-8",
        )
        (folder / f"{name}.json").write_text(text + "\n", encoding="utf-8")
        written[name] = f"assets/data/{name}.js"
    return written

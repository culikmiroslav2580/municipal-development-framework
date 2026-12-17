"""Normalize a pinned annual stock distribution into observation/1.0.0."""

import json
import re
from collections import defaultdict
from datetime import date
from importlib.resources import files

from jsonschema import Draft202012Validator

from municipal_framework.sk.territory import date_value, digest, identity, interval

CONTRACT = "observation/1.0.0"
ADAPTER = "sk-annual-population/1.0.0"
DAYS = {"start": (1, 1), "end": (12, 31)}
SEXES = {"total", "male", "female"}
STATUSES = {"observed", "unavailable", "suppressed", "not_applicable", "rejected", "bounded"}
QUALITY = {"preliminary", "revised", "method_break", "low_reliability"}
# This whitelist describes supported symbol semantics, not an edition's legend.
SYMBOLS = {
    "(.)": {"unavailable"},
    "(D)": {"suppressed"},
    "(x)": {"not_applicable"},
    "(-)": {"not_applicable", "unavailable"},
    "(0)": {"unavailable", "bounded"},
    "": {"unavailable"},
}


def validate_metadata(metadata):
    schema = files("municipal_framework").joinpath("schemas/population-input.schema.json")
    error = next(Draft202012Validator(json.loads(schema.read_text())).iter_errors(metadata), None)
    if error:
        raise ValueError(f"Invalid population input at {error.json_path}: {error.message}")
    layout = metadata["layout"]
    columns = layout["columns"]
    constants = layout["constants"]
    required = {"code", "year", "sex", "reference", "value"}
    if (
        set(columns) & set(constants)
        or not required <= set(columns) | set(constants)
        or not {"code", "year", "value"} <= set(columns)
    ):
        raise ValueError("Source code, year and value must be read from distinct export columns")
    if len(set(columns.values())) != len(columns):
        raise ValueError("Source column mappings must be distinct")
    if any(field not in layout["header"] for field in columns.values()):
        raise ValueError("Column mapping refers to an undeclared source field")
    if "total" not in layout["sex"].values():
        raise ValueError("The annual population slice must declare the total population dimension")
    if len(set(layout["sex"].values())) != len(layout["sex"]):
        raise ValueError("Sex codes must map one-to-one within the selected distribution")
    if len(set(layout["reference"].values())) != len(layout["reference"]):
        raise ValueError("Reference codes must map one-to-one within the selected distribution")

    for token, rule in metadata["legend"].items():
        if rule["status"] not in SYMBOLS.get(token, set()):
            raise ValueError(f"Unsupported meaning for legend symbol {token!r}")
        bounds = rule.get("bounds")
        if rule["status"] == "bounded" and bounds != {
            "lower": 0,
            "upper": 1,
            "lower_inclusive": False,
            "upper_inclusive": False,
        }:
            raise ValueError("A sub-unit positive (0) requires explicitly documented bounds (0, 1)")
        if rule["status"] != "bounded" and bounds is not None:
            raise ValueError("Bounds require the bounded status")
    mapping = metadata["mapping"]
    for field in ("valid_from", "valid_to"):
        if mapping[field] is not None:
            date_value(mapping[field])
    if mapping["valid_to"] and not mapping["valid_from"]:
        raise ValueError("Mapping validity end requires a known start")
    first, last = interval(mapping)
    if first >= last:
        raise ValueError("Invalid source mapping validity interval")
    date_value(metadata["release_date"])


def cell(value, legend):
    if type(value) is int and value >= 0:
        return "observed", value, str(value), None
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,15}", value):
        return "observed", int(value), value, None
    if isinstance(value, str) and value in legend:
        rule = legend[value]
        return rule["status"], None, value, rule.get("bounds")
    symbol = (
        value
        if isinstance(value, str)
        and (value in SYMBOLS or len(value) <= 32 and not any(char.isdigit() for char in value))
        else None
    )
    return "rejected", None, symbol, None


def normalize(metadata, rows, place, first_year, last_year, pins):
    """Bind source codes and time to the independently resolved municipality."""
    validate_metadata(metadata)
    if not 1 <= first_year <= last_year <= 9999 or last_year - first_year >= 100:
        raise ValueError("Requested range must contain 1–100 calendar years")
    mapping = metadata["mapping"]
    target = identity(place)
    if mapping["territory"] != target or target["type"] != "municipality":
        raise ValueError("Source crosswalk does not match the resolved municipality identity")

    layout = metadata["layout"]
    observations = []
    unique = set()
    sex_groups = defaultdict(dict)
    for selector, row in rows:
        bound = dict(
            layout["constants"], **{key: row[col] for key, col in layout["columns"].items()}
        )
        code, year_text = bound["code"], bound["year"]
        if not isinstance(code, str) or not code or code.strip() != code:
            raise ValueError("Official source code must be a nonempty string")
        if type(year_text) is int:
            year_text = str(year_text)
        if not isinstance(year_text, str) or not re.fullmatch(r"[0-9]{4}", year_text):
            raise ValueError("Invalid calendar year field")
        year = int(year_text)
        if not first_year <= year <= last_year:
            raise ValueError("Export contains dates outside the requested slice")
        if bound.get("unit", metadata["unit"]) != metadata["unit"]:
            raise ValueError("Incompatible population unit")
        if bound.get("definition", metadata["definition"]) != metadata["definition"]:
            raise ValueError("Incompatible population definition")
        if bound.get("release", metadata["release"]) != metadata["release"]:
            raise ValueError("Incompatible source release")
        sex = layout["sex"].get(bound["sex"])
        reference = layout["reference"].get(bound["reference"])
        if sex is None or reference is None:
            raise ValueError("Unexpected source dimension code")
        ref_date = date(year, *DAYS[reference]).isoformat()
        if bound.get("date", ref_date) != ref_date:
            raise ValueError("Reference date disagrees with the documented reference dimension")
        revision = bound.get("revision", metadata["revision"])
        if not isinstance(revision, str) or not revision.strip():
            raise ValueError("Missing or invalid revision")
        raw_flag = bound.get("flag", "")
        if not isinstance(raw_flag, str):
            raise ValueError("Invalid quality flag")
        flags = metadata["quality_flags"].get(raw_flag, [])
        is_unknown_flag = raw_flag != "" and raw_flag not in metadata["quality_flags"]

        key = (code, year, reference, sex, revision)
        if key in unique:
            raise ValueError(f"Duplicate or conflicting source cell: {key}")
        unique.add(key)
        status, value, symbol, bounds = cell(bound["value"], metadata["legend"])
        reason = "unrecognized_or_invalid_cell" if status == "rejected" else None
        geography = geometry_status(target, mapping, code, ref_date)
        if geography != "verified":
            status, value, bounds = "rejected", None, None
            reason = geography
        if is_unknown_flag:
            status, value, bounds = "rejected", None, None
            reason = reason or "unrecognized_quality_flag"
        observation = {
            "observation_contract": CONTRACT,
            "metric_id": f"population_stock_{reference}",
            "definition": metadata["definition"],
            "definition_id": metadata["definition_id"],
            "unit": "person",
            "year": year,
            "reference_date": ref_date,
            "sex": sex,
            "territory": target if geography == "verified" else None,
            "identity_status": geography,
            "source_code": code,
            "release": metadata["release"],
            "revision": revision,
            "status": status,
            "raw_symbol": None if status == "rejected" and value_is_number(symbol) else symbol,
            "raw_quality_flag": raw_flag,
            "quality": sorted(flags),
            "value": value,
            "bounds": bounds,
            "reason": reason,
            "evidence": {
                "id": "SK-OBS-" + digest([pins["data"], selector, target, pins["metadata"]]),
                "source": pins["data"],
                "selector": selector,
                "mapping": metadata["evidence"]["crosswalk"],
            },
        }
        observations.append(observation)
        if metadata["comparable_sex_totals"] and status == "observed" and not flags:
            sex_groups[(year, reference, revision)][sex] = observation

    for group in sex_groups.values():
        if (
            set(group) == SEXES
            and group["total"]["value"] != group["male"]["value"] + group["female"]["value"]
        ):
            for observation in group.values():
                observation.update(
                    status="rejected",
                    value=None,
                    raw_symbol=None,
                    reason="inconsistent_comparable_sex_totals",
                )

    observations.sort(
        key=lambda row: (
            row["year"],
            row["metric_id"],
            row["sex"],
            row["revision"],
            row["source_code"],
        )
    )
    usable = {
        (o["year"], o["metric_id"], o["sex"])
        for o in observations
        if o["status"] in {"observed", "bounded"}
    }
    found = {(o["year"], o["metric_id"], o["sex"]) for o in observations}
    gaps = [
        {
            "year": year,
            "metric_id": f"population_stock_{reference}",
            "sex": sex,
            "reference_date": date(year, *DAYS[reference]).isoformat(),
            "reason": "no_usable_cell"
            if (year, f"population_stock_{reference}", sex) in found
            else "missing_source_cell",
        }
        for year in range(first_year, last_year + 1)
        for reference in sorted(layout["reference"].values())
        for sex in sorted(layout["sex"].values())
        if (year, f"population_stock_{reference}", sex) not in usable
    ]
    partial = gaps or any(o["status"] == "rejected" for o in observations) or metadata["synthetic"]
    result = {
        "contract": CONTRACT,
        "adapter": ADAPTER,
        "status": "partial" if partial else "resolved",
        "synthetic": metadata["synthetic"],
        "source": {
            key: metadata[key]
            for key in (
                "publisher",
                "dataset",
                "public_id",
                "url",
                "release",
                "release_date",
                "rights",
                "layout",
                "legend",
                "quality_flags",
            )
        },
        "pins": pins,
        "territory": target,
        "territory_evidence": place["evidence"],
        "mapping": {**mapping, "evidence": metadata["evidence"]["crosswalk"]},
        "requested": {
            "from_year": first_year,
            "to_year": last_year,
            "sex": sorted(layout["sex"].values()),
            "reference": sorted(layout["reference"].values()),
        },
        "actual": {
            "years": sorted({key[0] for key in usable}),
            "usable_cells": len(usable),
            "source_rows": len(observations),
            "rejected_rows": sum(o["status"] == "rejected" for o in observations),
        },
        "gaps": gaps,
        "observations": observations,
    }
    result["fingerprint"] = digest(result)
    validate_observations(result)
    return result


def value_is_number(symbol):
    return symbol is not None and symbol.isascii() and symbol.isdecimal()


def geometry_status(target, mapping, source_code, day):
    if source_code != mapping["source_code"]:
        return "source_code_mismatch"
    ref = date_value(day)
    if not mapping["continuity_confirmed"] or mapping["valid_from"] is None:
        return "historical_identity_unproven"
    start, end = interval(mapping)
    if not start <= ref < end:
        return "outside_documented_mapping_validity"
    if target["valid_from"] is not None:
        start, end = interval(target)
        if not start <= ref < end:
            return "outside_territory_validity"
    return "verified"


def validate_observations(result):
    schema = files("municipal_framework").joinpath("schemas/observation.schema.json")
    error = next(Draft202012Validator(json.loads(schema.read_text())).iter_errors(result), None)
    if error:
        raise ValueError(f"Invalid observation at {error.json_path}: {error.message}")
    for row in result["observations"]:
        if row["territory"] is not None and row["territory"] != result["territory"]:
            raise ValueError("Observation identity disagrees with its result envelope")
        if date_value(row["reference_date"]).year != row["year"]:
            raise ValueError("Observation reference date disagrees with its calendar year")
        expected = row["metric_id"].removeprefix("population_stock_")
        if date(row["year"], *DAYS[expected]).isoformat() != row["reference_date"]:
            raise ValueError("Observation metric and reference date disagree")

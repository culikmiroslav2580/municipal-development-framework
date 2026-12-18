"""Observation/2.0.0 validation, annual balances and attained-age controls."""

import json
import re
from collections import defaultdict
from datetime import date
from importlib.resources import files

from jsonschema import Draft202012Validator

from municipal_framework.sk.population import SEXES, SYMBOLS, cell
from municipal_framework.sk.territory import date_value, digest, identity

CONTRACT = "observation/2.0.0"
FLOWS = ("births", "deaths", "in_migration", "out_migration")
STOCK = "population_stock"
AGE = "population_age_group"
ADAPTER = "sk-demography/1.0.0"


def check_schema(filename, value):
    path = files("municipal_framework").joinpath("schemas", filename)
    error = next(Draft202012Validator(json.loads(path.read_text())).iter_errors(value), None)
    if error:
        raise ValueError(f"{filename} {error.json_path}: {error.message}")


def evidence(doc, selector):
    return {
        "id": "SK-DEM-" + digest([doc.spec["sha256"], selector]),
        "sha256": doc.spec["sha256"],
        "selector": selector,
    }


def checked_claim(doc, claim):
    actual = doc.cell(claim["selector"])
    if actual != claim["expected"]:
        raise ValueError("Pinned evidence differs from the declared transcription")
    return evidence(doc, claim["selector"])


def read_token(token, metric, legend):
    cleaned = token.replace(" ", "") if re.fullmatch(r"-?\d{1,3}( \d{3})+", token) else token
    if metric == "correction" and re.fullmatch(r"-?[0-9]{1,15}", cleaned):
        return "observed", int(cleaned), None
    status, value, _, bounds = cell(cleaned, legend)
    return status, value, bounds


def add_observation(entry, series, mapping, place, document):
    proof = checked_claim(document, entry)
    metric = entry["metric"]
    ref = entry.get("date")
    interval = entry.get("period")
    age = entry.get("age")
    if metric in (STOCK, AGE):
        if ref is None or interval is not None:
            raise ValueError("Stock and age observations require a single date")
        date_value(ref)
    else:
        if interval is None or ref is not None:
            raise ValueError("Flow requires a calendar interval")
        start, end = map(date_value, interval)
        if start != date(start.year, 1, 1) or end != date(start.year + 1, 1, 1):
            raise ValueError("Population flows require [January 1, next January 1)")
    if metric != AGE and age is not None:
        raise ValueError("Only age observations may specify an age class")
    if age is not None and age["upper"] is not None and age["lower"] > age["upper"]:
        raise ValueError("Reversed age class")
    if metric == "correction" and entry.get("correction_basis") is None:
        raise ValueError("Correction requires explicit source evidence")
    correction_evidence = (
        checked_claim(document, entry["correction_basis"])
        if entry.get("correction_basis")
        else None
    )

    status, value, bounds = read_token(entry["expected"], metric, series["legend"])
    if status == "rejected":
        reason = "invalid_value_or_unrecognized_symbol"
    else:
        reason = entry.get("reject_reason")
    span = [ref, ref] if ref else interval
    start, end = mapping["first_date"], mapping["last_date"]
    source_code = entry.get("source_code", mapping["source_code"])
    if source_code != mapping["source_code"]:
        reason = "source_code_mismatch"
    elif not mapping["verified"] or not start <= span[0] <= span[1] <= end:
        reason = "dated_municipality_mapping_unproven"
    elif (place["valid_from"] and span[0] < place["valid_from"]) or (
        place["valid_to"] and (span[1] > place["valid_to"] or ref == place["valid_to"])
    ):
        reason = "territory_validity_mismatch"
    if metric == AGE and age is None:
        reason = reason or "age_boundaries_unproven"
    if reason:
        status, value, bounds = "rejected", None, None
    token = entry["expected"]
    return {
        "id": entry["id"],
        "metric_id": metric,
        "unit": "person",
        "series_id": entry["series"],
        "source_kind": series["kind"],
        "definition_id": series["definition_id"],
        "definition": series["metric_definitions"].get(metric, series["definition"]),
        "publisher": series["publisher"],
        "release": entry["release"],
        "revision": entry["revision"],
        "territory": identity(place),
        "source_code": source_code,
        "reference_date": ref,
        "period": interval,
        "sex": entry["sex"],
        "age": age,
        "quality": sorted(entry.get("quality", [])),
        "status": status,
        "reason": reason,
        "value": value,
        "bounds": bounds,
        "raw_symbol": None if status == "rejected" and value_like(token) else token,
        "evidence": proof,
        "correction_evidence": correction_evidence,
        "mapping": mapping,
    }


def value_like(token):
    return bool(re.fullmatch(r"-?[0-9][0-9 .,]*", token))


def group_compare(rows):
    if any(row["status"] != "observed" for row in rows):
        return "unavailable"
    keys = ("series_id", "source_kind", "definition_id", "release", "revision", "territory", "sex")
    if any(any(row[key] != rows[0][key] for key in keys) for row in rows):
        return "incompatible"
    if any(row["evidence"]["sha256"] != rows[0]["evidence"]["sha256"] for row in rows):
        return "incompatible"
    if any("method_break" in row["quality"] for row in rows):
        return "incompatible"
    return "checked"


def balance(control, rows, series):
    year = control["year"]
    interval = [f"{year:04d}-01-01", f"{year + 1:04d}-01-01"]
    needed = ("opening", "closing", *FLOWS)
    ids = control["cells"]
    result = {
        "type": "balance",
        "id": control["id"],
        "period": interval,
        "cells": ids,
        "status": "unavailable",
        "reason": "missing_input",
    }
    if set(ids) - set((*needed, "correction")):
        raise ValueError("Unknown balance input")
    picked = {metric: rows[cell_id] for metric, cell_id in ids.items()}
    for role, row in picked.items():
        valid = (
            (row["metric_id"] == STOCK and row["reference_date"] == interval[role == "closing"])
            if role in {"opening", "closing"}
            else (row["metric_id"] == role and row["period"] == interval)
        )
        if not valid:
            return dict(result, status="incompatible", reason="metric_or_interval_mismatch")
    if not set(needed) <= set(ids):
        return result
    group = list(picked.values())
    state = group_compare(group)
    if state != "checked":
        return dict(result, status=state, reason="unusable_or_incompatible_inputs")
    if not series[group[0]["series_id"]]["balance_comparable"]:
        return dict(result, status="incompatible", reason="balance_basis_unconfirmed")
    values = {key: item["value"] for key, item in picked.items()}
    natural = values["births"] - values["deaths"]
    net = values["in_migration"] - values["out_migration"]
    change = values["closing"] - values["opening"]
    correction = values.get("correction")
    expected = values["opening"] + natural + net + (correction or 0)
    return dict(
        result,
        status="checked",
        reason=None,
        values={
            "natural_change": natural,
            "net_migration": net,
            "total_change": change,
            "correction": correction,
            "expected_close": expected,
            "balance_residual": values["closing"] - expected,
        },
    )


def age_check(control, rows):
    total = rows[control["total"]]
    groups = [rows[item] for item in control["groups"]]
    result = {
        "type": "age",
        "id": control["id"],
        "reference_date": total["reference_date"],
        "cells": {"total": control["total"], "groups": control["groups"]},
    }
    if total["metric_id"] != STOCK or any(
        item["metric_id"] != AGE or item["reference_date"] != total["reference_date"]
        for item in groups
    ):
        return dict(result, status="incompatible", reason="age_reference_date_or_metric_mismatch")
    status = group_compare([total, *groups])
    if status != "checked":
        return dict(result, status=status, reason="unusable_or_incompatible_inputs")
    ordered = sorted(groups, key=lambda row: row["age"]["lower"])
    cursor = 0
    for item in ordered:
        lower, upper = item["age"]["lower"], item["age"]["upper"]
        if cursor is None or lower < cursor:
            return dict(result, status="incompatible", reason="overlapping_age_classes")
        if lower > cursor:
            return dict(result, status="unavailable", reason="incomplete_age_classes")
        cursor = upper + 1 if upper is not None else None
    if cursor is not None:
        return dict(result, status="unavailable", reason="incomplete_age_classes")
    denominator = total["value"]
    count = sum(item["value"] for item in ordered)
    if count != denominator:
        return dict(result, status="incompatible", reason="age_total_mismatch")
    return dict(
        result,
        status="checked",
        reason=None,
        denominator=denominator,
        shares=[
            {
                "cell": item["id"],
                "numerator": item["value"],
                "share": round(item["value"] / denominator, 8) if denominator else None,
            }
            for item in ordered
        ],
    )


def comparison(control, rows):
    left, right = (rows[control[key]] for key in ("left", "right"))
    result = {
        "type": "comparison",
        "id": control["id"],
        "status": "unavailable",
        "reason": control["reason"],
        "cells": [left["id"], right["id"]],
    }
    keys = ("metric_id", "territory", "reference_date", "period", "sex", "age")
    if any(left[key] != right[key] for key in keys):
        return dict(result, status="incompatible", reason="comparison_scope_mismatch")
    if any(row["status"] != "observed" for row in (left, right)):
        return result
    return dict(
        result,
        status="conflict" if left["value"] != right["value"] else "agrees",
        difference=left["value"] - right["value"],
    )


def sex_checks(observations, series):
    groups = defaultdict(dict)
    for row in observations:
        if not series[row["series_id"]]["sex_comparable"]:
            continue
        key = digest(
            [
                row[field]
                for field in (
                    "series_id",
                    "release",
                    "revision",
                    "metric_id",
                    "reference_date",
                    "period",
                    "age",
                    "source_code",
                )
            ]
        )
        groups[key][row["sex"]] = row
    checks = []
    for key, group in sorted(groups.items()):
        if set(group) != SEXES or any(
            row["status"] != "observed" or row["quality"] for row in group.values()
        ):
            continue
        residual = group["total"]["value"] - group["male"]["value"] - group["female"]["value"]
        checks.append(
            {
                "type": "sex_sum",
                "id": key,
                "status": "conflict" if residual else "checked",
                "reason": "sex_sum_mismatch" if residual else None,
                "residual": residual,
                "cells": {sex: row["id"] for sex, row in group.items()},
            }
        )
    return checks


def normalize(manifest, documents, place, manifest_sha):
    if manifest["territory"] != identity(place) or place["type"] != "municipality":
        raise ValueError("Pinned crosswalk does not target the selected municipality")
    series = manifest["series"]
    mappings = {}
    for series_id, config in series.items():
        for symbol, rule in config["legend"].items():
            if rule.get("status") not in SYMBOLS.get(symbol, ()):
                raise ValueError(f"Undocumented legend semantics: {symbol!r}")
            if rule.get("status") == "bounded" and rule.get("bounds") != {
                "lower": 0,
                "upper": 1,
                "lower_inclusive": False,
                "upper_inclusive": False,
            }:
                raise ValueError("A positive sub-unit symbol needs documented exclusive bounds")
        mapping = config["mapping"]
        if date_value(mapping["first_date"]) > date_value(mapping["last_date"]):
            raise ValueError("Reversed mapping dates")
        if mapping["territory"] != identity(place):
            raise ValueError("Source mapping uses another territory or registry")
        claims = [checked_claim(documents[claim["document"]], claim) for claim in mapping["proof"]]
        mappings[series_id] = dict(mapping, proof=claims)
    rows, seen = {}, set()
    requested = manifest["requested"]
    first, last = requested["from_year"], requested["to_year"]
    if not 1 <= first <= last <= 9998:
        raise ValueError("Invalid requested calendar range")
    window = (f"{first:04d}-01-01", f"{last + 1:04d}-01-01")
    for entry in manifest["observations"]:
        config = series[entry["series"]]
        doc = documents[entry["document"]]
        if doc.spec["publisher"] != config["publisher"]:
            raise ValueError("Series and source publisher conflict")
        if entry["metric"] not in config["metric_definitions"]:
            raise ValueError("Missing source definition for metric")
        row = add_observation(entry, config, mappings[entry["series"]], place, doc)
        ref = row["reference_date"]
        span = [ref, ref] if ref else row["period"]
        if not window[0] <= span[0] <= span[1] <= window[1]:
            raise ValueError("Observation is outside the requested calendar range")
        key = digest(
            [
                row[field]
                for field in (
                    "series_id",
                    "release",
                    "revision",
                    "metric_id",
                    "reference_date",
                    "period",
                    "sex",
                    "age",
                    "source_code",
                )
            ]
            + [entry.get("class_label") if row["metric_id"] == AGE and row["age"] is None else None]
        )
        if key in seen or row["id"] in rows:
            raise ValueError("Duplicate or conflicting demographic cell")
        rows[row["id"]] = dict(row, class_label=entry.get("class_label"))
        seen.add(key)
    observations = list(rows.values())
    checks = [
        *(balance(control, rows, series) for control in manifest["balances"]),
        *(age_check(control, rows) for control in manifest["age_checks"]),
        *(comparison(control, rows) for control in manifest["comparisons"]),
        *sex_checks(observations, series),
    ]
    coverage = {}
    for series_id in series:
        group = [row for row in observations if row["series_id"] == series_id]
        usable = [row for row in group if row["status"] in {"observed", "bounded"}]
        coverage[series_id] = {
            "stock_dates": sorted(
                {row["reference_date"] for row in usable if row["metric_id"] == STOCK}
            ),
            "flow_years": sorted(
                {row["period"][0][:4] for row in usable if row["metric_id"] in FLOWS}
            ),
            "stock_cells": sum(row["metric_id"] == STOCK for row in usable),
            "flow_cells": sum(row["metric_id"] in FLOWS for row in usable),
            "age_cells": sum(row["metric_id"] == AGE for row in usable),
            "rejected_cells": sum(row["status"] == "rejected" for row in group),
        }
    result = {
        "contract": CONTRACT,
        "adapter": ADAPTER,
        "synthetic": manifest["synthetic"],
        "territory": identity(place),
        "territory_evidence": place["evidence"],
        "manifest_sha256": manifest_sha,
        "sources": manifest["documents"],
        "requested": manifest["requested"],
        "coverage": coverage,
        "observations": observations,
        "checks": checks,
        "status": "partial"
        if (
            manifest["synthetic"]
            or not observations
            or any(row["status"] not in {"observed", "bounded"} for row in observations)
            or any(check["status"] not in {"checked", "agrees"} for check in checks)
        )
        else "resolved",
    }
    result["fingerprint"] = digest(result)
    check_schema("demography-observation.schema.json", result)
    return result

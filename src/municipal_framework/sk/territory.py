"""Validation and deterministic resolution of Slovak territory identities."""

import hashlib
import json
import unicodedata
from datetime import date
from importlib.resources import files

from jsonschema import Draft202012Validator

CONTRACT = "territory/1.0.0"
PARENT_TYPES = {
    "country": set(),
    "region": {"country"},
    "district": {"region"},
    "municipality": {"district"},
    "municipality_part": {"municipality"},
    "basic_settlement_unit": {"municipality", "municipality_part"},
    "cadastral_territory": {"municipality"},
}
IDENTITY = ("country", "registry", "type", "code", "release", "valid_from", "valid_to")


def digest(value):
    canonical = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def date_value(value):
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError(f"Expected ISO calendar date: {value}")
    return parsed


def name_key(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def identity(record):
    return {field: record[field] for field in IDENTITY}


def key(record):
    return tuple(record[field] for field in IDENTITY)


def interval(record):
    start, end = record["valid_from"], record["valid_to"]
    return date_value(start) if start else date.min, date_value(end) if end else date.max


def evidence(source, selector):
    return {"id": "SK-TERR-" + digest([source, selector]), "source": source, "selector": selector}


def validate(snapshot):
    schema = files("municipal_framework").joinpath("schemas/territory.schema.json")
    error = next(Draft202012Validator(json.loads(schema.read_text())).iter_errors(snapshot), None)
    if error:
        raise ValueError(f"Invalid territory contract at {error.json_path}: {error.message}")

    records = {}
    versions = {}
    for member in ("entities", "unresolved"):
        for record in snapshot[member]:
            proof = record["evidence"]
            if proof != evidence(proof["source"], proof["selector"]):
                raise ValueError("Invalid evidence ID")
            if proof["source"] not in snapshot["sources"]:
                raise ValueError("Unknown evidence source")
            if not name_key(record["name"]):
                raise ValueError("Empty territory name")

    for record in snapshot["entities"]:
        record_key = key(record)
        if record_key in records:
            raise ValueError("Duplicate territory identity")
        records[record_key] = record
        versions.setdefault(record_key[:4], []).append(record)
        if record["code"].strip() != record["code"]:
            raise ValueError("Whitespace around official code")
        if record["valid_to"] and not record["valid_from"]:
            raise ValueError("Validity end requires a known start")
        first, last = interval(record)
        if first >= last:
            raise ValueError("Invalid validity interval")
        source = snapshot["sources"][record["evidence"]["source"]]
        if (record["registry"], record["release"]) != (source["registry"], source["release"]):
            raise ValueError("Territory registry or release disagrees with source")
        if source["reference_date"]:
            date_value(source["reference_date"])

    for group in versions.values():
        ordered = sorted(group, key=interval)
        for old, new in zip(ordered, ordered[1:]):
            if interval(old)[1] > interval(new)[0]:
                raise ValueError("Conflicting territory versions overlap or have unknown validity")

    for record in records.values():
        parent = record["parent"]
        if parent is None:
            if record["type"] not in {"country", "region"}:
                raise ValueError("Missing territory parent")
            continue
        actual = records.get(key(parent))
        if actual is None:
            raise ValueError("Missing territory parent")
        if (parent["registry"], parent["release"]) != (record["registry"], record["release"]):
            raise ValueError("Parent crosses registry or release without a verified crosswalk")
        if parent["type"] not in PARENT_TYPES[record["type"]]:
            raise ValueError("Invalid parent type or cycle")
        if record["valid_from"]:
            start, end = interval(record)
            p_start, p_end = interval(parent)
            if not parent["valid_from"] or start < p_start or end > p_end:
                raise ValueError("Parent validity does not cover child")
    return records


def resolve(
    snapshot,
    *,
    code=None,
    name=None,
    territory_type=None,
    registry=None,
    municipality=None,
    district=None,
    as_of=None,
):
    """Resolve within the declared scope, with exact ancestor codes and date filters."""
    if (code is None) == (name is None) or not (code or name_key(name or "")):
        raise ValueError("Provide exactly one nonempty code or name")
    records = validate(snapshot)

    def ancestor(record, kind):
        parent = record["parent"]
        while parent is not None:
            if parent["type"] == kind:
                return parent["code"]
            parent = records[key(parent)]["parent"]
        return None

    when = date_value(as_of) if as_of else None
    matches, unproved = [], []
    for record in records.values():
        if registry is not None and record["registry"] != registry:
            continue
        if territory_type and record["type"] != territory_type:
            continue
        if code is not None and record["code"] != code:
            continue
        if name is not None and name_key(record["name"]) != name_key(name):
            continue
        if municipality is not None and ancestor(record, "municipality") != municipality:
            continue
        if district is not None and ancestor(record, "district") != district:
            continue
        if when and not record["valid_from"]:
            unproved.append(record)
            continue
        if when and not interval(record)[0] <= when < interval(record)[1]:
            continue
        matches.append(record)

    if name is not None:
        for record in snapshot["unresolved"]:
            if name_key(record["name"]) != name_key(name):
                continue
            if territory_type and record["type"] != territory_type:
                continue
            hierarchy = record["hierarchy"]
            if (registry or municipality or district) and len(hierarchy) != 3:
                continue
            if municipality or district or registry:
                compatible = any(
                    candidate["type"] == "municipality"
                    and (not registry or candidate["registry"] == registry)
                    and (not municipality or candidate["code"] == municipality)
                    and (not district or ancestor(candidate, "district") == district)
                    and name_key(candidate["name"]) == name_key(hierarchy[2])
                    and candidate["parent"] is not None
                    and name_key(records[key(candidate["parent"])]["name"])
                    == name_key(hierarchy[1])
                    for candidate in records.values()
                )
                if not compatible:
                    continue
            unproved.append(record)

    candidates = sorted(matches + unproved, key=digest)
    if len(matches) > 1:
        status, reason = "ambiguous", "multiple_matching_identities"
    elif unproved:
        status, reason = "unresolved", "identity_or_reference_date_not_proven"
    elif matches:
        status, reason = "resolved", "unique_verified_identity_in_snapshot"
    elif (
        snapshot["coverage"] == "complete"
        and territory_type in snapshot["covered_types"]
        and not when
        and registry is None
    ):
        status, reason = "not_found", "absent_from_complete_snapshot"
    else:
        status, reason = "unresolved", "absence_not_authoritative_for_requested_scope"

    scope = ["code", "name", "territory_type", "registry", "municipality", "district", "as_of"]
    arguments = [code, name, territory_type, registry, municipality, district, as_of]
    return {
        "contract": CONTRACT,
        "status": status,
        "reason": reason,
        "coverage": snapshot["coverage"],
        "diagnostics": snapshot.get("diagnostics", {}),
        "candidates": candidates,
        "territory": matches[0] if status == "resolved" else None,
        "fingerprint": digest([snapshot, dict(zip(scope, arguments, strict=True))]),
    }

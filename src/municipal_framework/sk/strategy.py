"""Audit a reviewed Slovak sample against pinned documentary and analytical evidence."""

from collections import Counter
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

from pypdf import PdfReader

from municipal_framework.sk.demography import check_schema
from municipal_framework.sk.demography_input import Tables
from municipal_framework.sk.population_input import json_bytes, pinned
from municipal_framework.sk.territory import digest

CONTRACT = "sk-strategy-audit/1.0.0"
METHOD = "reviewed-page-selectors/1.0.1"
MAX_DOCUMENT_BYTES = 32 * 1024 * 1024
OBSERVATION_FIELDS = ("country", "type", "code")


def read_source(root, spec):
    path = root / spec["file"]
    if spec["file"] != Path(spec["file"]).name or path.is_symlink():
        raise ValueError("Source file must be a plain local filename")
    url = urlsplit(spec["url"])
    if url.scheme != "https" or not url.netloc or url.username or url.password:
        raise ValueError("Source URL must be HTTPS without credentials")
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_DOCUMENT_BYTES + 1)
    except FileNotFoundError:
        return None
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise ValueError(f"Oversized source: {spec['file']}")
    return pinned(raw, spec["sha256"], spec["file"])


def identity(record):
    return {key: record[key] for key in OBSERVATION_FIELDS}


def checked_observations(raw, municipality):
    data = json_bytes(raw)
    check_schema("demography-observation.schema.json", data)
    fingerprint = data.pop("fingerprint")
    if digest(data) != fingerprint:
        raise ValueError("Observation fingerprint mismatch")
    if data["synthetic"] or identity(data["territory"]) != municipality:
        raise ValueError("Incompatible observation territory or synthetic input")
    observations = {item["id"]: item for item in data["observations"]}
    if len(observations) != len(data["observations"]):
        raise ValueError("Duplicate observation ID")
    by_hash = {spec["sha256"]: spec for spec in data["sources"].values()}
    return {
        key: dict(item, source=by_hash[item["evidence"]["sha256"]])
        for key, item in observations.items()
    }, fingerprint


def scenario_context(raw, municipality, upstream):
    result = json_bytes(raw)
    check_schema("demography-projection.schema.json", result)
    analytical_keys = ("contract", "method", "config", "end_year", "upstream", "synthetic")
    if digest({key: result[key] for key in analytical_keys}) != result["fingerprint"]:
        raise ValueError("Projection fingerprint mismatch")
    if result["synthetic"] or identity(result["territory"]) != municipality:
        raise ValueError("Incompatible projection territory or synthetic input")
    if upstream is None:
        return None
    if result["upstream"] != upstream:
        raise ValueError("Projection uses different observation evidence")
    last_date = f"{result['end_year']}-01-01"
    values = {
        row["model"]: row["persons"]
        for row in result["annual"]
        if row["date"] == last_date and row["status"] == "scenario"
    }
    if set(values) != {"max", "min", "median"}:
        raise ValueError("Missing or incomplete conditional scenarios")
    return dict(
        status="conditional_scenario",
        boundary=result["boundary"],
        limitation="Nikdy nevstupuje do verdiktu o historickom tvrdení.",
        reference_date=last_date,
        unit="person",
        values=values,
        validation_scores=result["validation"]["scores"],
        cohorts=result["readiness"]["cohorts"],
        uncertainty=result["uncertainty"],
        fingerprint=result["fingerprint"],
    )


def locate(locator, docs, pdfs):
    source = locator["source"]
    spec = docs[source]
    citation = dict(
        locator,
        sha256=spec["sha256"],
        version=spec["version"],
        url=f"{spec['url']}#page={locator['page']}",
    )
    reader = pdfs.get(source)
    if reader is None:
        if spec["mime"] != "application/pdf":
            raise ValueError("Page selector requires a PDF source")
        return dict(citation, status="unavailable")
    if not 1 <= locator["page"] <= len(reader.pages):
        raise ValueError(f"Missing PDF page {source}/{locator['page']}")
    if locator["method"] == "text":
        text = " ".join((reader.pages[locator["page"] - 1].extract_text() or "").split())
        if any(anchor not in text for anchor in locator["anchors"]):
            raise ValueError(f"Unmatched text selector {source}/{locator['page']}")
        return dict(citation, status="text_anchor_verified")
    return dict(citation, status="manual_visual_on_pinned_page")


def observation_comparison(check, observations, claim, municipality):
    item = observations.get(check["cell"])
    if item is None:
        return "insufficient_evidence", None
    evidence = {
        key: item[key]
        for key in (
            "id",
            "value",
            "unit",
            "reference_date",
            "definition",
            "definition_id",
            "territory",
            "evidence",
        )
    }
    evidence["status"] = item["status"]
    evidence["source"] = item.get("source")
    if item["status"] != "observed":
        return "insufficient_evidence", evidence
    if (
        identity(item["territory"]) != municipality
        or item["reference_date"] != check["date"]
        or item["definition_id"] != check["definition"]
        or item["unit"] != claim["unit"]
        or item["sex"] != "total"
        or item["metric_id"] != "population_stock"
    ):
        return "not_comparable", evidence
    verdict = "supported" if item["value"] == check["value"] else "contradicted"
    return verdict, evidence


def assess(claim, observations, municipality):
    method = claim["method"]
    if method == "compare":
        return observation_comparison(claim["compare"], observations, claim, municipality)
    if method == "density":
        reported, residents, hectares = (
            Decimal(value.replace(" ", "").replace(",", "."))
            for value in claim["citation"]["anchors"]
        )
        calculated = (residents * 100 / hectares).quantize(Decimal(".01"), ROUND_HALF_UP)
        verdict = "supported" if reported == calculated else "contradicted"
        return verdict, dict(
            reported=str(reported),
            calculated=str(calculated),
            residents=int(residents),
            hectares=int(hectares),
            basis="internal_arithmetic",
        )
    verdicts = {
        "documented": "supported",
        "judgment": "not_factual_claim",
        "unverified": "insufficient_evidence",
        "incompatible": "not_comparable",
        "expired_context": "outdated_at_audit_date",
    }
    return verdicts[method], None


def current_finding(claim, verdict, comparison):
    """Describe only the result established by this run."""
    if verdict == "insufficient_evidence":
        if claim["method"] == "compare" and comparison is None:
            return f"Chýba pozorovanie {claim['compare']['cell']} potrebné na overenie údaja."
        if comparison is not None:
            return f"Pozorovanie {comparison['id']} má nepoužiteľný stav {comparison['status']}."
        return "Dostupné dôkazy nestačia na overenie tvrdenia."
    if verdict == "not_comparable":
        if comparison is None:
            return "Podklady nie sú porovnateľné."
        check = claim["compare"]
        return (
            f"Podklady nie sú porovnateľné. Dokument uvádza {check['value']} "
            f"({check['date']}, {check['definition']}), pozorovanie uvádza "
            f"{comparison['value']} ({comparison['reference_date']}, "
            f"{comparison['definition_id']})."
        )
    if comparison is not None:
        if claim["method"] == "density":
            reported, observed = comparison["reported"], comparison["calculated"]
            label = "prepočet z údajov tabuľky"
        else:
            reported, observed = claim["compare"]["value"], comparison["value"]
            label = f"pozorovanie {comparison['id']} k {comparison['reference_date']}"
        relation = "Hodnoty sa zhodujú" if verdict == "supported" else "Hodnoty sú v rozpore"
        return f"{relation}. Dokument uvádza {reported}, {label} dáva {observed}."
    return {
        "supported": "Zápis je doložený v citovanej časti dokumentu. Plnenie ostáva neoverené.",
        "not_factual_claim": "Ide o cieľ, úsudok alebo hypotézu bez verdiktu o pravdivosti.",
        "outdated_at_audit_date": "Uvedený plánovací podklad je k dátumu auditu zastaraný.",
    }[verdict]


def approval_record(config, inputs):
    approval = config.get("approval")
    if approval is None:
        return None
    source = approval["source"]
    spec = config["sources"][source]
    if spec["mime"] != "text/html":
        raise ValueError("Approval announcement requires HTML")
    raw = inputs[source]
    record = dict(approval, url=spec["url"], sha256=spec["sha256"])
    if raw is None:
        return dict(record, status="unavailable")
    text = " ".join(" ".join(Tables(raw.decode("utf-8")).text).split())
    if any(anchor not in text for anchor in approval["anchors"]):
        raise ValueError("Approval announcement selector mismatch")
    return dict(record, status="municipal_announcement_verified")


def audit(config, root, code):
    check_schema("sk-strategy-audit-input.schema.json", config)
    municipality = config["territory"]
    if code != municipality["code"]:
        raise ValueError("Requested municipality differs from reviewed input")
    audit_date = date.fromisoformat(config["audit_date"])
    docs = config["sources"]
    inputs = {key: read_source(root, spec) for key, spec in docs.items()}
    if inputs["prm"] is None:
        raise FileNotFoundError("Pinned program.pdf is unavailable")
    pdfs = {
        key: PdfReader(BytesIO(raw))
        for key, raw in inputs.items()
        if raw is not None and docs[key]["mime"] == "application/pdf"
    }
    place = locate(config["territory_citation"], docs, pdfs)
    if place["source"] != "prm" or place["method"] != "text" or code not in place["anchors"]:
        raise ValueError("Missing primary PDF municipality code selector")
    observations, upstream = (
        checked_observations(inputs["obs"], municipality)
        if inputs.get("obs") is not None
        else ({}, None)
    )
    scenario = (
        scenario_context(inputs["projection"], municipality, upstream)
        if inputs.get("projection") is not None
        else None
    )
    approval = approval_record(config, inputs)
    rows = []
    ids = {row["id"]: row["kind"] for row in config["claims"]}
    if len(ids) != len(config["claims"]):
        raise ValueError("Duplicate claim ID")
    for claim in config["claims"]:
        citation = locate(claim["citation"], docs, pdfs)
        if citation["source"] != "prm":
            raise ValueError("Claim must cite the primary program")
        evidence = [locate(entry, docs, pdfs) for entry in claim["evidence"]]
        if claim["details"] and ids.get(claim["details"]["goal"]) != "goal":
            raise ValueError("Measure must reference an existing goal")
        if claim["method"] == "expired_context":
            if date.fromisoformat(claim["reference"]) >= audit_date:
                raise ValueError("Outdated context requires an earlier explicit reference date")
        missing_document = any(item["status"] == "unavailable" for item in evidence)
        if missing_document:
            verdict, calculation = "insufficient_evidence", None
        else:
            verdict, calculation = assess(claim, observations, municipality)
        rows.append(
            dict(
                claim,
                citation=citation,
                evidence=evidence,
                territory=municipality,
                verdict=verdict,
                comparison=calculation,
                manual_finding=claim["finding"],
                finding=(
                    "Chýba dokument potrebný na overenie tvrdenia."
                    if missing_document
                    else current_finding(claim, verdict, calculation)
                ),
            )
        )
    inventory = {
        key: dict(spec, status="pinned" if inputs[key] is not None else "unavailable")
        for key, spec in docs.items()
    }
    key = dict(contract=CONTRACT, method=METHOD, config=config, inventory=inventory)
    return dict(
        contract=CONTRACT,
        method=METHOD,
        fingerprint=digest(key),
        status="partial",
        edition_status=(
            "approval_reported_by_city"
            if approval and approval["status"] == "municipal_announcement_verified"
            else "officially_posted_approval_unverified"
        ),
        approval=approval,
        territory=municipality,
        territory_evidence=place,
        audit_date=config["audit_date"],
        scope=config["scope"],
        coverage=dict(
            denominator=len(rows), by_verdict=dict(Counter(row["verdict"] for row in rows))
        ),
        scenario_context=scenario,
        sources=inventory,
        claims=rows,
    )

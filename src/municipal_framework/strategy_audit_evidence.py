"""Shared components extracted from strategy audit evidence."""

import csv
import hashlib
from pathlib import Path

AUDIT = Path("audit")

EVIDENCE_VERDICTS = {"supported", "partially_supported", "unsupported", "misleading"}

CHAIN_FIELDS = (
    "problem",
    "proposed_cause",
    "proposed_intervention",
    "direct_output",
    "resident_outcome",
    "strategic_impact",
    "assumptions_and_dependencies",
    "alternative_interventions",
    "outcome_indicator",
    "counterevidence_and_conditions",
)

OUTCOMES_UNVERIFIED = "not_verified"


def keyed_rows(path, width):
    records = {}
    with path.open(encoding="utf-8", newline="") as stream:
        for record in csv.reader(stream, delimiter="|", quoting=csv.QUOTE_NONE):
            if len(record) != width or record[0] in records:
                raise ValueError(f"{path.name}: malformed or duplicate row {record[:1]}")
            records[record[0]] = record[1:]
    return records


def evidence_sources(root, *, audit_dir=AUDIT):
    sources = {}
    for key, (relative, selector, public_url, name_cs) in keyed_rows(
        root / audit_dir / "sources.psv", 5
    ).items():
        data = (root / relative).read_bytes()
        selector = selector.replace("{pipe}", "|")
        matches = [
            i for i, line in enumerate(data.decode("utf-8").splitlines(), 1) if selector in line
        ]
        if len(matches) != 1:
            raise ValueError(f"{key}: expected one selector match, got {matches}")
        sources[key] = {
            "path": relative,
            "line": matches[0],
            "selector": selector,
            "sha256": hashlib.sha256(data).hexdigest(),
            "public_url": public_url,
            "name_cs": name_cs,
        }
    return sources


def evidence_labels(evidence_keys, sources):
    return "; ".join(sources[key]["name_cs"] for key in evidence_keys.split(",") if key)


def attach_swot_evidence(root, items, *, audit_dir=AUDIT):
    sources = evidence_sources(root, audit_dir=audit_dir)
    records = keyed_rows(root / audit_dir / "swot.tsv", 4)
    seen = set()
    for item in items:
        suffix = item["id"].rsplit("-", 1)[-1]
        item["previous_assessment"] = item["assessment"]
        item["evidence_keys"] = ""
        item["explanation_scope"] = "category"
        if suffix in records:
            seen.add(suffix)
            verdict, keys, explanation = records[suffix]
            if not explanation or (verdict in EVIDENCE_VERDICTS and not keys):
                raise ValueError(f"{item['id']}: empirical verdict needs evidence and explanation")
            item.update(
                assessment=verdict,
                evidence_keys=keys,
                evidence=evidence_labels(keys, sources),
                note_cs=explanation,
                explanation_scope="individual",
            )
        elif item["assessment"] in EVIDENCE_VERDICTS:
            raise ValueError(f"{item['id']}: empirical verdict lacks evidence review")
        elif item["note_cs"]:
            item["explanation_scope"] = "individual"
    if seen != set(records):
        raise ValueError("SWOT judgments include unidentified items")


def complete_chains(root, rows, dataset, *, audit_dir=AUDIT):
    sources = evidence_sources(root, audit_dir=audit_dir)
    records = keyed_rows(root / audit_dir / dataset, len(CHAIN_FIELDS) + 2)
    if {r["id"] for r in rows} != set(records):
        raise ValueError(f"{dataset}: chain identifiers differ from the programme")
    for row in rows:
        keys, *text = records[row["id"]]
        if not all(text):
            raise ValueError(f"{row['id']}: incomplete intervention chain")
        row.update(zip(CHAIN_FIELDS, text, strict=True))
        row.update(
            evidence_keys=keys,
            evidence_ref=evidence_labels(keys, sources),
            problem_evidence_status="bounded_local_evidence" if keys else "missing_local_evidence",
            effectiveness_status=OUTCOMES_UNVERIFIED,
            human_approval="pending",
        )
    return rows

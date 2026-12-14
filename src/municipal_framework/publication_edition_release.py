"""Shared components extracted from edition release."""

import hashlib
import json
import re
from pathlib import Path

STATES = ("review_candidate", "approved_public")

DECISIONS = ("approved", "excluded")

EXCLUDABLE = ("claim", "swot", "similarity")

REVIEW_MARKERS = (
    "čeká na schválení",
    "čekají na schválení",
    "čeká na nezávislou kontrolu",
    "Lidská kontrola",
    "Návrh k nezávislé kontrole",
    "doplní vydavatel",
    "Kandidát ke kontrole",
    "state/tasks",
)


def file_problems(dist: Path, manifest: dict) -> list[str]:
    """Files that differ from, are missing from or are added to the recorded inventory."""
    inventory_path = dist / "distribution-manifest.json"
    if inventory_path.is_file():
        recorded = {
            rel: v["sha256"]
            for rel, v in json.loads(inventory_path.read_text(encoding="utf-8"))["files"].items()
        }
        skip = {"distribution-manifest.json"}
    else:
        recorded = manifest.get("outputs_sha256") or {}
        skip = {"manifest.json"}
    if not recorded:
        return ["no file inventory to verify the edition against"]
    edition = not inventory_path.is_file()  # the edition inventory leaves out its sources
    actual = {
        str(p.relative_to(dist)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in dist.rglob("*")
        if p.is_file()
        and not p.name.startswith(".")
        and str(p.relative_to(dist)) not in skip
        and not (edition and "src" in p.relative_to(dist).parts)
    }
    out = [f"{rel}: differs from the recorded hash" for rel in sorted(recorded)
           if rel in actual and actual[rel] != recorded[rel]]  # fmt: skip
    out += [f"{rel}: recorded but missing" for rel in sorted(set(recorded) - set(actual))]
    out += [f"{rel}: not in the recorded inventory" for rel in sorted(set(actual) - set(recorded))]
    return out


def approved(release: dict) -> bool:
    return release["state"] == "approved_public"


def problems(release: dict, items: list[dict], digest: str | None) -> list[str]:
    """Why the edition cannot be published as an approved public edition."""
    out = []
    if not approved(release):
        out.append("state is review_candidate")
    for field in ("publisher", "contact", "human_review", "authorized_at"):
        if not release.get(field):
            out.append(f"{field} is not set")
    ids = {i["id"] for i in items}
    decided = release.get("approvals") or {}
    out += [f"no owner decision for {i}" for i in sorted(ids - set(decided))]
    out += [f"approval for unknown item {i}" for i in sorted(set(decided) - ids)]
    kinds = {i["id"]: i["kind"] for i in items}
    for item, verdict in sorted(decided.items()):
        if verdict != "excluded" or kinds.get(item) in (None, *EXCLUDABLE):
            continue
        if item == "AI-METHOD":
            out.append("AI-METHOD cannot be excluded; the AI disclosure is mandatory")
        else:
            out.append(
                f"{item} cannot be excluded: a {kinds[item]} is used across the edition; "
                "change its source wording and build a new candidate instead"
            )
    if digest is not None and release.get("candidate_input_digest") != digest:
        out.append("candidate_input_digest does not match the built edition")
    return out


def decision(release: dict, item_id: str) -> str:
    """'approved', 'excluded' or 'pending' for an item in the current state."""
    return (release.get("approvals") or {}).get(item_id, "pending")


def included(release: dict, item_id: str) -> bool:
    return not (approved(release) and decision(release, item_id) == "excluded")


def excluded(release: dict) -> set[str]:
    """IDs the owner left out of an approved build (empty for a review candidate)."""
    if not approved(release):
        return set()
    return {k for k, v in (release.get("approvals") or {}).items() if v == "excluded"}


def restrict(release: dict, register: dict, swot_rows: list[dict]) -> tuple[dict, list[dict]]:
    """The audit model and the SWOT register without the excluded items.

    Every page, table, count and download is generated from the returned copies, so an
    excluded assessment cannot survive in a summary, the print edition or a CSV.
    """
    out = excluded(release)
    if not out:
        return register, swot_rows
    similarity = dict(register["similarity"])
    similarity["material_matches"] = [
        m for m in similarity["material_matches"] if f"SIM-{m['id']}" not in out
    ]
    restricted = {
        **register,
        "claims": [c for c in register["claims"] if c["id"] not in out],
        "swot": [r for r in register["swot"] if r["id"] not in out],
        "similarity": similarity,
        "excluded_count": len(out),
    }
    return restricted, [r for r in swot_rows if r["id"] not in out]


def excluded_traces(release: dict, register: dict, files: dict[str, bytes]) -> list[str]:
    """Excluded IDs or their conclusion text that still occur in generated files.

    The plan's own wording may stay (it is the source being quoted); our identifier and
    our explanation of an excluded assessment may not.
    """
    out = excluded(release)
    needles = {i: [i] for i in out}
    for c in register["claims"]:
        if c["id"] in out:
            needles[c["id"]] += [c["explanation"]]
    for r in register["swot"]:
        if r["id"] in out and r.get("note_cs"):
            needles[r["id"]] += [r["note_cs"]]
    for m in register["similarity"]["material_matches"]:
        if f"SIM-{m['id']}" in out:
            needles[f"SIM-{m['id']}"] = [
                m["id"],
                m.get("independent_review", {}).get("observation_cs", ""),
            ]
    found = []
    for rel, data in sorted(files.items()):
        text = data.decode("utf-8", "ignore")
        for item, texts in sorted(needles.items()):
            if any(t and t in text for t in texts):
                found.append(f"{rel}: excluded item {item}")
    return found


def review_label(release: dict, item_id: str, material: bool) -> str:
    """Truthful Czech label of the review status of one audit item."""
    if not approved(release):
        return "posouzení připravila umělá inteligence; vlastník ho zatím neschválil"
    if material and decision(release, item_id) == "approved":
        return "posouzení připravila umělá inteligence; znění schválil vlastník projektu"
    return "posouzení připravila umělá inteligence; člověk ho jednotlivě nekontroloval"


def scan(dist: Path, internal_ids: re.Pattern | None = None) -> list[str]:
    """Review-only markers and internal identifiers in the visible text of public pages."""
    found = []
    for path in sorted(dist.rglob("*.html")):
        if "software-source" in path.parts or "src" in path.relative_to(dist).parts:
            continue
        text = re.sub(r"<[^>]+>", " ", path.read_text(encoding="utf-8"))
        text = " ".join(text.split())
        for marker in REVIEW_MARKERS:
            if marker in text:
                found.append(f"{path.relative_to(dist)}: {marker!r}")
        for m in sorted(set(internal_ids.findall(text)) if internal_ids is not None else ()):
            found.append(f"{path.relative_to(dist)}: internal identifier {m}")
    return found

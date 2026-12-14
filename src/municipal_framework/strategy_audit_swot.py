"""Shared components extracted from strategy audit swot."""

from __future__ import annotations

import re

ACTIONS = (
    "rozvoj", "podpora", "zavedení", "zavádění", "modernizace", "posílení", "posilování",
    "využití", "revitalizace", "obnova", "výstavba", "zlepšení", "lepší", "adaptace", "rozšíření",
    "zkvalitnění", "propojení", "budování", "realizace", "příprava", "spolupráce",
)  # fmt: skip

MATCH = 0.5


def _stems(text: str) -> set[str]:
    return {w[:6] for w in re.findall(r"\w+", text.lower()) if len(w) >= 5}


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def flag(register: list[dict], place_pattern: re.Pattern) -> list[dict]:
    summary = [i for i in register if i["scope"] == "summary"]
    thematic = [i for i in register if i["scope"] == "thematic"]
    stems = {i["id"]: _stems(i["text"]) for i in register}
    for item in register:
        first = re.findall(r"\w+", item["text"].lower())[:1]
        item["action_as_opportunity"] = (
            item["quadrant"] == "O" and bool(first) and first[0] in ACTIONS
        )
        item["place_specific"] = bool(place_pattern.search(item["text"]))
        pool = thematic if item["scope"] == "summary" else summary
        best = max(pool, key=lambda o: _jaccard(stems[item["id"]], stems[o["id"]]), default=None)
        score = _jaccard(stems[item["id"]], stems[best["id"]]) if best else 0.0
        item["best_match_id"] = best["id"] if best and score >= MATCH else ""
        item["best_match_score"] = round(score, 3)
        item["best_match_same_quadrant"] = bool(
            best and score >= MATCH and best["quadrant"] == item["quadrant"]
        )
    return register


FIELDS = [
    "id", "pdf_page", "scope", "theme", "theme_title", "quadrant", "text", "action_as_opportunity",
    "place_specific", "best_match_id", "best_match_score", "best_match_same_quadrant", "s34_claims",
    "nature", "evidence", "assessment", "note", "note_cs",
    "previous_assessment", "evidence_keys", "explanation_scope",
]  # fmt: skip

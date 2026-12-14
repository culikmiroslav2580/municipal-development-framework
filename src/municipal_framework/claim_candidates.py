"""Rule-based detection of claim candidates in Czech strategic documents (S34 Workstream A).

Municipality-independent. Every sentence or bullet item of the audited pages becomes a
candidate with flags; nothing is dropped here. The flags only order the manual review and
let a disposition rule be checked: a unit with an empirical flag (number, comparison, cause,
prediction, history) must be either linked to a claim in the register or excluded with a
recorded reason. Units without such a flag may be excluded by rule (heading, programme
statement), and the rule is recorded too, so the selection can be audited.

The markers are deliberately broad: a false flag costs a review minute, a missed flag could
hide a claim.
"""

from __future__ import annotations

import re

from municipal_framework.document_text import Unit, normalize

FLAGS = ("numerical", "comparative", "causal", "predictive", "historical", "normative")
EMPIRICAL = ("numerical", "comparative", "causal", "predictive", "historical")

_PATTERNS = {
    "numerical": [r"\d", r"\b(polovin|třetin|čtvrtin|většin|menšin)\w*", r"\bprocent"],
    "comparative": [
        r"\b(více|méně|vyšší\w*|nižší\w*|nejvyšší\w*|nejnižší\w*|nejvíce|nejméně)\b",
        r"\b(větší\w*|menší\w*|největší\w*|nejmenší\w*|lepší\w*|horší\w*)\b",
        r"\b(oproti|ve srovnání|v porovnání|na rozdíl|než)\b",
        r"\b(roste|rostou|rostl\w*|klesá|klesaj\w*|klesl\w*|pokles\w*|nárůst\w*|úbyt\w*|růst\w*)\b",
        r"\b(zhoršuj\w*|zlepšuj\w*|zvyšuj\w*|snižuj\w*|stárn\w*|nadprůměrn\w*|podprůměrn\w*)\b",
        r"\b(vysok\w*|nízk\w*|relativně|výrazn\w*|významn\w*)\b",
    ],
    "causal": [
        r"\b(způsoben\w*|v důsledku|díky|kvůli|z důvodu|proto|tudíž|a tak|tak se)\b",
        r"\b(vede k|vedou k|vedl\w* k|má za následek|ovlivň\w*|spojen\w* s|souvis\w*)\b",
        r"\b(příčin\w*|důsledk\w*|dopad\w*|vliv\w*|potvrzuj\w*|což)\b",
        r"\b(komplikuj\w*|umožňuj\w*|omezuj\w*|zužuj\w*|brání|snižuje|zvyšuje)\b",
    ],
    "predictive": [
        r"\b(bude|budou|bylo by|by\b|prognóz\w*|scénář\w*|očekáv\w*|předpoklád\w*)",
        r"\bdo roku 20\d\d\b",
        r"\b(v budoucnu|výhledově|ve střednědobém|v dlouhodobém)\b",
    ],
    "historical": [
        r"\b(1[0-9]{3}|20[0-2][0-9])\b",
        r"\b(historick\w*|založen\w*|v minulosti|původně|v letech|v roce|od roku)\b",
        r"\b(v posledních letech|dlouhodob\w*)\b",
    ],
    "normative": [
        r"\b(je třeba|je nutné|je potřeba|měl\w* by|musí|nezbytn\w*|doporuč\w*)\b",
        r"^(zvýšení|podpora|rozvoj|investice|motivace|posílení|zlepšení|zajištění|vytvoření)\b",
        r"\b(cíl\w*|opatření|priorit\w*|vize|záměr\w*|aktivit\w*)\b",
    ],
}
_COMPILED = {k: [re.compile(p) for p in v] for k, v in _PATTERNS.items()}


def flags(text: str) -> list[str]:
    norm = normalize(text)
    return [name for name in FLAGS if any(p.search(norm) for p in _COMPILED[name])]


def candidate_id(doc_id: str, unit: Unit, occurrence: int = 1) -> str:
    """Stable across reruns: document, page and the normalized text, not the position.

    Identical text repeated on one page (for example "1." list numbers) gets an occurrence
    suffix in reading order: ``-2``, ``-3``."""
    base = f"{doc_id}-p{unit.page:03d}-{unit.key}"
    return base if occurrence == 1 else f"{base}-{occurrence}"


def candidates(doc_id: str, page_units: list[Unit]) -> list[dict]:
    """Candidates of all units in reading order, with unique identifiers."""
    seen: dict[tuple[int, str], int] = {}
    out = []
    for unit in page_units:
        n = seen.get((unit.page, unit.key), 0) + 1
        seen[(unit.page, unit.key)] = n
        out.append(candidate(doc_id, unit, n))
    return out


def candidate(doc_id: str, unit: Unit, occurrence: int = 1) -> dict:
    found = flags(unit.text)
    return {
        "id": candidate_id(doc_id, unit, occurrence),
        "document": doc_id,
        "pdf_page": unit.page,
        "kind": unit.kind,
        "text": unit.text,
        "start": unit.start,
        "end": unit.end,
        "flags": found,
        "empirical": any(f in EMPIRICAL for f in found) and unit.kind != "heading",
    }

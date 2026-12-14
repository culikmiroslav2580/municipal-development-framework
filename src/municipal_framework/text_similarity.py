"""Deterministic text similarity between Czech documents (S34 Workstream B).

Municipality-independent. Compares the text units (sentences, bullet items) of a target
document with the units of every corpus document and reports candidate matches. A match is
a fact about two texts, never a finding about authorship, direction of copying or intent.

Methods, all local and deterministic (no external service receives any text):

- ``exact``: identical unit after normalization (case, dashes, quotes, spaces, digit groups).
- ``passage``: shared word 7-grams of stemmed tokens; consecutive target units that share
  n-grams with the same source document form one passage. Score = share of the target
  passage's 7-grams found in the source document (containment).
- ``near_duplicate``: ``difflib`` similarity ratio of the normalized units, for unit pairs
  that share at least one 4-gram. Tolerates OCR noise, inflection and small edits.
- ``lexical``: TF-IDF cosine similarity of stemmed content words. This is the only
  "semantic" method: it finds rephrased passages that reuse vocabulary. It is a candidate
  generator for human review, not evidence of copying; no embedding model is used.
- ``numbers``: two units that share at least two distinctive numbers (not years, not small
  counts). Used for table and figure comparison.
- ``known_error``: occurrences of a configured unusual value (for example a wrong census
  figure) in any document.

Boilerplate: a 7-gram that occurs in at least ``boilerplate_docs`` corpus documents (for
example text required by a national methodology) is template text. Its share in a match is
reported; a match made mostly of template text is not treated as material.
"""

from __future__ import annotations

import difflib
import hashlib
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from municipal_framework.document_text import Unit, normalize, stem, tokens

STOPWORDS = set(
    """a aby ale ani ani anebo ano asi az až bez bude budou by byl byla byli bylo byly být co
    což či da do i jak jako je jeho jej její jejich jen jenž ještě již jsem jsme jsou k kde
    kdy kdyz když ke která které který kteří ma má mají mezi mi mu na nad nam nebo nejsou
    není než o od po pod podle pokud pro proto při s se si sice svého své svůj ta tak také
    tam tato té tedy ten tento této tím to tohoto tom tomto tomu toto tu tuto ty u už v ve
    více však vše z za ze že""".split()
)
DIGITS = re.compile(r"\d")


@dataclass
class Prepared:
    doc: str
    unit: Unit
    uid: str
    norm: str
    stems: list[str]
    content: list[str]
    grams7: set[tuple[str, ...]] = field(default_factory=set)
    grams4: set[tuple[str, ...]] = field(default_factory=set)
    numbers: set[str] = field(default_factory=set)


def _grams(seq: list[str], n: int) -> set[tuple[str, ...]]:
    return {tuple(seq[i : i + n]) for i in range(len(seq) - n + 1)}


def distinctive_numbers(text: str) -> set[str]:
    """Numbers that identify a value: three or more digits or with decimals, not years."""
    out = set()
    for raw in re.findall(r"\d+(?:,\d+)?", normalize(text)):
        if "," in raw:
            out.add(raw)
            continue
        value = int(raw)
        if 1800 <= value <= 2100:
            continue
        if value >= 100:
            out.add(raw)
    return out


def prepare(doc: str, units: list[tuple[str, Unit]]) -> list[Prepared]:
    out = []
    for uid, unit in units:
        toks = tokens(unit.text)
        stems = [stem(t) for t in toks]
        content = [s for t, s in zip(toks, stems, strict=True) if t not in STOPWORDS]
        p = Prepared(doc, unit, uid, normalize(unit.text), stems, content)
        p.grams7 = _grams(stems, 7)
        p.grams4 = _grams(stems, 4)
        p.numbers = distinctive_numbers(unit.text)
        out.append(p)
    return out


def aligned_excerpt(left: str, right: str, limit: int = 18) -> tuple[str, str, int]:
    """Locate a shared stem block while slicing the original text at token boundaries."""
    pattern = r"[0-9]+(?:[ ,\u00a0.][0-9]+)*|[^\W\d_]+"
    left_spans = list(re.finditer(pattern, left))
    right_spans = list(re.finditer(pattern, right))

    def comparable(spans):
        return [stem(normalize(m[0])) for m in spans]

    match = difflib.SequenceMatcher(
        None, comparable(left_spans), comparable(right_spans), autojunk=False
    ).find_longest_match()
    if not match.size:
        return "", "", 0
    size = min(match.size, limit)
    return (
        left[left_spans[match.a].start() : left_spans[match.a + size - 1].end()],
        right[right_spans[match.b].start() : right_spans[match.b + size - 1].end()],
        match.size,
    )


def boilerplate_grams(corpus: dict[str, list[Prepared]], min_docs: int) -> set[tuple[str, ...]]:
    """7-grams present in at least ``min_docs`` corpus documents."""
    seen: Counter = Counter()
    for units in corpus.values():
        grams = set()
        for p in units:
            grams |= p.grams7
        seen.update(grams)
    return {g for g, n in seen.items() if n >= min_docs}


def _match_id(target: str, source: str, method: str) -> str:
    return hashlib.sha256(f"{target}|{source}|{method}".encode()).hexdigest()[:12]


def _record(t: Prepared, s: Prepared, method: str, score: float, boiler: set) -> dict:
    shared = t.grams7 & s.grams7
    return {
        "id": _match_id(t.uid, s.uid, method),
        "method": method,
        "score": round(score, 3),
        "target_unit": t.uid,
        "target_page": t.unit.page,
        "target_text": t.unit.text,
        "source_document": s.doc,
        "source_unit": s.uid,
        "source_page": s.unit.page,
        "source_text": s.unit.text,
        "shared_numbers": sorted(t.numbers & s.numbers),
        "boilerplate_share": round(len(shared & boiler) / len(shared), 3) if shared else 0.0,
    }


def compare(
    target: list[Prepared],
    corpus: dict[str, list[Prepared]],
    *,
    boilerplate_docs: int = 3,
    near_threshold: float = 0.8,
    lexical_threshold: float = 0.55,
    min_tokens: int = 8,
) -> dict:
    """All candidate matches of ``target`` units against every corpus document."""
    boiler = boilerplate_grams(corpus, boilerplate_docs) if boilerplate_docs else set()
    exact, near, lexical, numeric = [], [], [], []
    passages = []

    # Document frequency of content stems over target and corpus units (for TF-IDF).
    all_units = target + [p for units in corpus.values() for p in units]
    df: Counter = Counter()
    for p in all_units:
        df.update(set(p.content))
    n_units = len(all_units)

    def vector(p: Prepared) -> dict[str, float]:
        tf = Counter(p.content)
        vec = {w: c * math.log(n_units / df[w]) for w, c in tf.items() if df[w]}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {w: v / norm for w, v in vec.items()}

    target_vectors = {p.uid: vector(p) for p in target}

    for doc, units in sorted(corpus.items()):
        by_norm = defaultdict(list)
        by_gram4 = defaultdict(list)
        by_stem = defaultdict(list)
        by_number = defaultdict(list)
        doc_grams7: set = set()
        for i, p in enumerate(units):
            by_norm[p.norm].append(p)
            for g in p.grams4:
                by_gram4[g].append(i)
            for w in set(p.content):
                if df[w] <= max(5, n_units // 200):
                    by_stem[w].append(i)
            for num in p.numbers:
                by_number[num].append(i)
            doc_grams7 |= p.grams7

        # Passages: runs of consecutive target units sharing 7-grams with this document.
        run: list[Prepared] = []

        def close_run():
            if not run:
                return
            grams = set().union(*(p.grams7 for p in run))
            shared = grams & doc_grams7
            if grams and len(shared) >= 3:
                passages.append(
                    {
                        "id": _match_id(run[0].uid, doc, "passage"),
                        "method": "passage",
                        "source_document": doc,
                        "target_units": [p.uid for p in run],
                        "target_pages": sorted({p.unit.page for p in run}),
                        "containment": round(len(shared) / len(grams), 3),
                        "shared_7grams": len(shared),
                        "boilerplate_share": round(len(shared & boiler) / len(shared), 3),
                    }
                )
            run.clear()

        for t in target:
            if t.grams7 & doc_grams7:
                run.append(t)
            else:
                close_run()
        close_run()

        for t in target:
            if len(t.stems) < min_tokens:
                continue
            for s in by_norm.get(t.norm, []):
                exact.append(_record(t, s, "exact", 1.0, boiler))
            seen = set()
            for g in t.grams4:
                seen.update(by_gram4.get(g, ()))
            for i in sorted(seen):
                s = units[i]
                if s.norm == t.norm or len(s.stems) < min_tokens:
                    continue
                ratio = difflib.SequenceMatcher(None, t.norm, s.norm, autojunk=False).ratio()
                if ratio >= near_threshold:
                    near.append(_record(t, s, "near_duplicate", ratio, boiler))
            cands = Counter()
            for w in set(t.content):
                for i in by_stem.get(w, ()):
                    cands[i] += 1
            best = None
            tv = target_vectors[t.uid]
            for i, shared_rare in cands.items():
                if shared_rare < 2:
                    continue
                s = units[i]
                sv = vector(s)
                cos = sum(v * sv.get(w, 0.0) for w, v in tv.items())
                if cos >= lexical_threshold and (best is None or cos > best[0]):
                    best = (cos, s)
            if best:
                lexical.append(_record(t, best[1], "lexical", best[0], boiler))
            hits = Counter()
            for num in t.numbers:
                for i in by_number.get(num, ()):
                    hits[i] += 1
            for i, n in sorted(hits.items()):
                if n >= 2:
                    numeric.append(_record(t, units[i], "numbers", float(n), boiler))

    def key(r):
        return (r["source_document"], r.get("target_unit", ""), r.get("source_unit", ""))

    return {
        "exact": sorted(exact, key=key),
        "near_duplicate": sorted(near, key=key),
        "lexical": sorted(lexical, key=key),
        "numbers": sorted(numeric, key=key),
        "passage": sorted(passages, key=lambda r: (r["source_document"], r["target_units"][0])),
    }


def known_errors(docs: dict[str, list[Prepared]], patterns: dict[str, str]) -> list[dict]:
    """Occurrences of configured unusual values (regular expressions over normalized text)."""
    out = []
    for name, pattern in sorted(patterns.items()):
        rx = re.compile(pattern)
        for doc, units in sorted(docs.items()):
            for p in units:
                if rx.search(p.norm):
                    out.append(
                        {
                            "error": name,
                            "document": doc,
                            "unit": p.uid,
                            "page": p.unit.page,
                            "text": p.unit.text,
                        }
                    )
    return out


CITATION = re.compile(
    r"(zdroj\w*\s*:?[^.;]{0,120}|\((?:[^()]{0,80}\b(?:19|20)\d\d[^()]{0,40})\)|"
    r"\b(?:podle|dle)\s+(?:čsú|sldb|mpsv|údajů|dat)[^.;]{0,80})",
    re.IGNORECASE,
)


def citations(text: str) -> list[str]:
    """Source references written in a text ("Zdroj: ...", "(... 2011)", "podle ČSÚ ...")."""
    return [m.group(0).strip() for m in CITATION.finditer(text)]


def has_digits(text: str) -> bool:
    return bool(DIGITS.search(text))

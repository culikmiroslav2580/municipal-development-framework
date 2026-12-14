"""Deterministic text extraction and normalization of Czech documents (S34 Workstream A, B, D).

Municipality-independent. The original page text is kept for verification; normalized forms are
derived from it and never replace it. Functions:

- ``page_texts``: page text of a PDF (PyMuPDF), or of a plain-text file split on form feeds.
- ``clean_page``: drop running headers and page numbers, join hyphenated line breaks.
- ``units``: split a cleaned page into sentences and bullet items with character offsets.
- ``normalize``: comparison form (Unicode NFC, lower case, unified dashes, quotes and spaces,
  digit groups joined, optional removal of diacritics).
- ``tokens`` and ``stem``: word tokens and a light Czech suffix stemmer for inflection-tolerant
  matching. The stemmer is deliberately simple and conservative; it is a matching aid, not
  linguistic analysis.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

BULLETS = "•▪◦●○■□–-*·"
# Abbreviations after which a full stop does not end a sentence.
ABBREVIATIONS = {
    "tj",
    "tzv",
    "např",
    "apod",
    "atd",
    "resp",
    "č",
    "s",
    "r",
    "mil",
    "tis",
    "mld",
    "kč",
    "ha",
    "km",
    "cca",
    "př",
    "vč",
    "popř",
    "ul",
    "nám",
    "p",
    "o",
    "a",
    "sb",
    "odst",
    "písm",
    "čl",
    "zák",
    "obr",
    "tab",
    "str",
    "doc",
    "mgr",
    "ing",
    "bc",
    "phd",
    "rndr",
    "judr",
    "mudr",
    "prof",
    "arch",
    "aj",
    "mj",
    "zejm",
    "min",
    "max",
    "pozn",
}


@dataclass(frozen=True)
class Unit:
    """A sentence or bullet item on a page; ``start`` and ``end`` index the cleaned page text."""

    page: int
    index: int
    kind: str
    text: str
    start: int
    end: int

    @property
    def key(self) -> str:
        return unit_key(self.text)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def page_texts(path: Path) -> list[str]:
    """Page texts in reading order as PyMuPDF extracts them (1st element = PDF page 1)."""
    if path.suffix.lower() in {".txt", ".md"}:
        return path.read_text(encoding="utf-8").split("\f")
    import fitz  # PyMuPDF, optional dependency group "soil"

    with fitz.open(path) as doc:
        return [page.get_text() for page in doc]


def clean_page(text: str, header_patterns: tuple[str, ...] = ()) -> str:
    """Remove header and page-number lines and join hyphenated line breaks.

    Line breaks inside paragraphs become spaces; bullet items start a new line so that
    ``units`` can split them."""
    lines = [line.rstrip() for line in text.replace("\r", "").split("\n")]
    kept: list[str] = []
    for line in lines:
        bare = line.strip()
        if not bare:
            kept.append("")
            continue
        if re.fullmatch(r"\d{1,3}", bare):
            continue
        if any(re.fullmatch(p, bare) for p in header_patterns):
            continue
        kept.append(bare)
    out: list[str] = []
    for line in kept:
        if not line:
            if out and out[-1] != "\n":
                out.append("\n")
            continue
        starts_bullet = line[0] in BULLETS and len(line) > 1 and line[1] in " \t"
        heading = is_heading(line)
        prev_line = out[-1].strip() if out else ""
        # A capitalised line after a finished bullet item starts a new paragraph.
        after_bullet = prev_line[:1] in BULLETS and prev_line[-1:] in ".!?:;" and line[:1].isupper()
        if (
            heading
            or starts_bullet
            or after_bullet
            or not out
            or out[-1] == "\n"
            or is_heading(prev_line)
        ):
            out.append(("\n" if out and out[-1] != "\n" else "") + line)
            continue
        prev = out[-1]
        if re.search(r"\w-$", prev) and line[:1].islower():
            out[-1] = prev[:-1] + line
        else:
            out[-1] = prev + " " + line
    text = "".join(out)
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{2,}", "\n", text).strip()


def is_heading(line: str) -> bool:
    """A numbered section heading such as "2.2 Obyvatelstvo" or "2.4.3 Struktura bytového fondu"."""
    return bool(re.fullmatch(r"\d+(?:\.\d+)+\.?\s+[^\s].{0,90}", line)) and not line.endswith(".")


_SENT_END = re.compile(r"(?<=[.!?…])\s+(?=[„\"(]?[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ0-9•])")


def _split_sentences(block: str) -> list[tuple[int, int]]:
    spans, start = [], 0
    for m in _SENT_END.finditer(block):
        before = block[start : m.start()]
        word = re.search(r"(\w+)\.$", before)
        if word and word.group(1).lower() in ABBREVIATIONS:
            continue
        if re.search(r"\b\d{1,2}\.$", before) and re.match(r"\d", block[m.end() :]):
            continue  # dates such as "1. 1. 2025"
        if re.search(r"\b\d{1,2}\.\s*\d{1,2}\.$", before):
            continue
        spans.append((start, m.start()))
        start = m.end()
    spans.append((start, len(block)))
    return [(a, b) for a, b in spans if block[a:b].strip()]


def units(page_text: str, page: int) -> list[Unit]:
    """Sentences and bullet items of a cleaned page, with offsets into ``page_text``."""
    result: list[Unit] = []
    offset = 0
    for line in page_text.split("\n"):
        base = page_text.index(line, offset) if line else offset
        offset = base + len(line)
        if not line.strip():
            continue
        is_bullet = line[0] in BULLETS and len(line) > 1 and line[1] in " \t"
        if is_heading(line.strip()):
            text = line.strip()
            start = base + line.index(text)
            result.append(Unit(page, len(result), "heading", text, start, start + len(text)))
            continue
        body_start = base + (2 if is_bullet else 0)
        body = page_text[body_start : base + len(line)]
        for a, b in _split_sentences(body):
            text = body[a:b].strip()
            lead = len(body[a:b]) - len(body[a:b].lstrip())
            result.append(
                Unit(
                    page=page,
                    index=len(result),
                    kind="bullet" if is_bullet else "sentence",
                    text=text,
                    start=body_start + a + lead,
                    end=body_start + a + lead + len(text),
                )
            )
    return result


_DASHES = str.maketrans({"–": "-", "—": "-", "−": "-", "‑": "-", "‐": "-"})
_QUOTES = str.maketrans({"„": '"', "“": '"', "”": '"', "‚": "'", "‘": "'", "’": "'"})


def strip_diacritics(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def normalize(text: str, diacritics: bool = True) -> str:
    """Comparison form: NFC, lower case, unified dashes and quotes, joined digit groups
    and numeric ranges."""
    text = unicodedata.normalize("NFC", text).translate(_DASHES).translate(_QUOTES)
    text = text.replace(" ", " ").replace(" ", " ").lower()
    text = re.sub(r"(?<=\d)[ .](?=\d{3}\b)", "", text)  # 9 332 -> 9332, 9.332 -> 9332
    text = re.sub(r"(?<=\d) ?- ?(?=\d)", "-", text)  # 350 - 400 -> 350-400
    text = re.sub(r"\s+", " ", text).strip()
    return text if diacritics else strip_diacritics(text)


def unit_key(text: str) -> str:
    """Stable identifier fragment of a text unit, independent of its position."""
    return hashlib.sha256(normalize(text).encode()).hexdigest()[:10]


_WORD = re.compile(r"[0-9]+(?:[,.][0-9]+)?|[^\W\d_]+", re.UNICODE)

# Longest suffixes first; a stem keeps at least four characters.
_SUFFIXES = sorted(
    """ech ách ích ém ím ým ou ami emi ovi ové ového ovému ovým ových ovými ého ému ých ými
    ost osti ostí ostem ostech ostmi ení ením eních ením ání ánímu áních ánim
    a e i o u y á é í ó ú ů ý
    ě ům em om um ům ěmi ech ích ách ům""".split(),
    key=len,
    reverse=True,
)


def tokens(text: str) -> list[str]:
    return _WORD.findall(normalize(text))


def stem(token: str) -> str:
    if token[:1].isdigit():
        return token
    for suffix in _SUFFIXES:
        if token.endswith(suffix) and len(token) - len(suffix) >= 4:
            return strip_diacritics(token[: -len(suffix)])
    return strip_diacritics(token)


def numbers(text: str) -> list[str]:
    """Numbers in a text in normalized form (digit groups joined, decimal comma kept)."""
    return re.findall(r"\d+(?:,\d+)?", normalize(text))

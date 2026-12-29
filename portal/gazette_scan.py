"""Bounded, resumable scan of official Slov-Lex static promulgated HTML.

Only the metadata and narrow relationship signals are exported. The HTML
edition is informative; legal effect requires the authoritative PDF and review.
A missing number is a boundary OR gap, never evidence of complete coverage.
"""
import hashlib
import json
import re
from datetime import date, datetime
from html.parser import HTMLParser
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

HOST = "static.slov-lex.sk"
MAX_BYTES = 5_000_000
LAW = re.compile(r"(?<![\d/])(\d{1,5})\s*/\s*((?:19|20)\d{2})(?![\d/])")
DATE = r"\d{1,2}\.\s*\d{1,2}\.\s*\d{4}"


def document_url(year, number):
    return f"https://{HOST}/static/SK/ZZ/{year}/{number}/vyhlasene_znenie.html"


def pdf_url(year, number):
    return f"https://{HOST}/pdf/SK/ZZ/{year}/{number}/ZZ_{year}_{number}.pdf"


def normalize(value):
    return " ".join(value.split())


def iso_date(value):
    try:
        d, m, y = map(int, re.split(r"\s*\.\s*", value))
        return date(y, m, d).isoformat()
    except (ValueError, TypeError):
        return None


class Document(HTMLParser):
    """Keep visible text and first-cell IDs in explicitly labelled relations."""
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0
        self.relation = None
        self.table_depth = 0
        self.cells = None
        self.cell = None
        self.relations = {"amends": set(), "repeals": set()}

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.skip += 1
        if self.skip:
            return
        if tag == "table":
            self.table_depth += 1
        if self.relation and self.table_depth and tag == "tr":
            self.cells = []
        if self.cells is not None and tag in {"td", "th"}:
            self.cell = []

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"}:
            self.skip = max(0, self.skip - 1)
        if self.skip:
            return
        if tag in {"td", "th"} and self.cell is not None:
            self.cells.append(normalize("".join(self.cell)))
            self.cell = None
        if tag == "tr" and self.cells is not None:
            match = LAW.fullmatch(re.sub(r"\s*(?:Z\.\s*z\.|Zb\.)\s*$", "", self.cells[0])) if self.cells else None
            if match and self.relation:
                self.relations[self.relation].add(f"{int(match[1])}/{match[2]}")
            self.cells = None
        if tag == "table":
            self.table_depth = max(0, self.table_depth - 1)
            if not self.table_depth:
                self.relation = None

    def handle_data(self, data):
        if self.skip:
            return
        self.parts.append(data)
        label = normalize(data).casefold()
        if label == "predpis mení":
            self.relation = "amends"
        elif label == "predpis ruší":
            self.relation = "repeals"
        elif label.startswith("predpis ") and not self.table_depth:
            self.relation = None
        if self.cell is not None:
            self.cell.append(data)


def parse_document(raw, year, number, topics, classify):
    if len(raw) > MAX_BYTES:
        raise ValueError("Static document exceeds size limit")
    page = Document()
    page.feed(raw.decode("utf-8-sig", errors="strict"))
    text = normalize(" ".join(page.parts))
    identity = re.search(r"Číslo predpisu:\s*(\d{1,5})\s*/\s*(\d{4})\s*(?:Z\.\s*z\.|Zb\.)", text)
    title = re.search(r"Názov:\s*(.{3,1200}?)\s+Typ:\s*(.{2,100}?)\s+Dátum (?:schválenia|vyhlásenia):", text)
    published = re.search(r"Dátum vyhlásenia:\s*(" + DATE + r")", text)
    if not identity or (int(identity[1]), int(identity[2])) != (number, year) or not title or not published:
        raise ValueError(f"Static document identity/metadata invalid: {number}/{year}")
    publication = iso_date(published[1])
    if not publication or publication[:4] != str(year):
        raise ValueError("Invalid publication date")
    name, kind = normalize(title[1]), normalize(title[2])
    if len(name) < 10 or "Vyhlásené znenie" not in text:
        raise ValueError("Not a readable promulgated document")
    approved = re.search(r"Dátum schválenia:\s*(" + DATE + r")", text)
    procedure = re.search(r"Legislatívny proces:\s*(LP/\d{4}/\d+)", text)
    history = re.search(r"Dátum účinnosti\s+Novela\s+(.{0,5000}?)\s+Obsah", text)
    versions = sorted({d for value in re.findall(r"(" + DATE + r")\s*[-–]", history[1] if history else "")
                       if (d := iso_date(value))})
    watched = {law for topic in topics for law in topic.get("law_ids", [])}
    all_ids = {f"{int(m[1])}/{m[2]}" for m in LAW.finditer(text)}
    ident = f"{number}/{year}"
    amends, repeals = page.relations["amends"], page.relations["repeals"]
    related = (amends | repeals) & watched - {ident}
    cited = (all_ids & watched) - related - {ident}
    categories = classify(name + " " + " ".join(sorted(related | cited)), topics)
    doc = dict(act_id=ident, title=name[:350], law_kind=kind, publication_date=publication,
               approved_date=iso_date(approved[1]) if approved else None,
               procedure_id=procedure[1] if procedure else None, effective_versions=versions,
               amends=sorted(amends), repeals=sorted(repeals), watched_relations=sorted(related),
               watched_mentions=sorted(cited), pdf_url=pdf_url(year, number),
               document_sha256=hashlib.sha256(raw).hexdigest(),
               url=document_url(year, number), categories=categories,
               status="neoverený právny dopad", deadline=None)
    return doc


class StaticRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlsplit(newurl)
        if parsed.scheme != "https" or parsed.hostname != HOST or parsed.username or parsed.password or parsed.port not in (None, 443):
            raise ValueError("Off-domain static-document redirect rejected")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_document(year, number):
    url = document_url(year, number)
    req = Request(url, headers={"User-Agent": "MDF-Handlova/1.0 (public source monitoring)"})
    try:
        with build_opener(StaticRedirect()).open(req, timeout=8) as response:
            if response.geturl() != url or response.headers.get_content_type() != "text/html":
                raise ValueError("Unexpected document URL or content type")
            return response.read(MAX_BYTES + 1)
    except HTTPError as exc:
        if exc.code == 404 and exc.geturl() == url:
            return None
        raise


def scan(source, topics, classify, prior, as_of, fetch=fetch_document):
    """Return fingerprint, thematic documents, resume-state, and optional error.

    Never cross a missing/invalid number; verified prefix persists even when a
    later request fails. At year rollover inspect both years in January.
    """
    day = datetime.fromisoformat(as_of).date()
    seed_year, seed_number = source["start_year"], source["start_number"]
    years = [day.year]
    if day.month == 1 and day.year > seed_year:
        years.append(day.year - 1)
    old = prior or {}
    cursors = dict(old.get("next_by_year", {}))
    anchors = dict(old.get("anchor_hashes", {}))
    stops = {}
    docs, errors = [], []
    budget = min(16, max(2, int(source.get("max_requests", 14))))
    checked = 0
    for index, year in enumerate(years):
        if year < seed_year:
            continue
        key = str(year)
        start = seed_number if year == seed_year else 1
        number = max(start, int(cursors.get(key, start)))
        # Reserve half the request budget for the previous year in January.
        limit = (budget // 2 if len(years) > 1 and index == 0 else budget - checked)
        used = 0
        if number > start:
            try:
                checked += 1
                used += 1
                raw = fetch(year, number-1)
                if raw is None:
                    raise ValueError("Previously verified anchor missing")
                anchor = parse_document(raw, year, number-1, topics, classify)
                anchors[key] = anchor["document_sha256"]
                # Refresh metadata if the source itself was corrected.
                if anchor["categories"]:
                    docs.append(anchor)
            except (OSError, ValueError, UnicodeError) as exc:
                errors.append(f"{year}/{number-1}: {exc}")
                stops[key] = "anchor_error"
                continue
        while used < limit and checked < budget:
            checked += 1
            used += 1
            try:
                raw = fetch(year, number)
                if raw is None:
                    stops[key] = "missing_or_not_yet_published"
                    break
                doc = parse_document(raw, year, number, topics, classify)
                if doc["publication_date"] > day.isoformat():
                    raise ValueError("Publication date is after check date")
                if doc["categories"]:
                    docs.append(doc)
                anchors[key] = doc["document_sha256"]
                number += 1
                cursors[key] = number
            except (OSError, ValueError, UnicodeError) as exc:
                errors.append(f"{number}/{year}: {exc}")
                stops[key] = "document_error"
                break
        else:
            stops[key] = "request_limit"
        cursors.setdefault(key, number)
    if not anchors:
        errors.append("No verified static-document anchor; coverage unknown")
    state = dict(next_by_year=cursors, anchor_hashes=anchors, stop_by_year=stops, requests=checked)
    fingerprint = hashlib.sha256(json.dumps([cursors, anchors], sort_keys=True).encode()).hexdigest()
    return fingerprint, docs, state, "; ".join(errors)[:300] if errors else None

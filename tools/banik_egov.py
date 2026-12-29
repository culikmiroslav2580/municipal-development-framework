"""Private, read-only eGov analytics. No raw records or arbitrary SQL output."""
import json
import re
import sqlite3
import time
import unicodedata
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

SOURCE = "https://zmluvy.egov.sk/Egov/contracts/place:337"
TYPES = {"invoice", "order", "contract", "amendment", "termination"}
METRICS = {"summary", "monthly", "latest", "supplier_count"}
TOPICS = {
    "nova_lehota": (r"\bnov(?:a|ej|u|ou)\s+lehot(?:a|e|y|u|ou)\b",),
    "morovno": (r"\bmorovn(?:o|a|e|u|om)\b",),
    "fara": (r"\bfar(?:a|y|e|u|ou)\b",),
    "brigady_fara": (r"\bbrigad\w*", r"\bfar(?:a|y|e|u|ou)\b"),
    "roads": (r"\b(?:cest(?:a|y|e|u|ou|am|ach|ami)|ciest|chodnik\w*)\b|\bmiestn\w*\s+komunikaci\w*",),
    "mhd": (r"\bmhd\b|\bmestsk\w*\s+(?:hromadn\w*\s+)?doprav\w*",),
}
MAX_DAYS = 3660
MAX_DB_BYTES = 500_000_000


def normalize(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value or "").casefold())
                   if not unicodedata.combining(c))


def topic_matches(topic, value):
    if topic == "all":
        return 1
    text = normalize(value)
    return int(all(re.search(pattern, text) for pattern in TOPICS[topic]))


def legal_name(value):
    # Heuristic only: excludes personal names/sole traders without corporate suffix.
    name = str(value or "").strip()
    return int(len(name) <= 180 and bool(re.search(
        r"(?:^|[\s,])(?:s\.?\s*r\.?\s*o\.?|a\.?\s*s\.?|spol\.?\s*s\s*r\.?\s*o\.?|"
        r"k\.?\s*s\.?|v\.?\s*o\.?\s*s\.?)$", normalize(name))))


def valid_ico(value):
    return int(bool(re.fullmatch(r"[0-9]{8}", str(value or "").strip())))


def detail_url(source_id):
    if not re.fullmatch(r"[0-9]{1,20}", str(source_id)):
        raise ValueError("Invalid source identifier")
    return "https://zmluvy.egov.sk/Egov/detail/id:" + str(source_id)


def validate_request(kind, metric, start, end, topic):
    if kind not in TYPES or metric not in METRICS or topic not in {"all", *TOPICS}:
        raise ValueError("Unsupported analytics filter")
    if (type(start) is not date or type(end) is not date
            or not date(1900, 1, 1) <= start <= end <= date(2100, 12, 31)
            or (end-start).days > MAX_DAYS):
        raise ValueError("Invalid publication date range")


def metadata(conn):
    row = conn.execute("SELECT value FROM metadata WHERE key=?", ("report",)).fetchone()
    if row is None:
        raise ValueError("Missing import metadata")
    report = json.loads(row[0])
    if not isinstance(report, dict) or report.get("coverage") not in {"count_matched", "partial_or_unverified"}:
        raise ValueError("Invalid coverage")
    if (report.get("contract_version") != "1.0.0" or report.get("source_url") != SOURCE
            or report.get("distribution") != "private_snapshot_only"
            or report.get("financial_interpretation") != "not_validated_as_expenditure"
            or not re.fullmatch(r"[0-9a-f]{64}", report.get("source_archive_sha256", ""))):
        raise ValueError("Unexpected snapshot metadata")
    first = date.fromisoformat(report["first_publication_date"])
    last = date.fromisoformat(report["last_publication_date"])
    exported = date.fromisoformat(report["export_date"])
    if not first <= last <= exported:
        raise ValueError("Invalid snapshot dates")
    for table in ("documents", "metadata"):
        if conn.execute("SELECT type FROM sqlite_master WHERE name=?", (table,)).fetchone() != ("table",):
            raise ValueError("Invalid snapshot table")
    counts = dict(conn.execute("SELECT document_type, COUNT(*) FROM documents GROUP BY document_type"))
    if (not set(counts) <= TYPES or counts != report["counts_by_type"]
            or sum(counts.values()) != report["documents"]
            or report["documents"] != report["unique_source_ids"]):
        raise ValueError("Snapshot counts do not match")
    first_actual, last_actual = conn.execute("SELECT min(substr(published_at,1,10)), max(substr(published_at,1,10)) FROM documents").fetchone()
    if (first_actual, last_actual) != (first.isoformat(), last.isoformat()):
        raise ValueError("Snapshot date bounds changed")
    if conn.execute("SELECT 1 FROM documents WHERE currency != 'EUR' OR currency IS NULL "
                    "OR typeof(amount_cents) NOT IN ('integer','null') LIMIT 1").fetchone():
        raise ValueError("Snapshot currency or amount changed")
    return report


# Fixed SQL fragments only; no caller-provided SQL, field names, patterns or ORDER BY.
FILTER = """ FROM documents WHERE document_type = ?
AND published_at >= ? AND published_at < ?
AND (? = 'all' OR topic_match(?, json_extract(raw_json, '$.predmet'))) """
VAT_FIELD = """CASE json_extract(raw_json, '$."informácia o DPH"')
WHEN 's DPH' THEN 'with_vat' WHEN 'bez DPH' THEN 'without_vat'
WHEN 'DPH sa neuplatňuje' THEN 'vat_not_applicable' ELSE 'unknown' END"""
AGG = """COUNT(*), COUNT(amount_cents), SUM(amount_cents),
SUM(CASE WHEN amount_cents < 0 THEN 1 ELSE 0 END),
SUM(CASE WHEN amount_cents = 0 THEN 1 ELSE 0 END)"""


def values(row):
    count, known, cents, negative, zero = row
    return {"documents": count, "amount_known": known, "amount_missing": count-known,
            "reported_amount_cents": cents, "negative_documents": negative or 0,
            "zero_documents": zero or 0}


def query_snapshot(path, *, kind, metric, start, end, topic="all"):
    """path is trusted backend configuration, never a public request parameter."""
    validate_request(kind, metric, start, end, topic)
    path = Path(path).resolve(strict=True)
    if not path.is_file() or path.stat().st_size > MAX_DB_BYTES:
        raise ValueError("Invalid snapshot file")
    # Inclusive calendar dates, exclusive next-day SQL upper bound.
    params = (kind, start.isoformat(), (end + timedelta(days=1)).isoformat(), topic, topic)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)) as conn:
        try:
            conn.execute("PRAGMA query_only=ON")
            conn.execute("PRAGMA trusted_schema=OFF")
            conn.create_function("topic_match", 2, topic_matches, deterministic=True)
            conn.create_function("legal_name", 1, legal_name, deterministic=True)
            conn.create_function("valid_ico", 1, valid_ico, deterministic=True)
            deadline = time.monotonic() + 10
            conn.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
            report = metadata(conn)
            result = {
                "scope": "private_snapshot_only", "source_url": SOURCE,
                "export_date": report["export_date"], "coverage": report["coverage"],
                "portal_minus_export": report.get("portal_minus_export"),
                "first_publication_date": report["first_publication_date"],
                "last_publication_date": report["last_publication_date"],
                "period_fully_within_snapshot_dates": (
                    start.isoformat() >= report["first_publication_date"]
                    and end.isoformat() <= report["last_publication_date"]),
                "period_start": start.isoformat(), "period_end": end.isoformat(),
                "date_basis": "publication_date", "document_type": kind, "metric": metric,
                "topic": topic, "topic_basis": "subject_keyword_match" if topic != "all" else None,
                "currency": "EUR", "financial_interpretation": "not_validated_as_expenditure",
                "live_data_verified": False, "public_release_approved": False,
            }
            result["summary"] = values(conn.execute("SELECT " + AGG + FILTER, params).fetchone())
            result["vat_breakdown"] = [
                {"vat": row[0], **values(row[1:])} for row in conn.execute(
                    "SELECT " + VAT_FIELD + ", " + AGG + FILTER + " GROUP BY 1 ORDER BY 1", params)
            ]
            # No combined nominal total across distinct VAT regimes.
            buckets = result["vat_breakdown"]
            if len(buckets) > 1 or any(b["vat"] == "unknown" for b in buckets):
                result["summary"]["reported_amount_cents"] = None
                result["summary"]["amount_aggregation"] = "separate_vat_buckets_only"
            else:
                result["summary"]["amount_aggregation"] = "single_vat_bucket_or_no_documents"
            # Source links only; not raw subject, partner, addresses, IDs of people or notes.
            result["evidence_sample"] = [
                {"url": detail_url(row[0]), "publication_date": row[1][:10]}
                for row in conn.execute("SELECT source_id,published_at" + FILTER
                    + " ORDER BY published_at DESC, source_id DESC LIMIT 5", params)
            ]
            if metric == "monthly":
                result["monthly"] = [
                    {"month": row[0], "vat": row[1], **values(row[2:])}
                    for row in conn.execute(
                       "SELECT substr(published_at,1,7), " + VAT_FIELD + ", " + AGG
                       + FILTER + " GROUP BY 1,2 ORDER BY 1,2", params)
                ]
            elif metric == "latest":
                result["latest"] = [
                    {"url": detail_url(row[0]), "publication_date": row[1][:10]}
                    for row in conn.execute("SELECT source_id,published_at" + FILTER
                        + " ORDER BY published_at DESC, source_id DESC LIMIT 10", params)
                ]
            elif metric == "supplier_count":
                # Named corporate-form candidates only, grouped by eight-digit IČO.
                # Not a legal entity registry check, public procurement awards or a public release.
                ico = """trim(json_extract(raw_json, '$."partner IČO"'))"""
                name = """trim(json_extract(raw_json, '$."partner názov"'))"""
                rows = conn.execute(
                    "SELECT min(" + name + "), COUNT(*)" + FILTER
                    + " AND valid_ico(" + ico + ") AND legal_name(" + name + ")"
                    + " GROUP BY " + ico + " HAVING COUNT(*) >= 3"
                    + " ORDER BY COUNT(*) DESC, min(" + name + ") ASC LIMIT 10", params)
                result["supplier_candidates"] = [
                    {"name": label, "documents": count} for label, count in rows
                ]
                result["supplier_method"] = "corporate_suffix_and_8_digit_ico_heuristic_min_3_documents"
                result["supplier_ranking_scope"] = "private_unverified_legal_form_candidates_by_document_count"
            return result
        finally:
            conn.set_progress_handler(None, 0)


def infer(query):
    """Only unambiguous single year and type; never infer actual expenditure."""
    text = normalize(query)
    type_terms = {"invoice": r"\bfaktur", "order": r"\bobjednavk", "contract": r"\bzmluv",
                  "amendment": r"\bdodatk", "termination": r"\bvypoved"}
    types = [kind for kind, pattern in type_terms.items() if re.search(pattern, text)]
    years = set(re.findall(r"(?<!\d)20\d{2}(?!\d)", text))
    # A full ISO date/month/range is not a request for the entire year.
    year = (int(next(iter(years))) if len(years) == 1
            and re.search(r"\b(?:rok|roku|roka|za)\s+20\d{2}\b", text)
            and not re.search(r"\b(?:januar|februar|marec|marca|april|maj|jun|jul|august|september|septembr|oktobr|novembr|decembr|mesiac)\w*\b|\b(?:od|do)\s+20\d{2}\b|20\d{2}-\d", text)
            else None)
    matched_topics = [key for key in TOPICS if topic_matches(key, text)]
    if "brigady_fara" in matched_topics and "fara" in matched_topics:
        matched_topics.remove("fara")
    return {"kind": types[0] if len(types) == 1 else None,
            "start": date(year, 1, 1) if year else None,
            "end": date(year, 12, 31) if year else None,
            "topic": matched_topics[0] if len(matched_topics) == 1 else None,
            "ambiguous_topic": len(matched_topics) > 1}

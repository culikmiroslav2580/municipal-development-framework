"""Offline import of an official eGov ZIP export into a private SQLite snapshot."""
import argparse
import csv
import hashlib
import io
import json
import re
import sqlite3
import tempfile
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path

FAMILIES = {
    "zmluvy": ("contract", "číslo zmluvy"),
    "objednavky": ("order", "číslo objednávky"),
    "faktury": ("invoice", "číslo faktúry"),
    "dodatky_vypovede": ("amendment", "číslo zmluvy"),
}
SOURCE = "https://zmluvy.egov.sk/Egov/contracts/place:337"
LINK = re.compile(r"https?://zmluvy\.egov\.sk/Egov/detail/id:(\d+)")
PRICE = re.compile(r"(-?)(\d+),(\d{2})")
MAX_UNCOMPRESSED = 200_000_000


def digest(data):
    return hashlib.sha256(data).hexdigest()


def cents(value):
    value = value.strip()
    if not value:
        return None
    match = PRICE.fullmatch(value)
    if not match:
        raise ValueError("Invalid price format")
    sign, whole, fraction = match.groups()
    return (-1 if sign else 1) * (int(whole) * 100 + int(fraction))


def import_export(archive, output, expected_count=None):
    """Import one complete export, refusing duplicate IDs or malformed records."""
    archive, output = Path(archive), Path(output)
    if output.exists():
        raise FileExistsError(output)
    if expected_count is not None and expected_count < 1:
        raise ValueError("Expected count must be positive")
    counts, years, missing, zero, negative = (
        Counter(), Counter(), Counter(), Counter(), Counter()
    )
    members, dates = {}, []
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        db = Path(temp) / "snapshot.sqlite"
        with sqlite3.connect(db) as conn, zipfile.ZipFile(archive) as source:
            entries = source.infolist()
            if len(entries) != 4 or sum(e.file_size for e in entries) > MAX_UNCOMPRESSED:
                raise ValueError("Unexpected ZIP inventory or size")
            conn.executescript("""
                CREATE TABLE documents (
                    source_id TEXT PRIMARY KEY, document_type TEXT NOT NULL,
                    document_number TEXT NOT NULL, published_at TEXT NOT NULL,
                    amount_cents INTEGER, currency TEXT NOT NULL,
                    source_url TEXT NOT NULL, source_member TEXT NOT NULL,
                    source_row INTEGER NOT NULL, raw_json TEXT NOT NULL
                );
                CREATE INDEX documents_type_date
                    ON documents(document_type, published_at);
                CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            """)
            export_dates = set()
            for entry in entries:
                name = entry.filename
                match = re.fullmatch(
                    r"Handlova_(zmluvy|objednavky|faktury|dodatky_vypovede)_(\d{8})\.csv",
                    name,
                )
                if not match:
                    raise ValueError("Unexpected export member name")
                family, export_date = match.groups()
                datetime.strptime(export_date, "%Y%m%d")
                export_dates.add(export_date)
                if family in members:
                    raise ValueError("Duplicate document family")
                kind, number_key = FAMILIES[family]
                data = source.read(entry)
                reader = csv.DictReader(
                    io.StringIO(data.decode("cp1250"), newline=""), delimiter=";", strict=True
                )
                required = {number_key, "cena", "mena", "dátum zverejnenia", "odkaz na detail"}
                if kind == "amendment":
                    required.add("dodatok/výpoveď")
                headers = reader.fieldnames or []
                if not required.issubset(headers) or len(headers) != len(set(headers)):
                    raise ValueError("Invalid or changed CSV headers")
                rows = 0
                for index, row in enumerate(reader, 2):
                    if None in row or any(v is None for v in row.values()):
                        raise ValueError(f"Malformed CSV row {index} in {name}")
                    doc_type = kind
                    if kind == "amendment":
                        doc_type = {"dodatok": "amendment", "výpoveď": "termination"}[
                            row["dodatok/výpoveď"]
                        ]
                    link = LINK.fullmatch(row["odkaz na detail"])
                    if not link:
                        raise ValueError(f"Invalid document ID at row {index} in {name}")
                    published = datetime.fromisoformat(row["dátum zverejnenia"])
                    if published.date() > datetime.strptime(export_date, "%Y%m%d").date():
                        raise ValueError("Publication after export date")
                    amount = cents(row["cena"])
                    if row["mena"] != "EUR":
                        raise ValueError("Unexpected currency; requires explicit review")
                    conn.execute(
                        "INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (link[1], doc_type, row[number_key], published.isoformat(), amount,
                         row["mena"], row["odkaz na detail"], name, index,
                         json.dumps(row, ensure_ascii=False, sort_keys=True)),
                    )
                    counts[doc_type] += 1
                    years[str(published.year)] += 1
                    dates.append(published.date().isoformat())
                    missing[doc_type] += int(amount is None)
                    zero[doc_type] += int(amount == 0)
                    negative[doc_type] += int(amount is not None and amount < 0)
                    rows += 1
                members[family] = {"name": name, "sha256": digest(data), "rows": rows}
            if set(members) != set(FAMILIES) or len(export_dates) != 1 or not dates:
                raise ValueError("Missing or inconsistent export inventory")
            total = sum(counts.values())
            report = {
                "contract_version": "1.0.0",
                "source_url": SOURCE,
                "source_archive_sha256": digest(archive.read_bytes()),
                "export_date": datetime.strptime(export_dates.pop(), "%Y%m%d").date().isoformat(),
                "encoding": "cp1250",
                "members": members,
                "documents": total,
                "unique_source_ids": total,
                "counts_by_type": dict(counts),
                "counts_by_publication_year": dict(years),
                "first_publication_date": min(dates),
                "last_publication_date": max(dates),
                "missing_amounts": dict(missing),
                "zero_amounts": dict(zero),
                "negative_amounts": dict(negative),
                "portal_count_observed": expected_count,
                "portal_minus_export": (
                    None if expected_count is None else expected_count - total
                ),
                "coverage": (
                    "count_matched" if expected_count == total else "partial_or_unverified"
                ),
                "distribution": "private_snapshot_only",
                "financial_interpretation": "not_validated_as_expenditure",
            }
            conn.execute("INSERT INTO metadata VALUES (?, ?)", ("report", json.dumps(report)))
            if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("SQLite integrity check failed")
        # Hard link is atomic and refuses to replace an existing snapshot.
        output.hardlink_to(db)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--expected-count", type=int)
    args = parser.parse_args()
    report = import_export(args.archive, args.output, args.expected_count)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

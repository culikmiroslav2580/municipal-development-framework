"""Read the pinned MONITOR distributions without changing the source bytes."""

import csv
import re
import shutil
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

AMOUNTS = ("approved", "amended", "actual")
XML_FIELDS = ("druhuj_id", "zuj_id", "ico", "csuis_ucjed_id", "start_date", "end_date")
FIN_COLUMNS = {
    "FINM201": ("0CI_TYPE", "0FUNC_AREA", "ZCMMT_ITM"),
    "FINM202": ("ZC_POLVYK",),
    "FINM203": ("ZC_POLVYK",),
    "FINM204": ("ZC_BUCE", "ZU_AKTZ"),
    "FINM210": ("ZC_MIMUD", "0FUNC_AREA", "ZCMMT_ITM", "ZC_NASTRJ", "ZC_ZDROJ", "ZU_ROZKZM"),
    "FINM211": ("ZC_MIMUD", "0FUNC_AREA", "ZCMMT_ITM", "ZC_NASTRJ", "ZC_ZDROJ", "ZU_ROZKZM"),
    "ROZV": ("ZC_POLVYK", "ZC_SYNUC", "ZU_AONET"),
}
BUDGET_COLUMNS = ("ZU_ROZSCH", "ZU_ROZPZM", "ZU_ROZKZ")


def accounting_records(path, municipality_codes, years):
    """Match the MF municipality record valid on the last day of each requested year."""
    years = sorted(set(years))
    if not years:
        raise ValueError("At least one year is required for the MONITOR registry")
    result = {}
    events = ElementTree.iterparse(path, events=("start", "end"))
    _, root = next(events)
    if not root.tag.startswith("ciselnik_UCJED_export_"):
        raise ValueError(f"Unexpected MONITOR registry schema {root.tag}")
    for event, elem in events:
        if event != "end" or elem.tag != "row":
            continue
        category, code, ico, entity, start, end = [elem.findtext(x) for x in XML_FIELDS]
        if category == "4" and code in municipality_codes:
            if not re.fullmatch(r"[0-9]{8}", ico or "") or not re.fullmatch(
                r"[0-9]{10}", entity or ""
            ):
                raise ValueError(f"Invalid municipality identifiers in UCJED for {code}")
            first, last = date.fromisoformat(start), date.fromisoformat(end)
            if last < first:
                raise ValueError(f"Invalid UCJED validity interval for {code}")
            name = (elem.findtext("nazev") or "").strip() or None
            for year in years:
                if not first <= date(year, 12, 31) <= last:
                    continue
                key = year, code
                record = {
                    "entity": entity,
                    "ico": ico,
                    "name": name,
                }
                if key in result:
                    previous = result[key]
                    if any(previous[field] != record[field] for field in ("entity", "ico")):
                        raise ValueError(f"Ambiguous MONITOR municipality match for {key}")
                    if previous["name"] is None and record["name"] is not None:
                        previous["name"] = record["name"]
                else:
                    result[key] = record
        root.clear()
    return result, root.tag


def accounting_map(path, municipality_codes, years):
    """Return the (entity id, IČO) pair for each municipality year."""
    records, schema = accounting_records(path, municipality_codes, years)
    return {
        key: (record["entity"], record["ico"]) for key, record in records.items()
    }, schema


def functional_mapping(path, configuration, years):
    years = sorted(set(years))
    if not years:
        raise ValueError("At least one year is required for the paragraph codebook")
    catalog = defaultdict(dict)
    for row in ElementTree.parse(path).getroot().findall("row"):
        paragraph = row.findtext("paragraf")
        start = date.fromisoformat(row.findtext("start_date"))
        end = date.fromisoformat(row.findtext("end_date"))
        label = row.findtext("nazev") or ""
        if not paragraph or not re.fullmatch(r"[0-9]{4}", paragraph):
            raise ValueError(f"Invalid paragraph code in MONITOR codelist: {paragraph!r}")
        for year in years:
            if not start <= date(year, 12, 31) <= end:
                continue
            if paragraph in catalog[year] and catalog[year][paragraph] != label:
                raise ValueError(f"Conflicting paragraph catalog: {year}, {paragraph}")
            catalog[year][paragraph] = label
    mapped, labels = {}, []
    excluded = set(configuration.get("excluded_paragraphs", []))
    for year, codes in catalog.items():
        mapped[year] = {}
        for paragraph, label in codes.items():
            if paragraph in excluded:
                continue
            for function, rule in configuration["functions"].items():
                if paragraph in rule.get("exclude", []):
                    continue
                if paragraph in rule.get("codes", []) or paragraph.startswith(
                    tuple(rule.get("prefixes", []))
                ):
                    if paragraph in mapped[year]:
                        raise ValueError(f"Overlapping functional groups for {paragraph}, {year}")
                    mapped[year][paragraph] = function
                    labels.append((year, paragraph, function, label))
    if set(mapped) != set(years):
        raise ValueError("Incomplete paragraph codebook validity")
    return mapped, labels


def prepare_connection(db):
    db.execute("SET threads=4")
    db.execute("""
        CREATE MACRO czk(value) AS
        CAST(nullif(CASE WHEN ends_with(trim(value), '-') THEN
            '-' || rtrim(trim(value), '-') ELSE trim(value) END, '') AS DECIMAL(20,2))
    """)
    db.execute("CREATE TEMP TABLE entity (municipality_code VARCHAR, id VARCHAR, ico VARCHAR)")


def archive_members(archive, family, year):
    stem = r"FINM(?:201|202|203|204|210|211)" if family == "FINM" else r"ROZV[12]?"
    pattern = re.compile(rf"({stem})(?:_{year}012)?\.csv$", re.IGNORECASE)
    result = {}
    for member in archive.namelist():
        if match := pattern.fullmatch(member):
            kind = match[1].upper()
            if kind in result:
                raise ValueError(f"Duplicate MONITOR file variant for {kind}, {year}")
            result[kind] = member
    required = {"FINM201", "FINM202", "FINM203", "FINM204"}
    if family == "FINM" and (
        not required <= result.keys() or ("FINM210" in result) != ("FINM211" in result)
    ):
        raise ValueError(f"Incomplete FINM archive, {year}")
    if family == "ROZV" and set(result) not in ({"ROZV"}, {"ROZV1", "ROZV2"}):
        raise ValueError(f"Incomplete or ambiguous balance sheet archive, {year}")
    return result


def normalized_header(data):
    header = next(csv.reader([data.decode("utf-8-sig").strip()], delimiter=";"))
    columns = [column.rsplit(":", 1)[-1] for column in header]
    if len(set(columns)) != len(columns):
        raise ValueError(f"Conflicting MONITOR headers {columns}")
    return columns


def selection_query(table):
    if table == "FINM201":
        extra = [
            '"ZC_VTAB" AS part',
            '"0CI_TYPE" AS item_type',
            '"0FUNC_AREA" AS paragraph',
            '"ZCMMT_ITM" AS item',
        ]
    elif table in ("FINM202", "FINM203"):
        extra = ['"ZC_POLVYK" AS item']
    elif table == "FINM204":
        return '"ZC_BUCE" AS item, czk("ZU_AKTZ") AS closing'
    elif table in ("FINM210", "FINM211"):
        return (
            '"ZC_MIMUD" AS event, "0FUNC_AREA" AS paragraph, "ZCMMT_ITM" AS item, '
            '"ZC_NASTRJ" AS instrument, "ZC_ZDROJ" AS funding_source, '
            'czk("ZU_ROZKZM") AS actual'
        )
    else:
        return '"ZC_POLVYK" AS item, "ZC_SYNUC" AS account, czk("ZU_AONET") AS closing'
    return ", ".join(
        extra
        + [f'czk("{col}") AS {stage}' for col, stage in zip(BUDGET_COLUMNS, AMOUNTS, strict=True)]
    )


def load_archive(db, path, family, year):
    counts, loaded = {}, []
    with zipfile.ZipFile(path) as archive, TemporaryDirectory(prefix="municipal-finance-") as tmp:
        for kind, member in sorted(archive_members(archive, family, year).items()):
            base = family if family == "ROZV" else kind
            required = {"ZC_VYKAZ", "ZC_VTAB", "0FISCPER", "ZC_UCJED", "ZC_ICO", *FIN_COLUMNS[base]}
            if base in {"FINM201", "FINM202", "FINM203"}:
                required.update(BUDGET_COLUMNS)
            destination = Path(tmp) / member
            with archive.open(member) as source, destination.open("w+b") as target:
                first = source.readline()
                columns = normalized_header(first)
                if not required <= set(columns):
                    raise ValueError(f"Changed schema for {year} {kind}: {columns}")
                shutil.copyfileobj(source, target)
                end = target.tell()
                target.seek(max(0, end - 4))
                tail = target.read()
                if marker := re.search(rb"\n\x1a[\r\n]*\Z", tail):
                    target.truncate(end - len(tail) + marker.start() + 1)

            copied = '"ZC_FCOPY"' if "ZC_FCOPY" in columns else "NULL::VARCHAR"
            db.execute(
                f"""
                CREATE OR REPLACE TEMP TABLE {kind} AS
                SELECT e.municipality_code, e.ico, e.id, s."0FISCPER" AS fiscal_period,
                       s."ZC_VYKAZ" AS report, {copied} AS copied, {selection_query(base)}
                FROM read_csv(?, delim=';', header=false, auto_detect=false, columns=?,
                              quote='"', parallel=true) AS s
                JOIN entity e ON s.ZC_UCJED=e.id AND right(s.ZC_ICO, 8)=e.ico
                   AND length(s.ZC_ICO) IN (8, 10)
            """,
                [str(destination), dict.fromkeys(columns, "VARCHAR")],
            )
            code = "001" if family == "ROZV" else "051"
            if db.execute(
                f"""
                SELECT count(*) FROM {kind}
                WHERE fiscal_period IS DISTINCT FROM ? OR report IS DISTINCT FROM ?
                """,
                [f"{year}012", code],
            ).fetchone()[0]:
                raise ValueError(f"Unexpected reporting period/type in {year} {kind}")
            counts[member] = db.execute(f"SELECT count(*) FROM {kind}").fetchone()[0]
            loaded.append(kind)
    if family == "ROZV" and loaded != ["ROZV"]:
        db.execute(
            "CREATE OR REPLACE TEMP TABLE ROZV AS SELECT * FROM ROZV1 UNION ALL SELECT * FROM ROZV2"
        )
    return counts, set(loaded)

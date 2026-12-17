"""Bounded acquisition and pinned replay for official Slovak territory sources."""

import csv
import hashlib
import io
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from municipal_framework.sk.territory import CONTRACT, evidence, identity, validate

REGPJ = (
    "https://slovak.statistics.sk/wps/wcm/connect/2fd6b6d9-9be8-4af4-b0e5-bb68357074e1/"
    "REGPJ2020.zip?MOD=AJPERES&CVID=oYTDUNS&CVID=oYTDUNS&CVID=oYTDUNS&CVID=n2ARbRp"
)
SODB = "https://www.scitanie.sk/storage/app/media/dokumenty/SLO2021IV.csv"
ZBGIS = "https://zbgisws.skgeodesy.sk/zbgis_administrativne_hranice_wfs/service.svc/get"
MAX_BYTES = 2_000_000
RANGE_END = 900000
PAGE_SIZE = 25
MAX_PAGES = 20
ODS = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
WFS = "{http://www.opengis.net/wfs/2.0}"
FEATURE_NS = "{https://zbgisws.skgeodesy.sk/zbgis_administrativne_hranice_wfs/service.svc/get}"
GML_ID = "{http://www.opengis.net/gml/3.2}id"
FIELDS = (
    ("region", "Číslo_kraja", "Názov_kraja"),
    ("district", "Číslo_okresu", "Názov_okresu"),
    ("municipality", "Číslo_obce", "Názov_obce"),
)
REGPJ_HEADER = (
    "RSUJ2",
    "NAZRSUJ2",
    "RSUJ3",
    "KRJ",
    "NAZKRJ = NAZRSUJ3",
    "OKS",
    "LSUJ1",
    "NAZOKS = NAZLSUJ1",
    "LSUJ2",
    "ICZUJ",
    "NAZZUJ = NAZLSUJ2",
    "ICUTJ",
    "NAZUTJ",
    "ICZSJ",
    "NAZZSJ",
)


class Unavailable(Exception):
    """The source or pinned local input could not be obtained."""


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class SameHostRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urlsplit(req.full_url), urlsplit(newurl)
        if new.scheme != "https" or new.netloc != old.netloc:
            raise Unavailable("Source redirected outside the allowed HTTPS host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, parameters, headers):
    allowed = {urlsplit(value).netloc for value in (REGPJ, SODB, ZBGIS)}
    target = urlsplit(url)
    if target.scheme != "https" or target.netloc not in allowed:
        raise ValueError("Source URL is not allowed")
    request = Request(url + ("?" + urlencode(parameters) if parameters else ""), headers=headers)
    opener = build_opener(SameHostRedirect())
    for attempt in range(2):
        try:
            with opener.open(request, timeout=16) as response:
                raw = response.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES:
                    raise ValueError("Source response exceeds byte limit")
                return raw, dict(response.headers.items()), response.status
        except HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == 1:
                raise Unavailable(f"Source HTTP {error.code}: {target.hostname}") from error
        except (URLError, OSError) as error:
            if attempt == 1:
                raise Unavailable(f"Source connection failed: {error}") from error
    raise AssertionError("Unreachable retry state")


def parse_xml(raw):
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise ValueError("XML declarations for entities or DTDs are unsupported")
    return ET.fromstring(raw)


def atomic_write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(raw)
            handle.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def xml_zip_member(raw, name, limit):
    with ZipFile(io.BytesIO(raw)) as archive:
        info = archive.getinfo(name)
        if info.file_size > limit or archive.namelist().count(name) != 1:
            raise ValueError(f"Unexpected ZIP member size or repetition: {name}")
        return archive.read(info)


def regpj_rows(raw):
    ods = xml_zip_member(raw, "REGPJ2020.ods", 2_000_000)
    root = parse_xml(xml_zip_member(ods, "content.xml", 25_000_000))
    table = root.find(f".//{ODS}table[@{ODS}name='REGPJ']")
    if table is None:
        raise ValueError("Missing REGPJ sheet")
    for number, row in enumerate(table.findall(f"{ODS}table-row"), start=1):
        values = []
        for cell in row:
            if cell.tag != ODS + "table-cell" or len(values) >= len(REGPJ_HEADER):
                break
            repeat = int(cell.get(ODS + "number-columns-repeated", "1"))
            values.extend(["".join(cell.itertext()).strip()] * min(repeat, len(REGPJ_HEADER)))
        if number == 1:
            if tuple(values[:15]) != REGPJ_HEADER:
                raise ValueError("Unexpected REGPJ column schema")
        elif any(values):
            if len(values) != 15 or not all(values[i] for i in (3, 4, 5, 7, 9, 10, 11, 12, 13, 14)):
                raise ValueError(f"Incomplete REGPJ sheet row {number}")
            yield number, values


def lexicon_rows(raw):
    # The bounded HTTP range may end inside the next record.
    lines = raw.decode("cp1250").rsplit("\n", 1)[0].splitlines()
    rows = csv.reader(lines, delimiter=";")
    header = next(rows, [])
    expected = [
        "PČ",
        "Názov kraja",
        "Názov okresu",
        "Názov ZÚJ (obec/mestská časť/vojenský obvod)",
        "Názov časti obce",
        "Názov ZSJ",
    ]
    if header[:6] != expected:
        raise ValueError("Unexpected SODB lexicon columns")
    next(rows, None)
    for row in rows:
        if len(row) != len(header):
            raise ValueError("Incomplete SODB lexicon row")
        ordinal, region, district, zuj, part, settlement = (value.strip() for value in row[:6])
        if part and not settlement:
            yield ordinal, part, [region, district, zuj]


def parse_page(raw):
    root = parse_xml(raw)
    if root.tag != WFS + "FeatureCollection":
        raise ValueError("Expected a ZBGIS WFS FeatureCollection")
    rows = []
    for member in root.findall(WFS + "member"):
        if len(member) != 1 or member[0].tag != FEATURE_NS + "obec":
            raise ValueError("Unexpected ZBGIS municipality feature")
        feature = member[0]
        attributes = {}
        for _, code, name in FIELDS:
            for field in (code, name):
                value = feature.findtext(FEATURE_NS + field)
                if not value or not value.strip():
                    raise ValueError(f"Missing ZBGIS field: {field}")
                attributes[field] = value.strip()
        if not feature.get(GML_ID):
            raise ValueError("Missing ZBGIS feature ID")
        updated = feature.findtext(FEATURE_NS + "Dátum_aktualizácie_objektu_")
        rows.append((feature.get(GML_ID), updated, attributes))
    if int(root.get("numberReturned", "-1")) != len(rows):
        raise ValueError("Incomplete ZBGIS page")
    matched = root.get("numberMatched", "")
    return int(matched) if matched.isdecimal() else None, rows


def pages(blobs):
    total = None
    seen = set()
    for parameters, raw in blobs:
        if parameters.get("startIndex") != len(seen):
            raise ValueError("ZBGIS page offset does not match preceding rows")
        matched, rows = parse_page(raw)
        if (
            (seen and matched != total)
            or matched is None
            or matched > PAGE_SIZE * MAX_PAGES
            or len(rows) != min(PAGE_SIZE, matched - len(seen))
        ):
            raise ValueError("ZBGIS pagination incomplete, unstable or beyond configured limit")
        total = matched
        for selector, updated, attributes in rows:
            if selector in seen:
                raise ValueError("Duplicate ZBGIS feature across pages")
            seen.add(selector)
            yield selector, updated, attributes
    if total is None or len(seen) != total:
        raise ValueError("Missing ZBGIS pages")


def wfs_parameters(code, name, offset):
    if code is None and not name:
        raise ValueError("ZBGIS refresh requires a municipality code or official name")
    filter_ns = "http://www.opengis.net/fes/2.0"
    filt = ET.Element("Filter", xmlns=filter_ns)
    equals = ET.SubElement(filt, "PropertyIsEqualTo")
    ET.SubElement(equals, "ValueReference").text = FIELDS[-1][1 if code is not None else 2]
    ET.SubElement(equals, "Literal").text = code if code is not None else name
    fields = [field for _, *pair in FIELDS for field in pair]
    return dict(
        service="WFS",
        version="2.0.0",
        request="GetFeature",
        typeNames="zbgis_administrativne_hranice_wfs:obec",
        count=PAGE_SIZE,
        startIndex=offset,
        propertyName=",".join(fields + ["Dátum_aktualizácie_objektu_"]),
        filter=ET.tostring(filt, encoding="unicode"),
    )


def acquire(cache, provider, *, code=None, name=None, include_lexicon=False, local_regpj=None):
    items = []

    def store(kind, url, params, headers, expected):
        raw, response, status = fetch(url, params, headers)
        if status != expected:
            raise ValueError(f"Unexpected {kind} status {status}")
        if kind == "sodb":
            response_range = next(
                (v for k, v in response.items() if k.lower() == "content-range"), ""
            )
            match = re.fullmatch(r"bytes 0-(\d+)/(\d+)", response_range)
            if (
                not match
                or int(match[1]) != RANGE_END
                or len(raw) != RANGE_END + 1
                or int(match[2]) <= len(raw)
            ):
                raise ValueError("Unexpected SODB Content-Range")
        pin = sha(raw)
        atomic_write(cache / "objects" / pin, raw)
        items.append(
            {
                "kind": kind,
                "parameters": params,
                "headers": headers,
                "sha256": pin,
                "retrieved_at": datetime.now(UTC).isoformat(),
            }
        )
        return raw

    if local_regpj is not None:
        raw, expected, retrieved_at = local_regpj
        pin = sha(raw)
        if pin != expected:
            raise ValueError("Imported REGPJ SHA-256 differs from requested pin")
        if retrieved_at is not None and datetime.fromisoformat(
            retrieved_at
        ).utcoffset() != UTC.utcoffset(None):
            raise ValueError("REGPJ retrieval timestamp must be UTC")
        atomic_write(cache / "objects" / pin, raw)
        items.append(
            {
                "kind": "regpj",
                "parameters": {},
                "headers": {},
                "sha256": pin,
                "retrieved_at": retrieved_at,
                "imported_at": datetime.now(UTC).isoformat(),
            }
        )
    elif provider == "regpj":
        store("regpj", REGPJ, {}, {}, 200)
    else:
        for index in range(MAX_PAGES):
            params = wfs_parameters(code, name, index * PAGE_SIZE)
            matched, rows = parse_page(store("zbgis", ZBGIS, params, {}, 200))
            if (
                matched is None
                or matched > PAGE_SIZE * MAX_PAGES
                or not rows
                or (index * PAGE_SIZE + len(rows) >= matched)
            ):
                break
    if include_lexicon:
        store("sodb", SODB, {}, {"Range": f"bytes=0-{RANGE_END}"}, 206)
    manifest = {"version": 1, "items": items}
    raw_manifest = json.dumps(manifest, ensure_ascii=False, indent=2).encode()
    snapshot = build(cache, manifest)
    atomic_write(cache / "manifest.json", raw_manifest)
    return snapshot, sha(raw_manifest)


def load(cache, expected=None):
    raw = read_local(cache / "manifest.json")
    pin = sha(raw)
    if expected is not None and expected != pin:
        raise ValueError("Snapshot manifest SHA-256 differs from requested pin")
    return build(cache, json.loads(raw)), pin


def read_local(path):
    try:
        if path.stat().st_size > MAX_BYTES:
            raise ValueError(f"Local input exceeds byte limit: {path.name}")
        return path.read_bytes()
    except OSError as error:
        raise Unavailable(f"Missing or inaccessible snapshot input: {path.name}") from error


def record_source(kind, item, release):
    settings = {
        "regpj": (
            "Štatistický úrad SR",
            "REGPJ",
            "REGPJ2020.ods",
            REGPJ,
            None,
            "application/zip",
            "reuse_terms_unverified",
        ),
        "sodb": (
            "Štatistický úrad SR",
            "SODB",
            "Lexikón IV",
            SODB,
            "2021-01-01",
            "text/csv; charset=windows-1250",
            "reuse_terms_unverified",
        ),
        "zbgis": (
            "GKÚ/ÚGKK SR",
            "ZBGIS",
            "WFS administratívne hranice: obec",
            ZBGIS,
            None,
            "application/gml+xml",
            "CC BY 4.0 (GKÚ/ÚGKK SR)",
        ),
    }
    publisher, registry, dataset, url, day, media, rights = settings[kind]
    return dict(
        publisher=publisher,
        registry=registry,
        dataset=dataset,
        url=url,
        parameters={"query": item["parameters"], "headers": item["headers"]},
        release=release,
        reference_date=day,
        media_type=media,
        rights=rights,
        sha256=item["sha256"],
        coverage="partial",
    )


def build(cache, manifest):
    if manifest["version"] != 1 or not manifest["items"]:
        raise ValueError("Unsupported or empty snapshot manifest")
    raw_items = []
    for item in manifest["items"]:
        pin = item["sha256"]
        if not isinstance(pin, str) or not re.fullmatch("[0-9a-f]{64}", pin):
            raise ValueError("Invalid source SHA-256")
        raw = read_local(cache / "objects" / pin)
        if sha(raw) != pin:
            raise ValueError(f"Source SHA-256 mismatch: {pin}")
        raw_items.append((item, raw))
    kinds = [item["kind"] for item, _ in raw_items]
    if (
        set(kinds) - {"regpj", "zbgis", "sodb"}
        or kinds.count("regpj") > 1
        or kinds.count("sodb") > 1
        or ("regpj" in kinds) == ("zbgis" in kinds)
    ):
        raise ValueError("Snapshot requires exactly one registry and optional lexicon")
    wfspins = [item["sha256"] for item, _ in raw_items if item["kind"] == "zbgis"]
    wfs_release = "WFS-2.0.0:" + sha("".join(wfspins).encode())
    sources, selections, unresolved = {}, {}, []
    zbgis_proofs = {}
    seen_rows = set()
    identical_rows = 0

    def add(source, selector, kind, code, name, parent):
        metadata = sources[source]
        candidate = dict(
            country="SK",
            registry=metadata["registry"],
            type=kind,
            code=code,
            name=name,
            release=metadata["release"],
            valid_from=None,
            valid_to=None,
            parent=parent,
            evidence=evidence(source, selector),
        )
        values = selections.setdefault((kind, code), {})
        signature = (name, parent["code"] if parent else None)
        values.setdefault(signature, candidate)
        return identity(candidate)

    for item, raw in raw_items:
        kind, pin = item["kind"], item["sha256"]
        release = {"regpj": "REGPJ2020:" + pin, "sodb": "SODB2021-IV", "zbgis": wfs_release}[kind]
        if pin in sources:
            raise ValueError("Duplicate source objects")
        sources[pin] = record_source(kind, item, release)
        if kind == "regpj":
            for number, row in regpj_rows(raw):
                row_key = tuple(row)
                if row_key in seen_rows:
                    identical_rows += 1
                    continue
                seen_rows.add(row_key)
                region = add(pin, f"REGPJ!D{number}:E{number}", "region", *row[3:5], None)
                district = add(
                    pin, f"REGPJ!F{number}:H{number}", "district", row[5], row[7], region
                )
                municipality = add(
                    pin, f"REGPJ!J{number}:K{number}", "municipality", *row[9:11], district
                )
                add(
                    pin,
                    f"REGPJ!L{number}:M{number}",
                    "cadastral_territory",
                    *row[11:13],
                    municipality,
                )
                add(
                    pin,
                    f"REGPJ!N{number}:O{number}",
                    "basic_settlement_unit",
                    *row[13:15],
                    municipality,
                )
            if not seen_rows:
                raise ValueError("Empty REGPJ sheet")
        elif kind == "sodb":
            for ordinal, name, hierarchy in lexicon_rows(raw):
                unresolved.append(
                    dict(
                        name=name,
                        type="municipality_part",
                        hierarchy=hierarchy,
                        reason="lexicon_does_not_report_official_part_code",
                        evidence=evidence(pin, f"IV:PČ={ordinal}"),
                    )
                )
        else:
            for selector, _, _ in parse_page(raw)[1]:
                zbgis_proofs.setdefault(selector, pin)

    if wfspins:
        raw_pages = [
            (item["parameters"], raw) for item, raw in raw_items if item["kind"] == "zbgis"
        ]
        for selector, updated, fields in pages(raw_pages):
            parent = None
            for kind, code, name in FIELDS:
                parent = add(
                    zbgis_proofs[selector],
                    f"{selector}/{code},{name}; updated={updated}",
                    kind,
                    fields[code],
                    fields[name],
                    parent,
                )

    entities = []
    for (kind, code), candidates in selections.items():
        if len(candidates) == 1:
            entities.extend(candidates.values())
            continue
        if kind != "basic_settlement_unit":
            raise ValueError(f"Conflicting registry hierarchy for {kind} {code}")
        for candidate in candidates.values():
            unresolved.append(
                dict(
                    name=candidate["name"],
                    type=kind,
                    hierarchy=[candidate["parent"]["code"]],
                    reason=f"conflicting_parents_or_names_for_code:{code}",
                    evidence=candidate["evidence"],
                )
            )
    diagnostics = {
        "identical_regpj_rows_collapsed": identical_rows,
        "regpj_unique_rows": len(seen_rows),
        "quarantined_zsj_codes": sum(
            kind == "basic_settlement_unit" and len(group) > 1
            for (kind, _), group in selections.items()
        ),
    }
    snapshot = dict(
        diagnostics=diagnostics,
        contract=CONTRACT,
        coverage="partial",
        covered_types=[],
        sources=sources,
        entities=entities,
        unresolved=unresolved,
    )
    validate(snapshot)
    return snapshot

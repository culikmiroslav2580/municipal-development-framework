"""Synthetic territory fixtures. Codes and intermediate identities here are fictional."""

import copy
import io
import json
from urllib.error import URLError
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest

from municipal_framework.cli import main
from municipal_framework.sk import sources, territory

PIN = "a" * 64


def entity(kind, code, name, parent=None, *, start=None, end=None, registry="synthetic"):
    return dict(
        country="SK",
        registry=registry,
        type=kind,
        code=code,
        name=name,
        release="test",
        valid_from=start,
        valid_to=end,
        parent=parent,
        evidence=territory.evidence(PIN, f"synthetic:{kind}:{code}"),
    )


@pytest.fixture
def snapshot():
    region = entity("region", "01", "Syntetický kraj")
    district = entity("district", "001", "Prievidza", territory.identity(region))
    other = entity("district", "002", "Nové Mesto nad Váhom", territory.identity(region))
    city = entity("municipality", "00001", "Handlová", territory.identity(district))
    same = entity("municipality", "00001B", "Handlová", territory.identity(other))
    standalone = entity("municipality", "00X", "Nová Lehota", territory.identity(other))
    part = entity("municipality_part", "00X", "Nová Lehota", territory.identity(city))
    settlement = entity("basic_settlement_unit", "00X", "Nová Lehota", territory.identity(part))
    return dict(
        contract=territory.CONTRACT,
        coverage="partial",
        covered_types=[],
        sources={
            PIN: dict(
                publisher="Synthetic",
                registry="synthetic",
                dataset="test",
                url="https://example.test",
                parameters={},
                release="test",
                reference_date="2021-01-01",
                media_type="test",
                sha256=PIN,
                rights="synthetic",
                coverage="partial",
            )
        },
        entities=[region, district, other, city, same, standalone, part, settlement],
        unresolved=[],
    )


def test_homonyms_types_parent_and_codes(snapshot):
    resolve = territory.resolve
    assert resolve(snapshot, name="  NOVA\u0301    LEHOTA ")["status"] == "ambiguous"
    assert resolve(snapshot, name="Nova Lehota")["status"] == "unresolved"
    assert resolve(snapshot, code="00X")["status"] == "ambiguous"
    assert resolve(snapshot, name="Handlová", district="001")["territory"]["code"] == "00001"
    assert resolve(snapshot, name="Handlová", district="002")["territory"]["code"] == "00001B"
    assert resolve(snapshot, code="1")["status"] == "unresolved"
    part = resolve(
        snapshot, name="Nová Lehota", municipality="00001", territory_type="municipality_part"
    )
    assert part["status"] == "resolved"
    assert part["territory"]["parent"]["code"] == "00001"
    assert part["territory"]["evidence"]["id"].startswith("SK-TERR-")
    assert (
        resolve(snapshot, name="Nová Lehota", municipality="00001", territory_type="municipality")[
            "status"
        ]
        == "unresolved"
    )
    assert (
        resolve(snapshot, code="00X", territory_type="basic_settlement_unit")["territory"]["type"]
        == "basic_settlement_unit"
    )
    assert resolve(snapshot, code="00X", registry="other")["status"] == "unresolved"


def test_lexicon_without_code_stays_unresolved(snapshot):
    snapshot["entities"] = snapshot["entities"][:-2]
    snapshot["unresolved"] = [
        dict(
            name="Nová Lehota",
            type="municipality_part",
            reason="no_code",
            hierarchy=["Synthetic", "Prievidza", "Handlová"],
            evidence=territory.evidence(PIN, "synthetic lexicon:1"),
        )
    ]
    result = territory.resolve(snapshot, name="Nová Lehota")
    assert result["status"] == "unresolved"
    assert result["territory"] is None
    assert len(result["candidates"]) == 2
    scoped = territory.resolve(
        snapshot, name="Nová Lehota", municipality="00001", territory_type="municipality_part"
    )
    assert scoped["status"] == "unresolved"
    assert scoped["candidates"][0]["reason"] == "no_code"


def test_absence_coverage_and_no_date_inference(snapshot):
    resolve = territory.resolve
    assert resolve(snapshot, code="00001", as_of="2021-01-01")["status"] == "unresolved"
    for coverage in ("unknown", "partial"):
        snapshot["coverage"] = coverage
        assert resolve(snapshot, code="unknown")["status"] == "unresolved"
    snapshot.update(coverage="complete", covered_types=["municipality"])
    assert resolve(snapshot, code="unknown", territory_type="municipality")["status"] == "not_found"
    assert (
        resolve(snapshot, code="unknown", territory_type="cadastral_territory")["status"]
        == "unresolved"
    )


@pytest.mark.parametrize(
    ("problem", "message"),
    [
        ("country", "Invalid territory contract"),
        ("duplicate", "Duplicate territory identity"),
        ("parent", "Missing territory parent"),
        ("cycle", "Invalid parent type or cycle"),
        ("release", "registry or release disagrees"),
        ("registry", "crosses registry or release"),
        ("validity", "Parent validity"),
        ("overlap", "Conflicting territory versions"),
        ("evidence", "Invalid evidence ID"),
    ],
)
def test_fail_closed(snapshot, problem, message):
    region, district = snapshot["entities"][:2]
    city = snapshot["entities"][3]
    if problem == "country":
        city["country"] = "CZ"
    elif problem == "duplicate":
        snapshot["entities"].append(city.copy())
    elif problem == "parent":
        city["parent"]["code"] = "missing"
    elif problem == "cycle":
        region["parent"] = territory.identity(district)
    elif problem == "release":
        city["release"] = "wrong"
    elif problem == "registry":
        other_pin = "b" * 64
        snapshot["sources"][other_pin] = dict(snapshot["sources"][PIN], registry="new")
        city.update(registry="new", evidence=territory.evidence(other_pin, "synthetic"))
    elif problem == "validity":
        snapshot["entities"] = snapshot["entities"][:5]
        city["valid_from"] = "2021-01-01"
    elif problem == "overlap":
        snapshot["entities"].append(dict(city, valid_from="2021-01-01"))
    else:
        city["evidence"]["id"] = "fake"
    with pytest.raises(ValueError, match=message):
        territory.validate(snapshot)


def test_nonoverlapping_releases_with_explicit_date(snapshot):
    old = entity("region", "r", "Syntetický kraj", start="2000-01-01", end="2020-01-01")
    new_pin = "b" * 64
    new = dict(
        old,
        release="new",
        valid_from="2020-01-01",
        valid_to=None,
        evidence=territory.evidence(new_pin, "synthetic new"),
    )
    snapshot["entities"] = [old, new]
    snapshot["sources"][new_pin] = dict(snapshot["sources"][PIN], release="new", sha256=new_pin)
    assert (
        territory.resolve(snapshot, code="r", as_of="2019-12-31")["territory"]["release"] == "test"
    )
    assert (
        territory.resolve(snapshot, code="r", as_of="2020-01-01")["territory"]["release"] == "new"
    )


def feature_page(count, ids, *, returned=None):
    if returned is None:
        returned = len(ids)
    root = ET.Element(
        sources.WFS + "FeatureCollection", numberMatched=str(count), numberReturned=str(returned)
    )
    for feature_id in ids:
        member = ET.SubElement(root, sources.WFS + "member")
        feature = ET.SubElement(member, sources.FEATURE_NS + "obec", {sources.GML_ID: feature_id})
        for kind, code, name in sources.FIELDS:
            ET.SubElement(feature, sources.FEATURE_NS + code).text = (
                feature_id if kind == "municipality" else kind
            )
            ET.SubElement(feature, sources.FEATURE_NS + name).text = f"Synthetic {kind}"
    return ET.tostring(root, encoding="utf-8")


def test_pagination_rejects_missing_repeated_or_malformed_pages(monkeypatch):
    monkeypatch.setattr(sources, "PAGE_SIZE", 1)
    first, second = feature_page(2, ["A"]), feature_page(2, ["B"])
    assert len(list(sources.pages([({"startIndex": 0}, first), ({"startIndex": 1}, second)]))) == 2
    with pytest.raises(ValueError, match="Missing ZBGIS pages"):
        list(sources.pages([({"startIndex": 0}, first)]))
    with pytest.raises(ValueError, match="Duplicate ZBGIS feature"):
        list(sources.pages([({"startIndex": 0}, first), ({"startIndex": 1}, first)]))
    with pytest.raises(ValueError, match="incomplete"):
        list(sources.pages([({"startIndex": 0}, feature_page("unknown", []))]))
    with pytest.raises(ValueError, match="Incomplete ZBGIS page"):
        sources.parse_page(feature_page(2, ["A"], returned=2))
    with pytest.raises(ValueError, match="FeatureCollection"):
        sources.parse_page(b"<html/>")


def test_timeout_bound_and_allowed_hosts(monkeypatch):
    calls = []

    class TimeoutOpener:
        def open(self, request, timeout):
            calls.append(timeout)
            raise URLError(TimeoutError("synthetic timeout"))

    monkeypatch.setattr(sources, "build_opener", lambda *_: TimeoutOpener())
    with pytest.raises(sources.Unavailable, match="synthetic timeout"):
        sources.fetch(sources.REGPJ, {}, {})
    assert calls == [16, 16]
    with pytest.raises(ValueError, match="not allowed"):
        sources.fetch("https://example.test", {}, {})
    with pytest.raises(sources.Unavailable, match="redirected"):
        sources.SameHostRedirect().redirect_request(
            sources.Request(sources.REGPJ), None, 302, "", {}, "https://example.test"
        )


def zipped(name, raw):
    stream = io.BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr(name, raw)
    return stream.getvalue()


def regpj_archive(suffix="A"):
    root = ET.Element("spreadsheet")
    table = ET.SubElement(root, sources.ODS + "table", {sources.ODS + "name": "REGPJ"})
    fake = [
        "r",
        "Region",
        "r3",
        "01",
        "Region",
        "02",
        "lhs",
        "District",
        "municipality",
        "00001",
        f"Synthetic {suffix}",
        "00002",
        "Cadastre",
        "00003",
        "Settlement",
    ]
    for fields in (sources.REGPJ_HEADER, fake):
        row = ET.SubElement(table, sources.ODS + "table-row")
        for value in fields:
            ET.SubElement(row, sources.ODS + "table-cell").text = value
    return zipped("REGPJ2020.ods", zipped("content.xml", ET.tostring(root)))


def test_regpj_cli_offline_replay_fingerprint_and_cache_integrity(tmp_path, monkeypatch, capsys):
    def offline(*_):
        pytest.fail("Offline mode attempted a fetch")

    monkeypatch.setattr(sources, "fetch", offline)
    first_dir, replay_dir = tmp_path / "first", tmp_path / "other"
    raw = regpj_archive()
    first, pin = sources.acquire(
        first_dir, "regpj", local_regpj=(raw, sources.sha(raw), "2026-01-01T10:00:00Z")
    )
    second, replay_pin = sources.acquire(
        replay_dir, "regpj", local_regpj=(raw, sources.sha(raw), "2026-01-03T10:00:00Z")
    )
    assert pin != replay_pin
    query = dict(code="00001", territory_type="municipality")
    assert territory.resolve(first, **query) == territory.resolve(second, **query)
    changed_raw = regpj_archive("B")
    different, _ = sources.acquire(
        tmp_path / "changed", "regpj", local_regpj=(changed_raw, sources.sha(changed_raw), None)
    )
    assert (
        territory.resolve(first, **query)["fingerprint"]
        != territory.resolve(different, **query)["fingerprint"]
    )
    args = [
        "resolve-territory",
        "--country",
        "SK",
        "--code",
        "00001",
        "--type",
        "municipality",
        "--offline",
        "--snapshot",
        str(first_dir),
    ]
    assert main(args + ["--manifest-sha256", pin]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "resolved"
    assert main(args + ["--manifest-sha256", "0" * 64]) == 6
    pin_path = first_dir / "objects" / sources.sha(raw)
    pin_path.write_bytes(b"corrupt")
    assert main(args) == 6
    pin_path.unlink()
    assert main(args) == 7
    manifest_path = first_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    del manifest["items"][0]["sha256"]
    manifest_path.write_text(json.dumps(manifest))
    assert main(args) == 6


def test_fingerprint_includes_configuration(snapshot):
    other = copy.deepcopy(snapshot)
    other["sources"][PIN]["parameters"] = {"query": "different"}
    assert (
        territory.resolve(snapshot, code="00X")["fingerprint"]
        != territory.resolve(other, code="00X")["fingerprint"]
    )

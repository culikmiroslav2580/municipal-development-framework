"""Synthetic population observations and source failures. No live network."""

import copy
import csv
import json
from urllib.error import HTTPError, URLError

import pytest
from test_sk_territory import regpj_archive

from municipal_framework.cli import main
from municipal_framework.sk import population, population_input, sources, territory

PIN = "a" * 64
DATA = b"code;year;sex;reference;value;flag;revision\n00001;2025;T;E;0;;R1\n"
DOC = b"SYNTHETIC test documentation, no real observations"


@pytest.fixture
def place():
    # A fictional population fixture associated with a place code to test non-contamination.
    return dict(
        country="SK",
        registry="REGPJ",
        type="municipality",
        code="513997",
        release="synthetic",
        valid_from=None,
        valid_to=None,
        evidence=territory.evidence(PIN, "synthetic territory"),
    )


def metadata_for(place):
    evidence = dict(sha256=sources.sha(DOC), selector="SYNTHETIC", url="https://example.test/doc")
    return dict(
        version="population-input/1.0.0",
        synthetic=True,
        publisher="SYNTHETIC",
        dataset="SYNTHETIC",
        public_id=None,
        url="https://example.test/data",
        release="test-R",
        release_date="2026-01-01",
        revision="R1",
        definition="Synthetic permanent residence",
        definition_id="synthetic_definition",
        unit="person",
        rights="synthetic",
        comparable_sex_totals=True,
        data_sha256=sources.sha(DATA),
        layout=dict(
            format="csv",
            encoding="utf-8",
            delimiter=";",
            header=(DATA.decode().splitlines()[0].split(";")),
            columns={},
            constants={},
            sex={"T": "total", "M": "male", "F": "female"},
            reference={"S": "start", "E": "end"},
        ),
        legend={
            "(.)": {"status": "unavailable"},
            "(D)": {"status": "suppressed"},
            "(x)": {"status": "not_applicable"},
            "(-)": {"status": "not_applicable"},
            "(0)": {
                "status": "bounded",
                "bounds": dict(
                    lower=0,
                    upper=1,
                    lower_inclusive=False,
                    upper_inclusive=False,
                ),
            },
        },
        quality_flags={"p": ["preliminary"], "r": ["revised"], "b": ["method_break"]},
        mapping=dict(
            source_registry="explicit synthetic register",
            source_code=place["code"],
            territory=territory.identity(place),
            valid_from="2021-01-01",
            valid_to="2026-01-01",
            continuity_confirmed=True,
        ),
        evidence=dict.fromkeys(("metadata", "legend", "crosswalk"), evidence),
    )


@pytest.fixture
def meta(place):
    meta = metadata_for(place)
    meta["layout"]["columns"] = dict(zip(meta["layout"]["header"], meta["layout"]["header"]))
    return meta


def row(value, *, year=2025, sex="T", reference="E", flag="", revision="R1", code="513997"):
    return dict(
        code=code,
        year=str(year),
        sex=sex,
        reference=reference,
        value=value,
        flag=flag,
        revision=revision,
    )


def run(meta, place, *rows, first=2025, last=2025):
    iterable = [(f"fixture:{index}", record) for index, record in enumerate(rows)]
    pins = {
        "data": meta["data_sha256"],
        "metadata": territory.digest(meta),
        "documents": {name: doc["sha256"] for name, doc in meta["evidence"].items()},
    }
    return population.normalize(meta, iterable, place, first, last, pins)


@pytest.mark.parametrize(
    ("value", "status", "number"),
    [
        ("0", "observed", 0),
        ("(.)", "unavailable", None),
        ("(D)", "suppressed", None),
        ("(x)", "not_applicable", None),
        ("(-)", "not_applicable", None),
        ("(0)", "bounded", None),
        ("(?)", "rejected", None),
        ("2.5", "rejected", None),
        ("-1", "rejected", None),
    ],
)
def test_symbols_and_integral_stock(meta, place, value, status, number):
    observation = run(meta, place, row(value))["observations"][0]
    assert (observation["status"], observation["value"]) == (status, number)
    if value.startswith("("):
        assert observation["raw_symbol"] == value
    if value == "(0)":
        assert observation["bounds"]["upper_inclusive"] is False


def test_separate_reference_dates_revisions_and_flags(meta, place):
    result = run(
        meta,
        place,
        row("12", reference="S", flag="p"),
        row("13"),
        row("14", revision="R2", flag="r"),
        row("15", sex="M", flag="b"),
    )
    rows = result["observations"]
    assert {r["reference_date"] for r in rows} == {"2025-01-01", "2025-12-31"}
    assert {r["metric_id"] for r in rows} == {"population_stock_start", "population_stock_end"}
    assert len(rows) == 4
    assert {tuple(r["quality"]) for r in rows} == {
        (),
        ("preliminary",),
        ("revised",),
        ("method_break",),
    }
    assert run(meta, place, row("10", flag="??"))["observations"][0]["status"] == "rejected"


def test_sex_sums_and_suppression(meta, place):
    complete = run(meta, place, row("10"), row("4", sex="M"), row("6", sex="F"))
    assert [r["value"] for r in complete["observations"]] == [6, 4, 10]
    inconsistent = run(meta, place, row("10"), row("4", sex="M"), row("7", sex="F"))
    assert all(r["value"] is None for r in inconsistent["observations"])
    assert all(
        r["reason"] == "inconsistent_comparable_sex_totals" for r in inconsistent["observations"]
    )
    suppressed = run(meta, place, row("10"), row("4", sex="M"), row("(D)", sex="F"))
    assert suppressed["observations"][0]["value"] is None
    assert suppressed["observations"][0]["status"] == "suppressed"
    assert suppressed["observations"][-1]["value"] == 10


def test_other_municipality_and_historical_quarantine(meta, place):
    result = run(
        meta, place, row("9000", code="506311"), row("12", year=2024), first=2024, last=2025
    )
    wrong = next(r for r in result["observations"] if r["source_code"] == "506311")
    assert wrong["identity_status"] == "source_code_mismatch"
    assert wrong["territory"] is None and wrong["value"] is None and wrong["raw_symbol"] is None
    assert result["actual"]["years"] == [2024]
    meta["mapping"]["valid_from"] = None
    meta["mapping"]["valid_to"] = None
    unresolved = run(meta, place, row("12"))["observations"][0]
    assert unresolved["reason"] == "historical_identity_unproven"
    assert unresolved["value"] is None


def test_type_identity_and_validity(meta, place):
    part = dict(place, type="municipality_part")
    with pytest.raises(ValueError, match="crosswalk"):
        run(meta, part, row("1"))
    meta["mapping"]["valid_to"] = "2024-01-01"
    result = run(meta, place, row("12"))
    assert result["observations"][0]["reason"] == "outside_documented_mapping_validity"
    assert result["territory"]["valid_from"] is None
    bounded_place = dict(place, valid_from="2021-01-01", valid_to="2024-01-01")
    meta["mapping"]["territory"] = territory.identity(bounded_place)
    meta["mapping"]["valid_to"] = "2026-01-01"
    result = run(meta, bounded_place, row("12"))
    assert result["observations"][0]["reason"] == "outside_territory_validity"


def test_incompatible_definitions_units_codes_and_release(meta, place):
    for field, value, match in (
        ("unit", "percent", "unit"),
        ("definition", "other", "definition"),
        ("release", "other", "release"),
        ("date", "2025-01-01", "Reference date"),
    ):
        changed = copy.deepcopy(meta)
        changed["layout"]["constants"][field] = value
        with pytest.raises(ValueError, match=match):
            run(changed, place, row("10"))
    with pytest.raises(ValueError, match="dimension"):
        run(meta, place, row("10", sex="total"))
    with pytest.raises(ValueError, match="Duplicate"):
        run(meta, place, row("10"), row("11"))
    with pytest.raises(ValueError, match="requested slice"):
        run(meta, place, row("10", year=2024))
    meta["layout"]["sex"] = {"M": "male"}
    with pytest.raises(ValueError, match="total population dimension"):
        run(meta, place, row("10", sex="M"))


def test_gaps_and_fingerprint_scope(meta, place):
    one = run(meta, place, row("0"), first=2021)
    two = run(meta, place, row("0"))
    assert one["actual"]["years"] == [2025]
    assert one["fingerprint"] != two["fingerprint"]
    assert any(g["year"] == 2021 and g["reason"] == "missing_source_cell" for g in one["gaps"])
    assert run(meta, place, row("1"))["fingerprint"] != two["fingerprint"]


def test_parse_schema_and_json(meta):
    layout = meta["layout"]
    with pytest.raises(ValueError, match="header"):
        list(population_input.export_rows(b"unexpected\n", layout))
    layout["format"] = "json"
    with pytest.raises(ValueError, match="array"):
        list(population_input.export_rows(b"{}", layout))
    with pytest.raises(ValueError, match="schema"):
        list(population_input.export_rows(b'[{"foo":0}]', layout))
    with pytest.raises(ValueError, match="Duplicate JSON"):
        list(population_input.export_rows(b'[{"foo":0,"foo":1}]', layout))
    assert list(population_input.export_rows(json.dumps([row(0)]).encode(), layout))[0][1] == row(0)


def test_refresh_timeout_403_and_unsafe_url(monkeypatch):
    url = (
        "https://statdata.statistics.sk/public/api/dc/opendata/cube/dataset/test/"
        "rows/test/columns/test/context/test?type=JSON"
    )
    calls = []
    error = URLError(TimeoutError("fixture timeout"))

    class Offline:
        def open(self, request, timeout):
            calls.append(timeout)
            raise error

    monkeypatch.setattr(population_input, "build_opener", lambda *_: Offline())
    with pytest.raises(sources.Unavailable, match="timeout"):
        population_input.refresh(url, "application/json")
    assert calls == [16, 16]
    error = HTTPError(url, 403, "fixture denial", None, None)
    with pytest.raises(sources.Unavailable, match="HTTP 403"):
        population_input.refresh(url, "application/json")
    assert calls == [16, 16, 16]
    with pytest.raises(ValueError, match="allowed"):
        population_input.refresh("https://example.test/data", "application/json")
    with pytest.raises(ValueError, match="filtered"):
        population_input.refresh(
            "https://statdata.statistics.sk/public/api/dc/v3/api-docs", "application/json"
        )


def test_cli_pinned_replay_and_bad_input(tmp_path, monkeypatch, capsys):
    def no_network(*_, **__):
        pytest.fail("Offline mode attempted network access")

    monkeypatch.setattr(population_input, "refresh", no_network)
    archive = regpj_archive()
    snapshots = []
    for label in ("first", "second"):
        path = tmp_path / label
        snapshot, pin = sources.acquire(
            path, "regpj", local_regpj=(archive, sources.sha(archive), None)
        )
        snapshots.append((path, pin))
    place = territory.resolve(snapshot, code="00001", registry="REGPJ")["territory"]
    metadata = metadata_for(place)
    layout = metadata["layout"]
    layout.update(
        columns=dict(zip(layout["header"], layout["header"])),
        sex={"T": "total"},
        reference={"E": "end"},
    )
    config = tmp_path / "input.json"
    config.write_text(json.dumps(metadata))
    manifest_pin = sources.sha(config.read_bytes())
    export = tmp_path / "fixture.csv"
    export.write_bytes(DATA)
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    (evidence / sources.sha(DOC)).write_bytes(DOC)

    def cli_args(label, snapshot_path, snapshot_pin):
        return [
            "fetch-population",
            "--country",
            "SK",
            "--code",
            "00001",
            "--registry",
            "REGPJ",
            "--from-year",
            "2025",
            "--to-year",
            "2025",
            "--territory-snapshot",
            str(snapshot_path),
            "--territory-sha256",
            snapshot_pin,
            "--metadata",
            str(config),
            "--metadata-sha256",
            manifest_pin,
            "--cache",
            str(tmp_path / "cache"),
            "--out",
            str(tmp_path / label),
            "--synthetic",
        ]

    a = cli_args("out-a", *snapshots[0])
    b = cli_args("out-b", *snapshots[1])
    assert main(a + ["--offline"]) == 7
    assert main(a + ["--import-file", str(export), "--evidence-dir", str(evidence)]) == 5
    info = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert info["actual"]["usable_cells"] == 1
    assert main(b + ["--offline"]) == 5
    fingerprint = info["fingerprint"]
    for filename in ("observations.json", "observations.csv"):
        assert (tmp_path / "out-a" / fingerprint / filename).read_bytes() == (
            tmp_path / "out-b" / fingerprint / filename
        ).read_bytes()
    with (tmp_path / "out-a" / fingerprint / "observations.csv").open() as stream:
        assert next(csv.DictReader(stream))["value"] == "0"
    (tmp_path / "cache" / "objects" / metadata["data_sha256"]).write_bytes(b"corrupt")
    assert main(b + ["--offline"]) == 6
    config.unlink()
    assert main(b + ["--offline"]) == 7

"""Synthetic fixtures, including deliberate conflicts. No real demographic values used."""

from copy import deepcopy

import pytest
from test_sk_territory import regpj_archive

from municipal_framework.cli import main
from municipal_framework.sk import demography as d
from municipal_framework.sk import sources, territory
from municipal_framework.sk.demography_cli import json_payload
from municipal_framework.sk.demography_input import Original

SPAN = ["2025-01-01", "2026-01-01"]


def observed(metric, count, date=None, **changes):
    return (
        dict(
            metric_id=metric,
            value=count,
            reference_date=date,
            period=None if date else SPAN,
            series_id="synthetic",
            source_kind="municipal_register",
            definition_id="example",
            release="r1",
            revision="first",
            territory={"code": "synthetic-01"},
            sex="total",
            age=None,
            status="observed",
            quality=[],
            evidence={"sha256": "a" * 64},
        )
        | changes
    )


@pytest.fixture
def sample():
    rows = {
        "opening": observed(d.STOCK, 100, SPAN[0]),
        "closing": observed(d.STOCK, 89, SPAN[1]),
        "births": observed("births", 1),
        "deaths": observed("deaths", 11),
        "in_migration": observed("in_migration", 3),
        "out_migration": observed("out_migration", 4),
    }
    return rows, dict(id="synthetic", year=2025, cells={key: key for key in rows})


def test_balances_missing_and_explicit_correction(sample):
    rows, control = sample
    specs = {"synthetic": {"balance_comparable": True}}
    assert d.balance(control, rows, specs)["values"] == {
        "natural_change": -10,
        "net_migration": -1,
        "total_change": -11,
        "correction": None,
        "expected_close": 89,
        "balance_residual": 0,
    }
    rows["closing"]["value"] += 2
    assert d.balance(control, rows, specs)["values"]["balance_residual"] == 2
    rows["correction"] = observed("correction", 2)
    control["cells"]["correction"] = "correction"
    assert d.balance(control, rows, specs)["values"]["balance_residual"] == 0
    del control["cells"]["births"]
    assert d.balance(control, rows, specs)["status"] == "unavailable"


@pytest.mark.parametrize(
    "changes",
    [
        {"period": ["2024-01-01", "2025-01-01"]},
        {"quality": ["method_break"]},
        {"territory": {"registry": "foreign"}},
        {"definition_id": "other"},
        {"revision": "changed"},
        {"release": "other"},
        {"evidence": {"sha256": "b" * 64}},
    ],
)
def test_balance_incompatibility(sample, changes):
    rows, control = sample
    rows["births"].update(changes)
    assert (
        d.balance(control, rows, {"synthetic": {"balance_comparable": True}})["status"]
        == "incompatible"
    )


def test_age_classes_require_exact_total_and_date():
    total = observed(d.STOCK, 100, SPAN[0])
    rows = {"total": total}
    for id, (lower, upper, count) in enumerate(((0, 14, 20), (15, 64, 60), (65, None, 20))):
        rows[str(id)] = observed(
            d.AGE, count, SPAN[0], id=str(id), age=dict(lower=lower, upper=upper)
        )
    c = dict(id="ages", total="total", groups=["0", "1", "2"])
    assert [r["share"] for r in d.age_check(c, rows)["shares"]] == [0.2, 0.6, 0.2]
    c["groups"].pop()
    assert d.age_check(c, rows)["reason"] == "incomplete_age_classes"
    c["groups"].append("2")
    rows["2"]["age"]["lower"] = 64
    assert d.age_check(c, rows)["reason"] == "overlapping_age_classes"
    rows["2"].update(reference_date=SPAN[1], age=dict(lower=65, upper=None))
    assert d.age_check(c, rows)["reason"] == "age_reference_date_or_metric_mismatch"
    rows["2"].update(reference_date=SPAN[0], status="suppressed", value=None)
    assert d.age_check(c, rows)["status"] == "unavailable"


def test_discrepancies_remain_cross_series():
    # Synthetic values deliberately differ by the magnitudes in the acceptance cases.
    rows = {
        "city": observed(d.STOCK, 1000, SPAN[0]),
        "school": observed(d.STOCK, 1066, SPAN[0], series_id="school"),
        "census": observed(d.STOCK, 667, SPAN[0], source_kind="census", series_id="census"),
    }
    for key, row in rows.items():
        row["id"] = key
    a = {"id": "a", "left": "school", "right": "city", "reason": "unresolved"}
    b = dict(a, left="city", right="census")
    assert d.comparison(a, rows)["difference"] == 66
    assert d.comparison(b, rows)["difference"] == 333
    assert rows["city"]["value"] == 1000


def test_primary_values_and_flags():
    assert d.read_token("0", "births", {}) == ("observed", 0, None)
    assert d.read_token("1 230", "births", {}) == ("observed", 1230, None)
    assert d.read_token("-1", d.STOCK, {})[0] == "rejected"
    assert d.read_token("-1", "correction", {}) == ("observed", -1, None)
    assert d.read_token("(D)", d.AGE, {"(D)": {"status": "suppressed"}}) == (
        "suppressed",
        None,
        None,
    )


def make_fixture(tmp_path):
    archive = regpj_archive()
    snapshots = tmp_path / "territory"
    snapshot, tpin = sources.acquire(
        snapshots, "regpj", local_regpj=(archive, sources.sha(archive), None)
    )
    place = territory.identity(
        territory.resolve(snapshot, code="00001", registry="REGPJ")["territory"]
    )
    body = (
        b"<table><tr><th>synthetic</th><th>persons</th></tr>"
        b"<tr><td>row A</td><td>0</td></tr></table>"
    )
    selector = dict(mode="html_cell", table=1, row=2, column=2, label="row A", header="persons")
    claim = dict(selector=selector, expected="0")
    doc = dict(
        publisher="Synthetic city",
        official_host="example.test",
        url="https://example.test/fixture",
        sha256=sources.sha(body),
        format="html",
        encoding="utf-8",
        mime="text/html",
        publication_date="2026-01-01",
        rights="synthetic",
        scope_evidence=[claim],
    )
    objects = tmp_path / "objects"
    objects.mkdir()
    (objects / doc["sha256"]).write_bytes(body)
    mapping = dict(
        territory=place,
        source_registry="synthetic",
        source_code="00001",
        first_date=SPAN[0],
        last_date=SPAN[1],
        verified=True,
        historical_continuity="unverified",
        proof=[dict(claim, document="local")],
    )
    series = dict(
        kind="municipal_register",
        publisher="Synthetic city",
        definition_id="synthetic",
        definition="synthetic",
        metric_definitions={d.STOCK: "synthetic", "correction": "synthetic correction"},
        balance_comparable=False,
        sex_comparable=False,
        mapping=mapping,
        legend={},
    )
    row = dict(
        id="stock",
        series="main",
        document="local",
        metric=d.STOCK,
        release="test",
        revision="test",
        sex="total",
        date=SPAN[0],
        **claim,
    )
    manifest = dict(
        version="demography-input/1.0.0",
        synthetic=True,
        territory=place,
        requested={"from_year": 2025, "to_year": 2025},
        documents={"local": doc},
        series={"main": series},
        observations=[row],
        balances=[],
        age_checks=[],
        comparisons=[],
    )
    return manifest, snapshots, tpin, objects


def test_offline_cli_pins_and_replay(tmp_path, capsys):
    manifest, snap, tpin, objects = make_fixture(tmp_path)
    config = tmp_path / "manifest.json"
    raw = json_payload(manifest)
    config.write_bytes(raw)
    prefix = [
        "import-demography",
        "--country",
        "SK",
        "--code",
        "00001",
        "--registry",
        "REGPJ",
        "--manifest",
        str(config),
        "--manifest-sha256",
        sources.sha(raw),
        "--originals",
        str(objects),
        "--territory-snapshot",
        str(snap),
        "--territory-sha256",
        tpin,
        "--synthetic",
        "--offline",
    ]
    roots = [tmp_path / "first", tmp_path / "second"]
    for root in roots:
        assert main(prefix + ["--out", str(root)]) == 5
    a, b = (next(root.iterdir()) for root in roots)
    assert a.name == b.name
    for filename in ("observations.json", "observations.csv", "checks.json", "checks.csv"):
        assert (a / filename).read_bytes() == (b / filename).read_bytes()
    obj = next(objects.iterdir())
    obj.write_text("changed")
    assert main(prefix + ["--out", str(roots[0])]) == 6
    obj.unlink()
    assert main(prefix + ["--out", str(roots[0])]) == 7
    assert "source_unavailable" in capsys.readouterr().out


def test_identity_and_correction_require_proof(tmp_path):
    manifest, _, _, objects = make_fixture(tmp_path)
    doc = manifest["documents"]["local"]
    parsed = Original(doc, (objects / doc["sha256"]).read_bytes())
    wrong = deepcopy(manifest)
    wrong["observations"][0]["source_code"] = "506311"
    result = d.normalize(
        wrong,
        {"local": parsed},
        manifest["territory"] | {"evidence": territory.evidence("a" * 64, "synthetic")},
        "b" * 64,
    )
    assert result["observations"][0]["value"] is None
    assert result["observations"][0]["reason"] == "source_code_mismatch"
    wrong = deepcopy(manifest)
    row = wrong["observations"][0]
    row.pop("date")
    row.update(period=SPAN, metric="correction")
    with pytest.raises(ValueError, match="Correction requires"):
        d.normalize(wrong, {"local": parsed}, manifest["territory"], "b" * 64)
    row["correction_basis"] = dict(expected="0", selector=row["selector"])
    place = manifest["territory"] | {"evidence": territory.evidence("a" * 64, "synthetic")}
    result = d.normalize(wrong, {"local": parsed}, place, "b" * 64)
    assert result["observations"][0]["correction_evidence"]["sha256"] == doc["sha256"]
    wrong["series"]["main"]["mapping"]["territory"] = dict(place, registry="other")
    with pytest.raises(ValueError, match="another territory"):
        d.normalize(wrong, {"local": parsed}, place, "b" * 64)

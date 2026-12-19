"""Offline selector and arithmetic regressions, without municipal originals."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from municipal_framework.cli import main
from municipal_framework.sk import finance, finance_cli
from municipal_framework.sk import finance_input as source
from municipal_framework.sk import finance_scenarios as model
from municipal_framework.sk.sources import sha

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config/sk-finance.json"


@pytest.fixture
def config():
    return json.loads(CONFIG.read_bytes())


@pytest.fixture
def sample(monkeypatch, config):
    def blocked(*args):
        pytest.fail("No network")

    monkeypatch.setattr("socket.socket.connect", blocked)

    def reader(stream):
        name = stream.getvalue().decode()
        pages = [["0,00 0,00 0,00"] * 50 for _ in range(60)]
        if name[:4].isdigit():
            pages[0][:2] = ["Záverečný účet mesta Handlová", "za rok " + name[:4]]
        if name == "2025.pdf":
            pages[2][29] += " 95,6"
            pages[8][39] += " 95,0"
            pages[21][11] = "Kategória 820 0,00"
        if name == "actual.pdf":
            pages[27][33] = "komunikácií 100 000 100 000 0,00"
        if name in {"initial.pdf", "forecast.pdf"}:
            pages[8][28] = pages[8][36] = "513997 Handlová 10 000 100,0 1 000,0 1 000 2 000 000"
        return SimpleNamespace(
            pages=[
                SimpleNamespace(extract_text=lambda extraction_mode, lines=lines: "\n".join(lines))
                for lines in pages
            ]
        )

    monkeypatch.setattr(source, "PdfReader", reader)
    sources = source.inventory()
    data = {name: name.encode() for name in sources}
    name = "PHASE_2_PROJECTION.md"
    data[name] = (ROOT / "docs/sk" / name).read_bytes()
    assert sha(data[name]) == sources[name]["sha256"]
    return finance_cli.audit(config, sources, data)


@pytest.mark.parametrize(
    "field,value",
    [
        ("ico", "00318095"),
        ("territory", "SK/municipality/513998"),
        ("year", 2024),
        ("period_end", "2025-01-01"),
        ("scope", "RO"),
        ("consolidated", True),
        ("unit", "CZK"),
        ("basis", "accrual"),
        ("phase", "actual"),
        ("scale", 1000),
        ("cents", None),
        ("status", "missing"),
    ],
)
def test_mixed_contract(sample, field, value):
    cells = sample["cells"]
    cells[0][field] = value
    with pytest.raises(ValueError):
        finance.index(cells)


def test_partial_or_duplicate(sample):
    cells = sample["cells"]
    for invalid in [cells[1:], cells + [cells[0]]]:
        with pytest.raises(ValueError):
            finance.index(invalid)


def test_identity():
    entity = dict(
        ico=source.ICO,
        sidlo="SK0227513997",
        pravnaForma="801",
        nazovUJ="Mesto Handlová",
        id=30508,
        idUctovnychZavierok=[1],
    )
    statement = dict(
        id=1,
        idUJ=30508,
        konsolidovana=True,
        obdobieOd="2025-01",
        obdobieDo="2025-12",
        datumZostaveniaK="2025-12-31",
    )

    def verify(e=entity, s=statement, code="513997"):
        source.verify_identity("Mesto Handlová <li>IČO: 00318094,", e, s, code)

    verify()
    for change in (
        dict(code="000000"),
        dict(e=dict(entity, ico="00000000")),
        dict(s=dict(statement, konsolidovana=False)),
        dict(s=dict(statement, obdobieDo="2024-12")),
    ):
        with pytest.raises(ValueError):
            verify(**change)


def test_revised_source_and_missing_cli(tmp_path):
    argv = [
        "audit-finance-sk",
        "--country",
        "SK",
        "--code",
        "513997",
        "--config",
        str(CONFIG),
        "--inputs",
        str(tmp_path),
        "--out",
        str(tmp_path / "out"),
    ]
    assert main(argv) == 7
    (tmp_path / "2021.pdf").write_bytes(b"revised")
    assert main(argv) == 6
    assert not (tmp_path / "out").exists()


def test_amounts():
    assert source.cents(None) is None
    assert source.cents("0,00") == 0
    assert source.cents("- 4 200,01") == -420001
    with pytest.raises(ValueError):
        source.cents("1,005")
    assert finance.percentage(1, 32) == "3.13"
    assert finance.percentage(0, 0) is None


def test_reconcile(sample, config):
    v = finance.index(sample["cells"])
    assert len(sample["residuals"]) == 70 and not sample["coverage"]["differences"]
    v["2025.actual.fo_out"] = 500
    v["2025.actual.deposit_out"] = 75
    v["2025.actual.net_fo"] = -425
    v["2025.actual.road"] = 1
    checks = finance.reconcile(v)
    residuals = {r["target"]: r["residual_cents"] for r in checks}
    assert residuals["2025.actual.expense"] == -500
    assert residuals["2025.actual.net_fo"] == 0
    assert residuals["2025.actual.road"] == 1
    assert model.scenarios(v, config, sample["upstream"], checks)["status"] == "unavailable"
    sample["strategy"] = finance.strategy(checks)
    report = finance_cli.report(sample).decode()
    assert "nezhodujú" in report and "pokrýva" not in report


def test_no_legal_inputs(sample):
    result = model.dpfo(finance.index(sample["cells"]), {})
    assert result["rules"] is None and result["law_status"] == "unavailable"
    assert result["entitlement_cents"] is None and result["entitlement_gap_cents"] is None


def test_sensitivity(sample, config):
    config["variants"][0].update(variable_pct=0, other_revenue_pct=100)
    v = finance.index(sample["cells"])
    v.update(
        {
            "2025.actual.current_income": 500,
            "2025.actual.current_grants": 200,
            "2025.actual.dpfo": 200,
            "2025.actual.current_expense": 50,
        }
    )
    rows = model.scenarios(v, config, sample["upstream"], sample["residuals"])["rows"]
    assert len(rows) == 9
    assert all(r["current_balance_cents"] == 550 for r in rows[:3])
    assert [r["population_2040"] for r in rows[:3]] == [13467, 13285, 12837]


def test_wrong_assumptions(config):
    model.validate(config)
    for change in (
        dict(population_date="2025-01-01"),
        dict(base_year=2024),
        dict(variants=config["variants"] * 2),
    ):
        with pytest.raises(ValueError):
            model.validate(dict(config, **change))
    with pytest.raises(ValueError):
        model.upstream("| 2026 | 0 | 0 | 0 |\n| 2040 | 1 | 2 | 3 |")


def test_manifest(sample):
    files = finance_cli.outputs(sample)
    assert files == finance_cli.outputs(sample)
    manifest = json.loads(files.pop("manifest.json"))
    assert manifest["sha256"] == {k: sha(v) for k, v in files.items()}
    assert len(files["cells.csv"].splitlines()) == 243


def test_plan_difference_preserved_without_changing_actuals(sample, config):
    values = finance.index(sample["cells"])
    values["2025.approved.ro_subtotal"] = -50
    checks = finance.reconcile(values)
    assert [c["residual_cents"] for c in checks if c["verdict"] == "difference"] == [-50]
    assert model.scenarios(values, config, sample["upstream"], checks)["status"] == "illustrative"
    values["2024.actual.less_waste"] = -100
    values["2024.actual.service_base"] = -100
    assert not any(
        c["residual_cents"]
        for c in finance.reconcile(values)
        if c["target"].endswith("service_base")
    )


def test_ro_scope_through_layout_changes(sample):
    values = finance.index(sample["cells"])
    for y in source.ROWS:
        values[f"{y}.actual.ro_in"] = 10
    balances = [r["cents"] for r in finance.indicators(values) if r["metric"] == "current_balance"]
    # 2025 uses the separately reported total and checks it against its parts.
    assert balances == [10, 0, 0, 0, 0]
    differences = {c["target"] for c in finance.reconcile(values) if c["residual_cents"]}
    assert differences == {
        "2021.actual.income",
        "2025.actual.income",
        "2025.actual.current_income",
        "2025.actual.ro_in",
    }


@pytest.mark.parametrize("phase", source.PHASES)
def test_ro_detail_reconciles_every_phase(sample, phase):
    values = finance.index(sample["cells"])
    prefix = f"2025.{phase}."
    values[prefix + "ro_item_1"] += 1
    assert {
        c["target"]: c["residual_cents"] for c in finance.reconcile(values) if c["residual_cents"]
    } == {prefix + "ro_in": -1, prefix + "ro_subtotal": -1}


def test_published_ro_discrepancies(sample):
    values = finance.index(sample["cells"])
    for key, amount in enumerate([81641, 79576, 101735, 28440, 31380, 201070], 1):
        values[f"2025.approved.ro_item_{key}"] = 100 * amount
    values["2025.approved.ro_in"] = 52384200
    values["2025.approved.ro_subtotal"] = 50922300
    checks = {c["target"]: c["residual_cents"] for c in finance.reconcile(values)}
    assert checks["2025.approved.ro_subtotal"] == -1461900
    assert checks["2025.approved.ro_in"] == 0
    for key in ("ro_in", "ro_subtotal"):
        values["2025.actual." + key] = 65040980
        values["2025.amended." + key] = 68457900
    values["2025.actual.ro_item_1"] = 12739597
    values["2025.amended.ro_item_1"] = 12632300
    rates = {
        k: dict(original=v)
        for k, v in [("ro_in", "95,6"), ("ro_subtotal", "95,0"), ("ro_item_1", "100,9")]
    }
    assert [(r["expected"], r["verdict"]) for r in finance.ro_execution(values, rates)] == [
        ("95.0", "FAIL"),
        ("95.0", "PASS"),
        ("100.8", "FAIL"),
    ]


def test_rate_extraction_and_missing_denominator(sample):
    assert len(sample["ro_execution"]) == 8
    assert sample["coverage"]["rate_unavailable"] == 8
    assert sample["ro_execution"][0]["original"] == "95,6"
    assert sample["ro_execution"][-1]["original"] == "95,0"
    assert "95,6 | — | UNAVAILABLE" in finance_cli.report(sample).decode()
    assert sample["ro_execution"][0]["selector"]["page"] == 3
    assert sample["ro_execution"][-1]["selector"]["line"] == 40
    v = {"2025.actual.ro_in": 1, "2025.amended.ro_in": 0}
    rates = {"ro_in": {"original": "0,0"}}
    assert finance.ro_execution(v, rates)[0]["verdict"] == "UNAVAILABLE"
    v["2025.amended.ro_in"] = 2000
    rates["ro_in"]["original"] = "0,1"
    assert finance.ro_execution(v, rates)[0]["verdict"] == "PASS"
    rates["ro_in"]["original"] = None
    assert finance.ro_execution(v, rates)[0]["verdict"] == "UNAVAILABLE"


def test_me03_requires_both_checks_once(sample):
    checks = [c for c in sample["residuals"] if c["target"].startswith("2025.actual.road")]
    a, b = checks
    for rows in ([], [a], [b], [a, a], [a, b, b], [a, dict(b, verdict="unknown")]):
        result = finance.strategy(rows)["ME03"]
        assert result["verification"] == "UNAVAILABLE"
        assert "pokrýva" not in result["finding"]
    assert finance.strategy(checks)["ME03"]["verification"] == "PASS"
    assert finance.strategy([a, dict(b, verdict="difference")])["ME03"]["verification"] == "FAIL"

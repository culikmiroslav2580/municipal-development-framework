"""Synthetic documents and observations for the offline SK audit."""

from copy import deepcopy
from io import BytesIO

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from municipal_framework.cli import main
from municipal_framework.sk import strategy
from municipal_framework.sk.demography_cli import json_payload
from municipal_framework.sk.sources import sha

TERRITORY = dict(country="SK", type="municipality", code="000001")


@pytest.fixture
def audit_fixture(tmp_path):
    writer = PdfWriter()
    page = writer.add_blank_page(500, 300)
    name = NameObject
    page[name("/Resources")] = DictionaryObject(
        {
            name("/Font"): DictionaryObject(
                {
                    name("/F1"): DictionaryObject(
                        {
                            name("/Type"): name("/Font"),
                            name("/Subtype"): name("/Type1"),
                            name("/BaseFont"): name("/Helvetica"),
                        }
                    )
                }
            ),
        }
    )
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 14 Tf 50 50 Td (Synthetic municipality 000001) Tj ET")
    page[name("/Contents")] = content
    stream = BytesIO()
    writer.write(stream)
    (tmp_path / "synthetic.pdf").write_bytes(stream.getvalue())
    place = dict(
        source="prm",
        page=1,
        printed=None,
        selector="Synthetic municipality",
        anchors=["000001"],
        method="text",
    )
    claim = dict(
        id="synthetic",
        category="schedule",
        kind="plan",
        reference="2026",
        definition="Synthetic term",
        unit=None,
        claim="Synthetic action",
        citation=place,
        evidence=[],
        method="documented",
        severity="low",
        finding="Synthetic finding",
        recommendation="Synthetic recommendation",
        details=None,
        compare=None,
    )
    config = dict(
        contract="sk-strategy-audit-input/1.0.0",
        audit_date="2026-12-18",
        territory=TERRITORY,
        territory_citation=place,
        edition_status="officially_posted_approval_unverified",
        scope="Synthetic fixture",
        claims=[claim],
        sources={
            "prm": dict(
                file="synthetic.pdf",
                url="https://example.test/synthetic",
                sha256=sha(stream.getvalue()),
                version="synthetic",
                date=None,
                mime="application/pdf",
                publisher="Synthetic",
                scope="Synthetic",
                rights="synthetic",
            )
        },
    )
    return config, tmp_path


def test_audit_replay_and_integrity(audit_fixture, monkeypatch):
    cfg, folder = audit_fixture

    def reject_network(*args):
        pytest.fail("Unexpected network access")

    monkeypatch.setattr("socket.socket.connect", reject_network)
    path = folder / "config.json"
    path.write_bytes(json_payload(cfg))

    def run(out):
        return main(
            [
                "audit-strategy-sk",
                "--country",
                "SK",
                "--code",
                "000001",
                "--config",
                str(path),
                "--inputs",
                str(folder),
                "--out",
                str(folder / out),
            ]
        )

    assert run("a") == run("b") == 5
    first = next((folder / "a").iterdir())
    second = next((folder / "b").iterdir())
    assert first.name == second.name
    assert {p.name: p.read_bytes() for p in first.iterdir()} == {
        p.name: p.read_bytes() for p in second.iterdir()
    }
    (folder / "synthetic.pdf").write_text("wrong bytes")
    assert run("invalid") == 6
    (folder / "synthetic.pdf").unlink()
    assert run("invalid") == 7
    assert not (folder / "invalid").exists()


@pytest.mark.parametrize(
    ("field", "value"),
    [("contract", "unknown"), ("page", 2), ("anchors", ["not on page"]), ("method", "fake")],
)
def test_invalid_contract_or_selector(audit_fixture, field, value):
    cfg, folder = audit_fixture
    if field == "contract":
        cfg[field] = value
    else:
        cfg["claims"][0]["citation"] = dict(cfg["claims"][0]["citation"], **{field: value})
    with pytest.raises(ValueError):
        strategy.audit(cfg, folder, "000001")


def test_audit_rejects_wrong_municipality(audit_fixture):
    cfg, folder = audit_fixture
    with pytest.raises(ValueError, match="Requested municipality"):
        strategy.audit(cfg, folder, "000002")


def test_comparison_changes_only_on_compatible_evidence():
    check = dict(cell="population", date="2022-01-01", definition="sodb", value=100)
    observation = dict(
        id="population",
        value=100,
        unit="person",
        reference_date="2022-01-01",
        definition="Synthetic SODB",
        definition_id="sodb",
        territory=TERRITORY,
        evidence={},
        status="observed",
        sex="total",
        metric_id="population_stock",
    )
    claim = {"unit": "person"}

    def compare(observations):
        return strategy.observation_comparison(check, observations, claim, TERRITORY)[0]

    assert compare({}) == "insufficient_evidence"
    assert compare({"population": observation}) == "supported"
    assert compare({"population": dict(observation, value=110)}) == "contradicted"
    for change in (
        dict(definition_id="municipal"),
        dict(reference_date="2022-12-31"),
        dict(unit="percent"),
        dict(territory=TERRITORY | {"type": "settlement"}),
    ):
        assert compare({"population": observation | change}) == "not_comparable"
    assert compare({"population": dict(observation, status="rejected")}) == "insufficient_evidence"


def test_changes_affect_fingerprint_and_old_context_is_dated(audit_fixture):
    cfg, folder = audit_fixture
    initial = strategy.audit(cfg, folder, "000001")
    changed = deepcopy(cfg)
    changed["claims"][0].update(method="expired_context", reference="2022-12-31")
    reviewed = strategy.audit(changed, folder, "000001")
    assert initial["fingerprint"] != reviewed["fingerprint"]
    assert reviewed["claims"][0]["verdict"] == "outdated_at_audit_date"
    changed["claims"][0]["reference"] = "2030-12-31"
    with pytest.raises(ValueError, match="earlier"):
        strategy.audit(changed, folder, "000001")


@pytest.mark.parametrize(
    ("claim_id", "input_case", "verdict", "phrase"),
    [
        ("DEM02", "absent", "insufficient_evidence", "Chýba pozorovanie"),
        ("DEM02", "rejected", "insufficient_evidence", "nepoužiteľný stav"),
        ("DEM02", "same", "supported", "Hodnoty sa zhodujú"),
        ("DEM02", "different", "contradicted", "Hodnoty sú v rozpore"),
        ("DEM03", "absent", "insufficient_evidence", "Chýba pozorovanie"),
        ("DEM03", "other_date", "not_comparable", "nie sú porovnateľné"),
        ("DEM04", "absent", "insufficient_evidence", "Dostupné dôkazy nestačia"),
        ("DEM04", "same", "insufficient_evidence", "Dostupné dôkazy nestačia"),
    ],
)
def test_current_finding_across_formats(
    audit_fixture, monkeypatch, claim_id, input_case, verdict, phrase
):
    """Use reviewed claim definitions with a synthetic PDF and simulated observation layer."""
    import csv
    import json
    from pathlib import Path

    cfg, folder = audit_fixture
    pilot = Path(__file__).parents[1] / "docs/sk/handlova-strategy-audit.json"
    claims = json.loads(pilot.read_bytes())["claims"]
    claim = next(row for row in claims if row["id"] == claim_id)
    cfg["claims"] = [dict(claim, citation=cfg["territory_citation"])]
    if input_case != "absent":
        check = claim["compare"] or {}
        cell = check.get("cell", "unrelated")
        observation = dict(
            id=cell,
            status="rejected" if input_case == "rejected" else "observed",
            value=check.get("value", 1) + int(input_case == "different"),
            reference_date="2022-01-01" if input_case == "other_date" else check.get("date"),
            definition_id=check.get("definition"),
            definition="synthetic",
            unit="person",
            sex="total",
            territory=TERRITORY,
            metric_id="population_stock",
            evidence={},
        )
        raw = b"{}"
        (folder / "obs.json").write_bytes(raw)
        cfg["sources"]["obs"] = dict(
            cfg["sources"]["prm"], file="obs.json", mime="application/json", sha256=sha(raw)
        )
        monkeypatch.setattr(
            strategy, "checked_observations", lambda *_: ({cell: observation}, "test")
        )
    path = folder / "config.json"
    path.write_bytes(json_payload(cfg))
    out = folder / "out"
    assert (
        main(
            [
                "audit-strategy-sk",
                "--country",
                "SK",
                "--code",
                "000001",
                "--config",
                str(path),
                "--inputs",
                str(folder),
                "--out",
                str(out),
            ]
        )
        == 5
    )
    run = next(out.iterdir())
    row = json.loads((run / "audit.json").read_bytes())["claims"][0]
    with (run / "claims.csv").open(newline="", encoding="utf-8") as stream:
        exported = next(csv.DictReader(stream))
    report = (run / "audit.md").read_text()
    assert row["verdict"] == exported["verdict"] == verdict
    assert row["manual_finding"] == exported["manual_finding"] == claim["finding"]
    assert row["finding"] == exported["finding"]
    assert phrase in row["finding"] and row["finding"] in report
    assert f"## {claim_id} · {verdict}" in report
    assert claim["finding"] not in report and claim["finding"] not in row["finding"]
    if input_case == "different":
        assert str(check["value"]) in row["finding"]
        assert str(observation["value"]) in row["finding"]

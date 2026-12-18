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

import importlib
import json
import pkgutil
from math import fsum

import pytest

import municipal_framework
from municipal_framework.claim_candidates import candidates
from municipal_framework.cohort_model import DIRECTIONS, Schedule, annual_step
from municipal_framework.cz.rud_rules import progressive, property_size_coefficient
from municipal_framework.document_text import units
from municipal_framework.fiscal_appraisal import discounted, land_area
from municipal_framework.periods import combine, peer_members
from municipal_framework.profile import local_path, sha256, verify_inputs
from municipal_framework.projection import CELLS
from municipal_framework.publication_edition_release import problems
from municipal_framework.snapshot_store import backup, inventory, restore
from municipal_framework.strategy_audit import evaluate
from municipal_framework.text_similarity import aligned_excerpt


def test_all_package_modules_are_importable():
    pytest.importorskip("geopandas")
    for item in pkgutil.walk_packages(municipal_framework.__path__, "municipal_framework."):
        importlib.import_module(item.name)


def test_cohort_accounting():
    stock = {k: 100 for k in CELLS}
    schedule = Schedule(
        {29: 0.1},
        dict.fromkeys(CELLS, 0.01),
        0.49,
        {key: (0, 0, 0) for key in DIRECTIONS},
        dict.fromkeys(CELLS, 1),
    )
    close, flow = annual_step(stock, schedule)
    assert flow["births"] == 10
    assert fsum(close.values()) == pytest.approx(fsum(stock.values()) + flow["natural_change"])
    assert flow["net_migration"] == 0


def test_period_peer_selection_and_missing_values():
    annual = {
        "100001": {2020: {"population": 9000}, 2021: {"population": 8500}},
        "100002": {2020: {"population": 7000}, 2021: {"population": 16000}},
        "100003": {2020: {"population": 3000}, 2021: {"population": 6500}},
    }
    dyn, fixed = peer_members(annual, "100001", 5000, 15000, range(2021, 2022))
    assert dyn[2021] == {"100003"} and fixed[2021] == {"100002"}
    assert combine([1, None], "sum") is None
    assert combine([10, -10], "compound") == pytest.approx(-1)


def test_snapshot_backup_and_restore(tmp_path):
    project = tmp_path / "project"
    raw = project / "data/raw"
    objects = raw / "sha256"
    objects.mkdir(parents=True)
    file = tmp_path / "download"
    file.write_bytes(b"synthetic object")
    digest = sha256(file)
    (objects / digest).write_bytes(file.read_bytes())
    manifest = project / "sources.json"
    manifest.write_text(json.dumps({"a": {"url": "https://example.test/data", "sha256": digest}}))
    required = {"sources.json": ["unit-fixture"]}
    assert inventory(project, required)["objects"][0]["required"]
    stored = tmp_path / "backup"
    backup(project, stored, required)
    out = tmp_path / "restored"
    restore(stored, out)
    assert sha256(out / "data/raw/sha256" / digest) == digest
    preserved = out / "data/raw/sha256" / digest
    preserved.chmod(0o644)
    preserved.write_bytes(b"conflict")
    with pytest.raises(ValueError, match="Destination conflict"):
        restore(stored, out)


def test_profile_path_and_hash_are_enforced(tmp_path):
    p = tmp_path / "numbers.csv"
    p.write_text("test")
    keys = ("annual_panel", "opening_stock", "cohort_schedules")
    inputs = {k: {"path": "numbers.csv", "sha256": sha256(p)} for k in keys}
    assert set(verify_inputs({"inputs": inputs}, tmp_path)) == set(keys)
    with pytest.raises(ValueError, match="outside"):
        local_path(tmp_path, "../elsewhere")
    p.write_text("changed")
    with pytest.raises(ValueError, match="checksum"):
        verify_inputs({"inputs": inputs}, tmp_path)


def test_fiscal_rules_and_land_accounting():
    assert progressive(10001) > progressive(10000)
    assert property_size_coefficient(10000) < property_size_coefficient(10001)
    assert discounted([-100, 110], 0.1) == pytest.approx(0)
    assert land_area(1000, 30, 4, "within_site") == (880, 0)


def test_optional_audit_tools_preserve_location():
    rows = candidates("PLAN", units("V obci žilo 1200 obyvatel. V roce 2020 vznikla škola.", 8))
    assert rows and all(row["pdf_page"] == 8 for row in rows)
    first, second, n = aligned_excerpt(
        "Poznámka. Účetní období bylo ukončeno po dvou letech.",
        "Účetní období bylo ukončeno po dvou letech, bez výhrad.",
    )
    assert n >= 6 and first.startswith("Účetní") and second.startswith("Účetní")
    assert evaluate({"relation": "none", "value": "V"}, {"V": {"value": None}}) is None


def test_approval_is_independent_of_reader_facing_copy():
    out = problems(
        {"state": "review_candidate", "approvals": {}},
        [{"id": "METHOD", "kind": "methodology"}],
        "new-digest",
    )
    assert "state is review_candidate" in out
    assert "no owner decision for METHOD" in out

"""Availability view must not conflate source retrieval with verified analytical data."""
from test_handlova_portal import PORTAL, module

health = module("data_health_test", PORTAL / "data_health.py")


def test_dates_require_real_date_and_explicit_timezone():
    assert health.format_stamp("2026-12-30") == "30. 12. 2026"
    assert health.format_stamp("2026-12-30T13:50:08+01:00") == "30. 12. 2026, 12:50 UTC"
    assert health.format_stamp("2026-12-30T12:50:08Z") == "30. 12. 2026, 12:50 UTC"
    for value in (None, "", "bad", 0, "2026-02-30", "2026-12-30T09:00:00"):
        assert health.format_stamp(value) == "Nezistené"


def test_unknown_missing_duplicate_and_unregistered_are_fail_closed():
    registry = {"sources": [{"id": k} for k in "abcdefgh"]}
    snapshot = {"sources": [
        {"id": "a", "status": "changed", "last_success": "2026-12-30"},
        {"id": "b", "status": "error", "last_success": "2026-12-29"},
        {"id": "c", "status": "error", "last_success": None},
        {"id": "d", "status": "unchanged", "last_success": "wrong"},
        {"id": "e", "status": "success", "last_success": "2026-12-30"},
        {"id": "e", "status": "success", "last_success": "2026-12-30"},
        {"id": "f", "status": "unrecognized", "last_success": "2026-12-29"},
        {"id": "g", "status": "baseline", "last_success": "2026-12-30"},
        {"id": "extra", "status": "success", "last_success": "2026-12-30"},
    ]}
    assert health.counts(registry, snapshot) == {"ok": 2, "retained": 1,
                                               "failed": 1, "unknown": 4}
    assert health.count_summary(registry, snapshot).startswith("2 z 8")
    assert health.counts({}, snapshot) == {"ok": 0, "retained": 0, "failed": 0, "unknown": 0}


def test_timeout_is_not_live_success_and_error_message_not_republished():
    grant_registry = {"sources": [{"id": "program"}]}
    grant_snapshot = {"checked_on": "2026-12-30", "sources": [
        {"id": "program", "status": "error", "last_success": "2026-12-29",
         "error": "OSError: <secret raw trace> timed out"},
    ]}
    labour = {"checked_on": "2026-12-20", "last_success": "2026-12-19",
              "status": "error", "observations": [{"month": "2026-11"}]}
    content = health.render({}, {}, {}, grant_registry, grant_snapshot, labour)
    assert "Výpadok · starší úspešný zber" in content
    assert "Časový limit (timeout)" in content
    assert "30. 12. 2026" in content and "29. 12. 2026" in content
    assert "2026-11" in content and "20. 12. 2026" in content
    assert "0 z 1 evidovaných zdrojov s úspešnou kontrolou" in content
    assert "Kontrola úspešná" not in content
    assert "secret raw trace" not in content
    assert "nie zo živej kontroly" in content
    assert "Úspešný zber neznamená úplné ani nezávislé odborné overenie" in content


def test_missing_feeds_dont_become_zero_observations_or_success():
    content = health.render({}, {}, {}, {}, {}, {})
    assert "Bez potvrdeného úspechu" in content
    assert content.count("Nezistené") >= 9
    assert "Všetky evidované kontroly úspešné" not in content
    assert "Kontrola úspešná" not in content
    assert "Výpadok · starší úspešný zber" not in content
    assert "stavebná kapacita ostáva neurčená" in content


def test_successful_snapshot_and_observation_date_have_separate_roles():
    law_registry = {"sources": [{"id": "law"}]}
    law_snapshot = {"checked_at": "2026-12-30T12:00:00Z", "sources": [
        {"id": "law", "status": "unchanged", "last_success": "2026-12-30T12:00:00Z"},
    ]}
    labour = {"checked_on": "2026-12-20", "last_success": "2026-12-20",
              "status": "success", "observations": [{"month": "2026-11"}]}
    evidence = {"history": [[2026, 100]], "finance": [[2025]], "stock": [[2021, 200]],
                "geology": {"registry_checked_on": "2026-12-29"}}
    content = health.render(evidence, law_registry, law_snapshot, {}, {}, labour)
    assert "Všetky evidované kontroly úspešné" in content
    assert "30. 12. 2026, 12:00 UTC" in content
    assert "Kontrola úspešná" in content
    assert "2026-11" in content and "20. 12. 2026" in content
    assert "1. 1. 2026" in content and ">2025<" in content and ">2021<" in content
    assert "Scenáre do roku 2040 nie sú pozorované údaje" in content


def test_health_published_from_actual_canonical_inputs():
    builder = module("health_test_builder", PORTAL / "build.py")
    law_registry, legislative = builder.radar_data()
    grant_registry, _, grants = builder.grants.inputs()
    expected = health.render(builder.D, law_registry, legislative, grant_registry,
                             grants, builder.labour_snapshot())
    text = (PORTAL / "public/metodika.html").read_text()
    assert expected in text
    assert 'href="metodika.html#stav-udajov"' in (PORTAL / "public/index.html").read_text()
    assert (PORTAL / "public/source/data_health.py").read_bytes() == (
        PORTAL / "data_health.py").read_bytes()


def test_validated_labour_refresh_updates_only_approved_outputs(tmp_path, monkeypatch):
    import json
    import shutil

    builder = module("refresh_test_builder", PORTAL / "build.py")
    base = tmp_path / "portal"
    shutil.copytree(PORTAL, base, ignore=shutil.ignore_patterns("public", "__pycache__"))
    shutil.copytree(PORTAL.parent / "LICENSES", tmp_path / "LICENSES")
    monkeypatch.setattr(builder, "BASE", base)
    before, after = tmp_path / "before", tmp_path / "after"
    builder.build(before)
    path = base / "data/labour-snapshot.json"
    candidate = json.loads(path.read_text())
    # Synthetic test fixture, never published: same observations, later successful check.
    candidate["checked_on"] = candidate["last_success"] = "2027-01-04"
    path.write_text(json.dumps(candidate, ensure_ascii=False))
    builder.build(after)
    changed = {str(f.relative_to(after)) for f in after.rglob("*") if f.is_file()
               and f.read_bytes() != (before / f.relative_to(after)).read_bytes()}
    assert changed == {"source/data/labour-snapshot.json", "index.html", "praca.html",
                       "metodika.html"}
    workflow = (PORTAL.parent / ".github/workflows/labour-monitor.yml").read_text()
    assert '"portal/public/metodika.html",' in workflow
    assert 'portal/public/praca.html portal/public/metodika.html\n' in workflow

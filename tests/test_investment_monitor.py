"""Evidence-led investment register regression checks."""
import importlib.util
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

PORTAL = Path(__file__).resolve().parents[1] / "portal"


def test_transition_register():
    d = json.loads((PORTAL / "data/investment-monitor.json").read_text())
    assert d["schema_version"] == 1
    assert d["mandate"]["from"] == "2026-11-23"
    assert d["inherited_program"]["approved_on"] == "2022-06-30"
    assert len({r["id"] for r in d["projects"]}) == len(d["projects"])
    for row in d["projects"]:
        assert row["events"]
        for key in ("budget_eur", "spent_eur", "progress_pct", "confirmed_due_date"):
            assert row[key] is None
        for e in row["events"]:
            s = d["sources"][e["source"]]
            assert date.fromisoformat(s["date"]) <= date.fromisoformat(d["checked_on"])
            assert urlsplit(s["url"]).scheme == "https"
            assert urlsplit(s["url"]).hostname == "www.handlova.sk"
    assert sum(r["signal"] == "priority" for r in d["projects"]) == 2
    assert next(r for r in d["projects"] if r["id"] == "sports")["signal"] == "agenda"


def test_monitor_renders_every_record():
    spec = importlib.util.spec_from_file_location("investment_build", PORTAL / "build.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    d = json.loads((PORTAL / "data/investment-monitor.json").read_text())
    html = builder.page("strategia")
    assert html.count("data-project data-signal") == len(d["projects"])
    assert "Nový ucelený program sa v skontrolovaných podkladoch nenašiel" in html
    assert "Neoverené hodnoty nie sú nula" in html
    assert "Ciele a dôkazy" in html
    assert "Rozvojové scenáre" in html
    assert 'href="source/data/investment-monitor.json"' in html

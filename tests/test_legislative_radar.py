"""Offline regression checks for the legislative radar; no live requests."""
import importlib.util
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

PORTAL = Path(__file__).resolve().parents[1] / "portal"


def load_module(name):
    spec = importlib.util.spec_from_file_location(name, PORTAL / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


collector = load_module("collect_legislation")
builder = load_module("build")


class RadarTests(unittest.TestCase):
    def test_classifier_word_start(self):
        topics = json.loads((PORTAL / "data/legislative-sources.json").read_text())["topics"]
        self.assertNotIn("Životné prostredie", collector.classify("Návod na vyplnenie žiadosti", topics))
        self.assertIn("Životné prostredie", collector.classify("Vodné hospodárstvo", topics))
        self.assertIn("Sociálne služby", collector.classify("Nové opatrovateľské služby", topics))

    def test_source_failure_keeps_history_and_leads(self):
        with tempfile.TemporaryDirectory() as temporary:
            registry, output = (Path(temporary) / name for name in ("registry.json", "snapshot.json"))
            registry.write_text(json.dumps({"sources": [{"id": "test", "url": "https://example.org/"}], "topics": []}))
            lead = dict(title="Sample", url="https://example.org/a", categories=["Financie"],
                        status="neoverený odkaz", deadline=None)
            with patch.object(collector, "REGISTRY", registry), patch.object(collector, "OUTPUT", output):
                with patch.object(collector, "collect", return_value=("a", [lead])):
                    self.assertEqual(collector.main(), 0)
                baseline = json.loads(output.read_text())
                with patch.object(collector, "collect", side_effect=OSError("unavailable")):
                    self.assertEqual(collector.main(), 1)
                failed = json.loads(output.read_text())
                self.assertEqual(failed["sources"][0]["status"], "error")
                self.assertEqual(failed["sources"][0]["fingerprint"], "a")
                self.assertEqual(failed["leads"], baseline["leads"])
                self.assertEqual(failed["history"][:-1], baseline["history"])
                self.assertEqual(failed["history"][-1]["status"], "error")
                with patch.object(collector, "collect", side_effect=OSError("still unavailable")):
                    self.assertEqual(collector.main(), 1)
                self.assertEqual(json.loads(output.read_text())["history"], failed["history"])
                with patch.object(collector, "collect", return_value=("b", [lead])):
                    self.assertEqual(collector.main(), 0)
                recovered = json.loads(output.read_text())
                self.assertEqual(recovered["sources"][0]["status"], "changed")
                self.assertEqual(recovered["leads"][0]["first_seen"], baseline["leads"][0]["first_seen"])
                self.assertEqual([event["status"] for event in recovered["history"]],
                                 ["baseline", "error", "changed", "recovered"])
                new_lead = dict(lead, url="https://example.org/b")
                with patch.object(collector, "collect", return_value=("b", [lead, new_lead])):
                    self.assertEqual(collector.main(), 0)
                    updated = json.loads(output.read_text())
                    self.assertEqual(updated["history"][-1]["status"], "new_leads")
                    self.assertEqual(updated["history"][-1]["count"], 1)
                    self.assertEqual(updated["history"][-1]["categories"], ["Financie"])
                    self.assertEqual(collector.main(), 0)
                self.assertEqual(json.loads(output.read_text())["history"], updated["history"])

    def test_alert_feed_and_panel(self):
        registry = {"sources": [{"id": "test", "name": "Zdroj & test", "url": "https://example.org/"}]}
        history = [
            {"id": "test", "at": "2026-12-19T05:15:00+00:00", "status": "baseline"},
            {"id": "test", "at": "2026-12-20T05:15:00+00:00", "status": "changed"},
            {"id": "test", "at": "2026-12-20T05:15:00+00:00", "status": "new_leads",
             "count": 2, "categories": ["Financie", "Kultúra"]},
            {"id": "test", "at": "2026-12-21T05:15:00+00:00", "status": "error"},
            {"id": "test", "at": "2026-12-22T05:15:00+00:00", "status": "recovered"},
        ]
        snapshot = {"history": history + [history[1]], "checked_at": history[-1]["at"]}
        alerts = builder.radar_alerts(registry, snapshot)
        self.assertEqual(len(alerts), 4)
        self.assertEqual(alerts[0]["kind"], "recovered")
        self.assertEqual(builder.radar_alerts(registry, {"history": [history[0]]}), [])
        feed = builder.alert_feed(registry, snapshot)
        self.assertEqual(feed, builder.alert_feed(registry, snapshot))
        items = ET.fromstring(feed).findall("./channel/item")
        self.assertEqual(len(items), 4)
        self.assertEqual(len({item.findtext("guid") for item in items}), 4)
        panel = builder.alert_panel(registry, snapshot)
        for alert, item in zip(alerts, items):
            self.assertEqual(item.findtext("title"), alert["title"])
            self.assertEqual(item.findtext("link"), builder.RADAR_URL + "#" + alert["id"])
            self.assertIn(f'id="{alert["id"]}"', panel)
            self.assertIn("+0000", item.findtext("pubDate"))
        self.assertIn("Zdroj &amp; test", panel)
        self.assertIn("Počet: 2", panel)
        self.assertIn("nie overené právne povinnosti", builder.alert_feed(registry, {}).decode())
        self.assertIn("Zatiaľ nie sú", builder.alert_panel(registry, {}))
        self.assertIn('href="legislative-alerts.xml"', builder.page("legislativa"))

    def test_alert_window_and_stable_ids(self):
        registry = {"sources": [{"id": "test", "name": "Test", "url": "https://example.org/"}]}
        events = [{"id": "test", "at": f"2026-12-19T05:{minute:02}:00+00:00", "status": "changed"}
                  for minute in range(50)]
        previous = builder.radar_alerts(registry, {"history": events[:49]})
        current = builder.radar_alerts(registry, {"history": events})
        self.assertEqual(len(current), builder.ALERT_LIMIT)
        self.assertEqual(current[1:], previous[:-1])

    def test_registry_and_case_semantics(self):
        registry = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        sources = {source["id"] for source in registry["sources"]}
        self.assertEqual(len(sources), len(registry["sources"]))
        for case in registry["review_cases"]:
            self.assertIn(case["source"], sources)
            self.assertTrue(case["references"])
            self.assertIsNone(case["annual_impact_eur"])
            self.assertIsNone(case["deadline"])
        self.assertIn("návrh", registry["review_cases"][0]["status"])
        self.assertIn("Vyhlásený zákon", registry["review_cases"][1]["status"])

    def test_rendered_leads_and_cases(self):
        snapshot = json.loads((PORTAL / "data/legislative-snapshot.json").read_text())
        html = builder.legislative_radar()
        self.assertEqual(html.count("<li data-radar-lead "), len(snapshot["leads"]))
        self.assertIn("SOZA 2027", html)
        self.assertIn("406/2025", html)
        self.assertIn("Nevyčíslený", html)
        self.assertIn("Stav automatického zberu", html)
        self.assertNotIn("href=", builder.radar_link("javascript:alert(1)", "<unsafe>"))
        self.assertEqual(builder.radar_link("javascript:alert(1)", "<unsafe>"), "&lt;unsafe&gt;")

    def test_deterministic_publication(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            builder.build(output)
            expected = PORTAL / "public"
            files = {path.relative_to(output) for path in output.rglob("*") if path.is_file()}
            self.assertEqual(files, {path.relative_to(expected) for path in expected.rglob("*") if path.is_file()})
            for path in files:
                self.assertEqual((output / path).read_bytes(), (expected / path).read_bytes(), str(path))


if __name__ == "__main__":
    unittest.main()

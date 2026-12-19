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
        registry = {"sources": [{"id": "test", "name": "Zdroj & test", "url": "https://example.org/", "scope": "targeted"}]}
        item = {"title": "Novela zákona o sociálnych službách", "url": "https://example.org/novela", "categories": ["Sociálne služby"]}
        history = [
            {"id": "test", "at": "2026-12-19T05:15:00+00:00", "status": "baseline"},
            {"id": "test", "at": "2026-12-20T05:15:00+00:00", "status": "changed"},
            {"id": "test", "at": "2026-12-20T05:15:00+00:00", "status": "new_leads", "count": 20, "categories": ["Financie"]},
            {"id": "test", "at": "2026-12-21T05:15:00+00:00", "status": "error"},
            {"id": "test", "at": "2026-12-22T05:15:00+00:00", "status": "recovered"},
            {"id": "test", "at": "2026-12-23T05:15:00+00:00", "status": "new_candidates", "items": [item]},
            {"id": "test", "at": "2026-12-24T05:15:00+00:00", "status": "targeted_changed"},
        ]
        snapshot = {"history": history + [history[5]], "checked_at": history[-1]["at"]}
        alerts = builder.radar_alerts(registry, snapshot)
        self.assertEqual(len(alerts), 2)
        self.assertEqual(alerts[0]["kind"], "targeted_changed")
        self.assertEqual(builder.radar_alerts(registry, {"history": history[:5]}), [])
        feed = builder.alert_feed(registry, snapshot)
        self.assertEqual(feed, builder.alert_feed(registry, snapshot))
        items = ET.fromstring(feed).findall("./channel/item")
        self.assertEqual(len(items), 2)
        self.assertEqual(len({item.findtext("guid") for item in items}), 2)
        panel = builder.alert_panel(registry, snapshot)
        for alert, node in zip(alerts, items):
            self.assertEqual(node.findtext("title"), alert["title"])
            self.assertEqual(node.findtext("link"), builder.RADAR_URL + "#" + alert["id"])
            self.assertIn(f'id="{alert["id"]}"', panel)
            self.assertIn("+0000", node.findtext("pubDate"))
        self.assertIn("Zdroj &amp; test", panel)
        self.assertIn("nie overené právne povinnosti", builder.alert_feed(registry, {}).decode())
        self.assertIn("Zatiaľ nie sú", builder.alert_panel(registry, {}))
        self.assertIn('href="legislative-alerts.xml"', builder.page("legislativa"))

    def test_alert_window_and_stable_ids(self):
        registry = {"sources": [{"id": "test", "name": "Test", "url": "https://example.org/", "scope": "targeted"}]}
        events = [{"id": "test", "at": f"2026-12-19T05:{minute:02}:00+00:00", "status": "targeted_changed"}
                  for minute in range(50)]
        previous = builder.radar_alerts(registry, {"history": events[:49]})
        current = builder.radar_alerts(registry, {"history": events})
        self.assertEqual(len(current), builder.ALERT_LIMIT)
        self.assertEqual(current[1:], previous[:-1])

    def test_relevance_policy_and_historical_noise(self):
        src = {"scope": "discovery", "hosts": ["example.org"]}
        def classify(title):
            return builder.triage({"title": title, "url": "https://example.org/a", "categories": ["Financie"]}, src, "2026-12-20")[0]
        self.assertEqual(classify("Návrh rozpočtu kapitoly MF SR na roky 2027 - 2029"), "archive")
        self.assertEqual(classify("Zúčtovanie dotácií obciam za rok 2013"), "archive")
        self.assertEqual(classify("Usmernenie č. 2/2005-VO k verejnému obstarávaniu"), "archive")
        self.assertEqual(classify("Novela zákona o sociálnych službách"), "review")
        self.assertEqual(classify("Nové právne skutočnosti pre obce"), "high")
        self.assertEqual(classify("Metodické usmernenie pre účtovníctvo obcí 2026"), "high")
        self.assertEqual(classify("Zákon č. 583/2004 Z. z. o rozpočtových pravidlách územnej samosprávy"), "archive")
        self.assertEqual(classify("Nájomná zmluva na hrobové miesto"), "archive")

    def test_queue_dedup_never_claims_legal_status(self):
        registry = {"sources": [{"id": "test", "scope": "discovery"}]}
        row = dict(source="test", url="https://example.org/a?utm_source=x", title="Nové právne skutočnosti pre obce", categories=["Samospráva"], last_seen="2026-12-20", first_seen="2026-12-20")
        snapshot = {"checked_at": "2026-12-20", "leads": [row, dict(row, url="https://example.org/a#abc"), dict(row, url="https://example.org/b", title="Nájomná zmluva na hrobové miesto")]}
        queue = builder.working_queue(registry, snapshot)
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue[0]["priority"], "high")
        self.assertNotIn("deadline", queue[0])
        self.assertEqual(len(snapshot["leads"]), 3)

    def test_new_candidate_only_after_baseline_and_no_generic_alert(self):
        with tempfile.TemporaryDirectory() as temporary:
            registry, output = (Path(temporary) / name for name in ("registry.json", "snapshot.json"))
            registry.write_text(json.dumps({"sources": [{"id": "test", "url": "https://example.org/", "scope": "discovery"}], "topics": []}))
            def lead(title, url):
                return dict(title=title, url=url, categories=["Samospráva"], status="neoverený odkaz", deadline=None)
            a = lead("Nové právne skutočnosti pre obce", "https://example.org/a")
            b = lead("Novela zákona o sociálnych službách", "https://example.org/b")
            noise = lead("Nájomná zmluva na hrobové miesto", "https://example.org/noise")
            with patch.object(collector, "REGISTRY", registry), patch.object(collector, "OUTPUT", output):
                with patch.object(collector, "collect", return_value=("a", [a])):
                    collector.main()
                self.assertNotIn("new_candidates", [e["status"] for e in json.loads(output.read_text())["history"]])
                with patch.object(collector, "collect", return_value=("b", [a, b, noise])):
                    collector.main()
                events = [e for e in json.loads(output.read_text())["history"] if e["status"] == "new_candidates"]
                self.assertEqual(len(events), 1)
                self.assertEqual([x["url"] for x in events[0]["items"]], [b["url"]])
                with patch.object(collector, "collect", return_value=("b", [a, b, noise])):
                    collector.main()
                self.assertEqual(len([e for e in json.loads(output.read_text())["history"] if e["status"] == "new_candidates"]), 1)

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
        registry = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        self.assertEqual(html.count("<li data-radar-lead "), len(builder.working_queue(registry, snapshot)))
        self.assertIn("surovom dátovom archíve", html)
        self.assertNotIn("Nájomná zmluva na hrobové miesto", html)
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

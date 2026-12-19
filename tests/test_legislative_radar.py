"""Offline regression checks for the legislative radar; no live requests."""
import importlib.util
import json
import tempfile
import unittest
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
                self.assertEqual(failed["history"], baseline["history"])
                with patch.object(collector, "collect", return_value=("b", [lead])):
                    self.assertEqual(collector.main(), 0)
                recovered = json.loads(output.read_text())
                self.assertEqual(recovered["sources"][0]["status"], "changed")
                self.assertEqual(recovered["leads"][0]["first_seen"], baseline["leads"][0]["first_seen"])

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

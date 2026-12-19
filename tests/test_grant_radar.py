"""Offline behavior and evidence boundaries of grant discovery."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("collect_grants", ROOT / "portal/collect_grants.py")
grants = importlib.util.module_from_spec(spec)
spec.loader.exec_module(grants)
REG = json.loads((ROOT / "portal/data/grant-sources.json").read_text())
SRC = next(s for s in REG["sources"] if s["id"] == "enviro")
REGISTRY = dict(REG, sources=[SRC])
A = '<main><a href="/klima/?utm_source=test">Výzva – klimatická infraštruktúra</a><a href="/klima/#fragment">Výzva – klimatická infraštruktúra</a><a href="https://evil.example/klima">Výzva podvod</a><nav><a href="/menu">Výzva menu</a></nav></main>'
B = '<main><a href="/odpad/">Podpora odpadového hospodárstva</a></main>'


class GrantTests(unittest.TestCase):
    def test_extract_and_deduplicate(self):
        rows = grants.discover(A, SRC, REG["topics"])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["url"], "https://envirofond.sk/klima/")
        self.assertIn("Životné prostredie", rows[0]["topics"])
        self.assertNotIn("status", rows[0])
        self.assertNotIn("deadline", rows[0])

    def test_history_and_source_failure(self):
        one = grants.update(REGISTRY, {}, "2026-12-20", lambda _: A)
        self.assertEqual(one["sources"][0]["status"], "baseline")
        two = grants.update(REGISTRY, one, "2026-12-21", lambda _: A)
        self.assertEqual(two["sources"][0]["status"], "unchanged")
        self.assertEqual(two["leads"][0]["first_seen"], "2026-12-20")
        three = grants.update(REGISTRY, two, "2026-12-22", lambda _: B)
        self.assertEqual(three["sources"][0]["status"], "changed")
        self.assertEqual(len(three["leads"]), 2)
        self.assertFalse(three["leads"][0]["present"])
        four = grants.update(REGISTRY, three, "2026-12-23", lambda _: "<html>unavailable</html>")
        self.assertEqual(four["sources"][0]["status"], "error")
        self.assertEqual(four["sources"][0]["last_success"], "2026-12-22")
        self.assertEqual(four["leads"], three["leads"])

    def test_reviewed_evidence_and_links(self):
        data = json.loads((ROOT / "portal/data/grant-reviewed.json").read_text())
        self.assertEqual(len(data["entries"]), len({r["id"] for r in data["entries"]}))
        self.assertTrue(all(r["source"] in {s["id"] for s in REG["sources"]} for r in data["entries"]))
        self.assertTrue(all(r["url"].startswith("https://") for r in data["entries"]))
        self.assertTrue(any(r["status"] == "planned" and r["deadline"] is None for r in data["entries"]))
        self.assertTrue(any(r["status"] == "open" and r["deadline"] == "2027-01-11" for r in data["entries"]))

    def test_program_rejects_navigation(self):
        source = REG["sources"][0]
        rows = grants.discover('<a href="/vyzvy/harmonogram/">Harmonogram výziev</a><a href="https://portal.itms21.sk/vyhlasena-vyzva/?id=123">Výzva doprava</a>', source, REG["topics"])
        self.assertEqual(len(rows), 1)
        self.assertIn("id=123", rows[0]["url"])


if __name__ == "__main__":
    unittest.main()

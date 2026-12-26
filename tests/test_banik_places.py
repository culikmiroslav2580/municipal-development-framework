"""Acceptance and uncertainty regressions for the local directory."""
import sys
import unittest
from datetime import date, time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from banik import answer
from banik_places import load_catalog, schedule, intervals


class PlacesTests(unittest.TestCase):
    def result(self, query, **kwargs):
        return answer(query, **kwargs)

    def test_seed(self):
        self.assertEqual(len(load_catalog()), 16)

    def test_pizza(self):
        r = self.result("Mám chuť na pizzu")
        self.assertEqual(r["status"], "directory_matches")
        self.assertEqual(r["details"]["places"][0]["id"], "spica")
        self.assertFalse(r["live_data_verified"])

    def test_groceries(self):
        r = self.result("Kde kúpim chlieb?")
        self.assertEqual(len(r["details"]["places"]), 6)
        self.assertTrue(all(not p["stock_verified"] for p in r["details"]["places"]))

    def test_named_branch(self):
        r = self.result("Dokedy je otvorený COOP Okružná?", day=date(2026, 12, 23))
        self.assertEqual([p["id"] for p in r["details"]["places"]], ["coop_okruzna"])

    def test_ambiguous(self):
        r = self.result("Dokedy je otvorený COOP?")
        self.assertEqual(r["status"], "ambiguous_place")
        self.assertEqual(len(r["details"]["places"]), 4)

    def test_kaufland_exception(self):
        for day, expected in ((24, [["07:00", "11:00"]]), (25, []), (26, [])):
            with self.subTest(day=day):
                r = self.result("Dokedy je otvorený Kaufland?", day=date(2026, 12, day))
                h = r["details"]["places"][0]["hours"]
                self.assertEqual(h["status"], "published_exception")
                self.assertEqual(h["intervals"], expected)

    def test_boundary(self):
        r = self.result("Dokedy je otvorený Kaufland?", day=date(2026, 12, 24), after=time(11))
        self.assertFalse(r["details"]["places"][0]["hours"]["scheduled_at"])

    def test_special_unknown(self):
        r = self.result("Dokedy je otvorený COOP SNP?", day=date(2026, 12, 24))
        self.assertEqual(r["details"]["places"][0]["hours"]["status"], "special_hours_unverified")

    def test_expired(self):
        r = self.result("Dokedy je otvorený Kaufland?", day=date(2027, 2, 1))
        self.assertEqual(r["details"]["places"][0]["hours"]["status"], "outside_verified_period")

    def test_pharmacy_temp_hours(self):
        r = self.result("Dokedy je otvorený Dr Max námestie?", day=date(2026, 12, 23))
        self.assertEqual(r["details"]["places"][0]["hours"]["intervals"], [["07:00", "15:30"]])
        r = self.result("Dokedy je otvorený Dr Max námestie?", day=date(2027, 1, 2))
        self.assertEqual(r["details"]["places"][0]["hours"]["status"], "outside_verified_period")

    def test_pharmacy_product_route(self):
        r = self.result("Kde kúpim lieky?")
        self.assertEqual(r["intent"], "services")
        self.assertEqual(len(r["details"]["places"]), 4)

    def test_kitchen_separate(self):
        r = self.result("Kde si dám kávu?", day=date(2026, 12, 27), after=time(18))
        p = r["details"]["places"][0]
        self.assertTrue(p["hours"]["scheduled_at"])
        self.assertFalse(p["kitchen_hours"]["scheduled_at"])

    def test_location_guard(self):
        r = self.result("Kde kúpim chlieb v Novej Lehote?")
        self.assertEqual(r["details"]["status"], "locality_not_covered")
        self.assertEqual(r["details"]["places"], [])

    def test_unknown_item_and_explicit_place(self):
        self.assertEqual(self.result("Kde kúpim telefón?")["status"], "live_required")
        self.assertEqual(self.result("Kde kúpim chlieb?", place="Neznáma predajňa")["details"]["status"], "no_verified_match")

    def test_url(self):
        p = self.result("Kde kúpim chlieb?")["details"]["places"][0]
        self.assertIn("Handlová", parse_qs(urlparse(p["map_url"]).query)["query"][0])
        self.assertTrue(p["source_url"].startswith("https://"))

    def test_no_date_inference(self):
        r = self.result("Je teraz otvorený Kaufland?")
        self.assertIsNone(r["details"]["places"][0]["hours"]["scheduled_at"])

    def test_validation(self):
        with self.assertRaises(ValueError):
            intervals([["09:00", "08:00"]])
        with self.assertRaises(ValueError):
            intervals([["08:00", "12:00"], ["11:00", "15:00"]])


if __name__ == "__main__":
    unittest.main()

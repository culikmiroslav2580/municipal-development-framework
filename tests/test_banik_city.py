"""BANÍK 2A: reproducible checks for schedule gates, city services, RSS."""
import sys
import unittest
from datetime import date, time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from banik import answer, route  # noqa: E402
from banik_city import departures, load_mhd, office  # noqa: E402
from banik_notices import parse  # noqa: E402
from banik_mhd_check import audit, INDEX  # noqa: E402

D = date.fromisoformat


class CityTests(unittest.TestCase):
    def test_service_routes(self):
        for question, intent in [
            ("Kde prihlásiť psa?", "dog_tax"), ("Kde zaplatím daň z nehnuteľnosti?", "local_tax"),
            ("Kde žiadať mestský byt?", "housing"), ("Kde overiť podpis?", "signatures"),
            ("Kde je sociálne oddelenie?", "social"), ("Zápis do školy", "schools"),
            ("Nesvieti lampa", "lighting"),
        ]:
            with self.subTest(question=question):
                self.assertEqual(route(question), intent)
                self.assertTrue(answer(question)["sources"])

    def test_office_closure(self):
        r = answer("Je mestský úrad otvorený?", day=D("2026-12-23"))
        self.assertEqual(r["status"], "published_schedule")
        self.assertIsNone(r["details"]["hours"])
        self.assertFalse(r["live_data_verified"])
        self.assertIsNone(office(D("2027-01-05"))["hours"])

    def test_silvester(self):
        record = office(D("2026-12-31"))
        self.assertEqual(record["hours"], ["07:00", "12:00"])
        self.assertEqual(record["cash_counter_closes"], "11:30")

    def test_regular_pattern_not_current(self):
        r = answer("Kedy je otvorený mestský úrad?", day=D("2027-01-08"))
        self.assertEqual(r["status"], "published_regular_pattern")
        self.assertFalse(r["live_data_verified"])
        self.assertEqual(r["details"]["hours"], ["07:00", "14:00"])

    def test_department_not_generic(self):
        r = answer("Kedy je otvorená matrika na mestskom úrade?", day=D("2026-12-31"))
        self.assertEqual(r["status"], "live_required")

    def test_all_timetable_columns(self):
        data = load_mhd()
        self.assertEqual(len(data["routes"]), 6)
        self.assertEqual(sum(len(r["trips"]) for r in data["routes"]), 72)
        self.assertEqual(sum(len(r["stops"]) for r in data["routes"]), 124)

    def test_lehota_and_school_exception(self):
        r = departures("centrum", "Nová Lehota, dedina", D("2026-12-23"), time(8))
        self.assertEqual(r["departures"][0]["departure"], "09:32")
        self.assertEqual(r["departures"][0]["arrival"], "09:46")
        self.assertNotIn("14:07", [v["departure"] for v in r["departures"]])

    def test_return_lehota(self):
        r = departures("Nová Lehota, dedina", "centrum", D("2026-12-23"), time(6))
        self.assertEqual(r["departures"][0]["departure"], "06:30")
        self.assertEqual(r["departures"][0]["arrival"], "06:45")

    def test_morovno(self):
        r = departures("centrum", "Morovno, Jednota", D("2026-12-23"), time(8))
        self.assertEqual(r["departures"][0]["departure"], "09:35")
        self.assertEqual(r["departures"][0]["arrival"], "09:49")

    def test_city(self):
        r = departures("centrum", "Nemocnica", D("2026-12-23"), time(8))
        self.assertTrue(any(x["line"] == 1 and x["departure"] == "08:07"
                            and x["arrival"] == "08:09" for x in r["departures"]))

    def test_christmas_and_silvester(self):
        self.assertEqual(departures("centrum", "Nová Lehota, dedina", D("2026-12-24"),
                                    time(0))["status"], "no_direct_match")
        self.assertEqual(departures("centrum", "Nová Lehota, dedina", D("2026-12-31"),
                                    time(18))["status"], "no_direct_match")

    def test_expiry_and_ambiguity(self):
        self.assertEqual(departures("centrum", "Nová Lehota, dedina", D("2027-01-01"),
                                    time(0))["status"], "outside_verified_period")
        self.assertEqual(departures("centrum", "Nová Lehota", D("2026-12-23"),
                                    time(0))["status"], "unknown_stop")
        self.assertEqual(departures("centrum", "centrum", D("2026-12-23"),
                                    time(0))["status"], "clarification_required")

    def test_waste_no_street_claim(self):
        r = answer("Kedy vyvážajú odpad v Morovne?", day=D("2027-01-15"))
        self.assertEqual(r["details"]["interval_days"], 14)
        self.assertIn("nie je overený", r["message"])
        self.assertFalse(r["live_data_verified"])

    def test_rss_filter_and_safe_links(self):
        def item(title, url):
            return f"<item><title>{title}</title><link>{url}</link><pubDate>Thu, 17 Dec 2026 10:49:00 +0100</pubDate></item>"
        good = item("Otváracie hodiny mestského úradu", "https://www.handlova.sk/novinka/123/n")
        private = item("Oznam o uložení zásielky – odstávka", "https://www.handlova.sk/novinka/456/n")
        bad = item("Odstávka vody", "https://evil.example/novinka/1/n")
        data = ("<rss><channel>" + good + good + private + bad + "</channel></rss>").encode()
        self.assertEqual(len(parse(data)), 1)
        with self.assertRaises(ValueError):
            parse(b'<!DOCTYPE rss [<!ENTITY x "a">]><rss/>')

    def test_mhd_update_audit(self):
        def fake(url):
            if url == INDEX:
                return b'<a href="/data/page/handlova.sk/18546/new-2027.pdf">new</a><a href="https://evil.example/x.pdf">bad</a>'
            return b"%PDF- changed"
        report = audit(D("2027-01-01"), get=fake)
        self.assertTrue(report["expired"])
        self.assertTrue(report["review_required"])
        self.assertEqual(len(report["unreviewed_candidates"]), 1)
        self.assertTrue(all(d["status"] == "changed_review_required" for d in report["documents"]))

    def test_rss_failure(self):
        with patch("banik_notices.fetch", side_effect=OSError("timeout")):
            r = answer("Aké sú oznamy mesta?", live_notices=True)
        self.assertEqual(r["status"], "live_required")
        self.assertFalse(r["live_data_verified"])


if __name__ == "__main__":
    unittest.main()

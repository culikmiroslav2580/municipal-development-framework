"""BANÍK 2B – real timetable regression and fail-closed routing."""
import sys
import unittest
from datetime import date, time
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from banik import answer, route  # noqa: E402
from banik_gtfs import import_gtfs, metadata, seconds  # noqa: E402
from banik_transport import cp_link, rail_plan, resolve, service_active, snapshot  # noqa: E402

D = date.fromisoformat
T = time.fromisoformat


class RegionalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = snapshot()

    def test_source_and_snapshot(self):
        d = self.data
        self.assertEqual(d["source"]["license"], "CC-BY-1.0")
        self.assertEqual(d["source"]["version"], "20261218")
        self.assertEqual(len(d["trips"]), 240)
        self.assertEqual(sum(len(x[3]) for x in d["trips"]), 4584)
        self.assertEqual(d["counts"]["trips"], 2459)
        self.assertEqual(len(d["hub_ids"]), 4)

    def test_direct_rail(self):
        r = rail_plan("Handlová", "Prievidza", D("2027-01-14"), T("08:00"))
        j = r["journeys"][0]
        self.assertEqual(j["departure"], "2027-01-14T09:59")
        self.assertEqual(j["arrival"], "2027-01-14T10:32")
        self.assertEqual(j["transfers"], 0)
        self.assertFalse(r["realtime"])

    def test_transfer_real(self):
        r = rail_plan("Handlová", "Bratislava hlavná stanica", D("2027-01-14"), T("08:00"))
        j = r["journeys"][0]
        self.assertEqual(j["transfers"], 1)
        self.assertEqual(j["legs"][0]["destination"], "Vrútky")
        self.assertEqual(j["legs"][1]["origin"], "Vrútky")
        self.assertEqual(j["arrival"], "2027-01-14T14:18")

    def test_arrive_by(self):
        r = rail_plan("Handlová", "Prievidza", D("2027-01-14"), T("11:00"), arrive_by=True)
        self.assertTrue(r["journeys"])
        self.assertTrue(all(j["arrival"] <= "2027-01-14T11:00" for j in r["journeys"]))
        self.assertEqual(r["journeys"][0]["departure"], "2027-01-14T09:59")

    def test_expiry(self):
        for day in ("2026-12-12", "2027-12-12"):
            self.assertEqual(rail_plan("Handlová", "Prievidza", D(day), T("08:00"))["status"],
                             "outside_verified_period")

    def test_no_guessing_station(self):
        r = rail_plan("Handlová", "Horná", D("2027-01-14"), T("08:00"))
        self.assertEqual(r["status"], "unknown_or_ambiguous_stop")
        self.assertTrue(r["destination_suggestions"])
        self.assertFalse(r["journeys"])

    def test_aliases(self):
        self.assertEqual(resolve(self.data["stations"], "Handlova zeleznicna stanica")[0], "5617315")
        self.assertIsNone(resolve(self.data["stations"], "Neexistujúca stanica")[0])

    def test_calendar_exceptions_win(self):
        d = {"valid_from": "2026-12-13", "valid_until": "2027-12-11",
             "calendars": {"s": ["2026-12-13", "2027-12-11", "1111100"]},
             "exceptions": {"s": {"2026-12-25": 2, "2026-12-26": 1}}}
        self.assertFalse(service_active(d, "s", D("2026-12-25")))
        self.assertTrue(service_active(d, "s", D("2026-12-26")))
        self.assertTrue(service_active(d, "s", D("2026-12-23")))
        self.assertFalse(service_active(d, "s", D("2027-12-12")))

    def test_midnight_and_minimum_transfer(self):
        d = {"source": self.data["source"], "valid_from": "2026-12-13",
             "valid_until": "2027-12-11", "stations": {"a": "A", "b": "B", "c": "C"},
             "calendars": {"s": ["2026-12-13", "2027-12-11", "1111111"]},
             "exceptions": {},
             "trips": [
                 ["1", "Os 1", "s", [["a", seconds("24:05:00"), seconds("24:05:00"), 1, 1],
                                      ["b", seconds("24:20:00"), seconds("24:20:00"), 1, 1]]],
                 ["2", "Os 2", "s", [["b", seconds("24:25:00"), seconds("24:25:00"), 1, 1],
                                      ["c", seconds("24:40:00"), seconds("24:40:00"), 1, 1]]],
                 ["3", "Os 3", "s", [["b", seconds("24:35:00"), seconds("24:35:00"), 1, 1],
                                      ["c", seconds("24:50:00"), seconds("24:50:00"), 1, 1]]]]}
        r = rail_plan("A", "C", D("2026-12-23"), T("00:00"), data=d)
        self.assertEqual(r["journeys"][0]["departure"], "2026-12-23T00:05")
        self.assertEqual(r["journeys"][0]["legs"][1]["trip_id"], "3")
        self.assertEqual(r["journeys"][0]["legs"][0]["service_date"], "2026-12-22")

    def test_no_unapproved_bus_import(self):
        with self.assertRaisesRegex(ValueError, "rights"):
            import_gtfs("missing.zip", metadata()["bus"])

    def test_integrity(self):
        with Path(__file__).open("rb") as file:
            self.assertTrue(file.read())
        with self.assertRaisesRegex(ValueError, "digest"):
            import_gtfs(__file__, metadata()["rail"])

    def test_cp_safe_prefill(self):
        url = cp_link("bus", "Handlová", "Žiar nad Hronom", D("2027-01-14"), T("11:00"), arrive_by=True)
        p = urlparse(url)
        self.assertEqual(p.netloc, "cp.sk")
        self.assertEqual(p.path, "/bus/spojenie/")
        q = parse_qs(p.query)
        self.assertEqual(q["t"], ["Žiar nad Hronom"])
        self.assertEqual(q["date"], ["14.1.2027"])
        self.assertEqual(q["byarr"], ["true"])
        self.assertNotIn("submit", q)

    def test_cp_no_url_injection(self):
        q = parse_qs(urlparse(cp_link("bus", "A&submit=true", "B", D("2027-01-14"), T("08:00"))).query)
        self.assertNotIn("submit", q)
        self.assertEqual(q["f"], ["A&submit=true"])

    def test_bus_no_fabricated_departure(self):
        r = answer("Kedy ide autobus do Žiaru nad Hronom?", day=D("2027-01-14"), after=T("08:00"),
                   origin="Handlová", destination="Žiar nad Hronom")
        self.assertEqual(r["status"], "external_planner")
        self.assertFalse(r["details"]["journeys"])
        self.assertFalse(r["live_data_verified"])

    def test_mixed_mode_coverage(self):
        self.assertEqual(route("Ako sa dostanem MHD a vlakom?"), "trip")
        r = answer("Ako sa dostanem z Handlovej do Prievidze?", day=D("2027-01-14"),
                   after=T("08:00"), origin="Handlová", destination="Prievidza")
        self.assertIn("len vlaky", r["details"]["scope_note"])
        self.assertIn("/vlakbusmhd/", r["details"]["links"]["planner"])

    def test_incomplete_preserves_contract(self):
        r = answer("Kedy ide vlak?")
        self.assertEqual(r["status"], "live_required")
        self.assertFalse(r["live_data_verified"])

    def test_rail_integration(self):
        r = answer("Kedy ide vlak?", day=D("2027-01-14"), after=T("08:00"),
                   origin="Handlová", destination="Prievidza")
        self.assertEqual(r["status"], "published_timetable")
        self.assertEqual(r["data_as_of"], "2026-12-18")
        self.assertFalse(r["live_data_verified"])

    def test_mhd_arrive_by_never_wrong_direction(self):
        r = answer("Kedy ide MHD?", day=D("2026-12-23"), after=T("09:00"),
                   origin="centrum", destination="Nová Lehota, dedina", arrive_by=True)
        self.assertEqual(r["status"], "external_planner")


if __name__ == "__main__":
    unittest.main()

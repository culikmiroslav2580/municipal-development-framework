"""Baník phase 1 offline source-planning acceptance."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from banik import answer, load_catalog, route  # noqa: E402


class BanikTests(unittest.TestCase):
    def test_examples(self):
        cases = {
            "Kde je mestský úrad?": "office",
            "Do kedy je otvorený mestský úrad?": "office_hours",
            "Kde vybavím trvalý pobyt?": "residence",
            "Kde dostanem rodný list?": "registry",
            "Kde vybavím občiansky preukaz?": "state_documents",
            "Kde vybavím žiadosť online cez DCOM?": "online_services",
            "Kedy vyvážajú odpad v Morovne?": "waste",
            "Kedy ide MHD do Novej Lehoty?": "mhd",
            "Kedy ide autobus do Morovna?": "mhd",
            "Kedy ide autobus do Žiaru nad Hronom?": "bus",
            "Aký vlak ide z Handlovej do Prievidze?": "rail",
            "Ako sa dostanem z Handlovej do Prahy?": "trip",
            "Mám chuť na pizzu, kam ísť?": "food",
            "Kde kúpim nové topánky?": "shops",
            "Kde je otvorená lekáreň?": "services",
            "Dokedy je dnes otvorený Lidl?": "business_hours",
            "Aké podujatia sú dnes večer?": "events",
            "Je odstávka vody?": "notices",
            "Koľko mesto minulo na MHD?": "finance",
            "Kde nájdem územný plán?": "municipal_analysis",
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                self.assertEqual(route(query), expected)

    def test_static_citation(self):
        response = answer("Kde je mestský úrad?")
        self.assertEqual(response["status"], "verified_static")
        self.assertIn("Námestí baníkov 7", response["message"])
        self.assertEqual(response["sources"][0]["id"], "city_contact")
        self.assertIsNotNone(response["data_as_of"])

    def test_live_requires_verified_data(self):
        for question in ("Kedy ide MHD?", "Dokedy je otvorený Lidl?",
                         "Kde sa najesť?", "Kde kúpim telefón?",
                         "Kedy je otvorená matrika?", "Kedy ide vlak?"):
            with self.subTest(question=question):
                response = answer(question)
                self.assertEqual(response["status"], "live_required")
                self.assertFalse(response["live_data_verified"])
                self.assertIsNone(response["data_as_of"])
                self.assertTrue(response["sources"])

    def test_state_documents_not_municipal_office(self):
        response = answer("Kde vybavím občiansky preukaz?")
        self.assertEqual(response["intent"], "state_documents")
        self.assertNotIn("city_contact", [s["id"] for s in response["sources"]])

    def test_finance_does_not_invent_sum(self):
        response = answer("Koľko mesto minulo na MHD?")
        self.assertEqual(response["backend"], "private_sql")
        self.assertEqual(response["status"], "private_data_review_required")
        self.assertIsNone(response["data_as_of"])

    def test_unknown_and_urgent(self):
        self.assertEqual(answer("Ahoj")["status"], "clarification_required")
        self.assertEqual(answer("Mám infarkt")["status"], "urgent_redirect")

    def test_input_bounds(self):
        for question in (" ", "x" * 1001, None):
            with self.assertRaises(ValueError):
                answer(question)

    def test_catalog_validation(self):
        catalog = load_catalog()
        self.assertEqual(catalog["areas"], ["Handlová", "Nová Lehota", "Morovno"])
        self.assertEqual(len({s["id"] for s in catalog["sources"]}), len(catalog["sources"]))
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "bad.json"
            catalog["sources"].append(catalog["sources"][0])
            p.write_text(json.dumps(catalog))
            with self.assertRaises(ValueError):
                load_catalog(p)


if __name__ == "__main__":
    unittest.main()

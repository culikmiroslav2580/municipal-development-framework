"""BANÍK 5: deterministic dialogue, directory, source freshness and preview gates."""
import importlib.util
import json
import os
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
from banik_chat import chat
import banik_notices
from banik_places import load_catalog
spec = importlib.util.spec_from_file_location("banik_phase5_preview", ROOT/"portal/api/banik.py")
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)
from banik_runtime.tools import banik_notices as preview_notices
NOW = datetime(2026, 12, 23, 10, 30, tzinfo=ZoneInfo("Europe/Bratislava"))
HEADER = {"Host":"test.vercel.app","Origin":"https://test.vercel.app","Content-Type":"application/json"}

def ask(q, context=None, **kw):
    return chat({"question":q,"context":context or {},**kw}, reference=NOW)

class Phase5(unittest.TestCase):
    def test_fragment_dialogue(self):
        c = {}
        for q in ["Kedy ide vlak?", "Z Handlovej", "Do Prievidze", "Zajtra", "O 8"]:
            r=ask(q,c); c=r["context"]
        self.assertEqual(r["answer"]["status"],"published_timetable")
        self.assertEqual(r["interpreted"],{"origin":"Handlová","destination":"Prievidza","day":"2026-12-24","after":"08:00","arrive_by":False})

    def test_combined_date_time_followup(self):
        r=ask("Kedy ide vlak z Handlovej do Prievidze?")
        r=ask("Zajtra o 8:00",r["context"])
        self.assertEqual(r["answer"]["status"],"published_timetable")
        self.assertEqual(r["interpreted"]["day"],"2026-12-24")
        self.assertEqual(r["interpreted"]["after"],"08:00")

    def test_short_route(self):
        r=ask("Vlak Handlová – Prievidza 14.1.2027 o 8")
        self.assertEqual(r["answer"]["status"],"published_timetable")

    def test_mhd_named_stops_without_guessing_district(self):
        r=ask("MHD z centra do Novej Lehoty dedina dnes o 10")
        self.assertIn(r["answer"]["status"],{"published_timetable","no_direct_match"})
        self.assertIn("dedina",r["interpreted"]["destination"].lower())
        r=ask("MHD z centra do Novej Lehoty dnes o 10")
        self.assertNotIn("destination",r["interpreted"])
        self.assertIn("origin",r["interpreted"])

    def test_new_mode_does_not_inherit(self):
        r=ask("Vlak Handlová – Prievidza 14.1.2027 o 8")
        r=ask("Kedy ide autobus?",r["context"])
        self.assertEqual(r["interpreted"],{})

    def test_food_followup(self):
        r=ask("Mám chuť na pizzu zajtra")
        r=ask("A čo kebab?",r["context"])
        self.assertEqual(r["interpreted"]["day"],"2026-12-24")
        self.assertEqual([p["id"] for p in r["answer"]["details"]["places"]],["doner"])

    def test_open_now_is_schedule(self):
        r=ask("Kde sa najem?")
        r=ask("A ktoré sú otvorené teraz?",r["context"])
        self.assertEqual(r["interpreted"]["after"],"10:30")
        p=r["answer"]["details"]["places"]
        self.assertTrue(p[0]["hours"]["scheduled_at"])
        self.assertFalse(r["answer"]["live_data_verified"])
        self.assertTrue(any(x["hours"]["scheduled_at"] is None for x in p))

    def test_district_guard(self):
        r=ask("Kde si dám kebab v Morovne?")
        self.assertEqual(r["answer"]["details"]["status"],"locality_not_covered")

    def test_new_categories(self):
        for question,expect in [("Kde kúpim šampón?","teta"),("Kde podám balík?","posta"),("Mám chuť na burger","doner"),("Kde je Barbora?","barbora")]:
            with self.subTest(question=question):
                r=ask(question)
                self.assertIn(expect,[p["id"] for p in r["answer"]["details"]["places"]])

    def test_unknown_hours_and_holiday(self):
        self.assertEqual(ask("Dokedy je otvorená Billa dnes?")["answer"]["details"]["places"][0]["hours"]["status"],"hours_unverified")
        self.assertEqual(ask("Dokedy je otvorený Doner zajtra?")["answer"]["details"]["places"][0]["hours"]["status"],"special_hours_unverified")
        self.assertTrue(all(p["source_url"].startswith("https://") for p in load_catalog()))

    def test_greet_and_missing_parameters(self):
        self.assertIn("Ahoj",ask("Ahoj!")["answer"]["message"])
        self.assertIn("Zajtra",ask("Kedy ide vlak?")["answer"]["suggestions"])

    def test_private_context_not_inherited(self):
        r=ask("A zajtra?",{"anchor":"Koľko mesto zaplatilo za cesty?","filters":{"day":"2026-12-23"}})
        self.assertNotEqual(r["answer"]["intent"],"finance")

    def test_rss_preview_mock(self):
        fixture={"checked_at":"2026-12-23T09:00:00+00:00","source":preview_notices.URL,"items":[]}
        with patch.dict(os.environ,{"VERCEL_ENV":"preview"}), patch.object(preview_notices,"fetch",return_value=fixture) as fetch:
            status,r=preview.dispatch("POST",HEADER,json.dumps({"question":"Aké sú oznamy mesta?"}).encode())
            self.assertEqual(status,200)
            self.assertEqual(r["answer"]["status"],"live_feed_titles")
            fetch.assert_called_once_with()
            preview.dispatch("POST",HEADER,json.dumps({"question":"Kde kúpim chlieb?"}).encode())
            fetch.assert_called_once_with()

    def test_feed_unavailable(self):
        with patch.dict(os.environ,{"VERCEL_ENV":"preview"}), patch.object(preview_notices,"fetch",side_effect=OSError("timeout")):
            status,r=preview.dispatch("POST",HEADER,json.dumps({"question":"Aké sú oznamy mesta?"}).encode())
            self.assertEqual(status,200)
            self.assertFalse(r["answer"]["live_data_verified"])
            self.assertIn("nedostupný",r["answer"]["message"])

    def test_feed_cache_no_stale_success(self):
        with patch.object(banik_notices,"_cache",None), patch.object(banik_notices,"_cache_at",0), patch.object(banik_notices,"_read_feed",return_value={"items":[]}) as download:
            self.assertEqual(banik_notices.fetch(),{"items":[]})
            banik_notices.fetch()
            download.assert_called_once_with()
            with patch.object(banik_notices,"_cache_at",-100000), patch.object(banik_notices,"_read_feed",side_effect=OSError):
                with self.assertRaises(OSError): banik_notices.fetch()

    def test_model_preview_off_and_explicit_gate(self):
        env={"VERCEL_ENV":"preview","BANIK_OPENAI_ENABLED":"1","BANIK_OPENAI_MODEL":"test","OPENAI_API_KEY":"fake","BANIK_PREVIEW_MODEL_ENABLED":"0"}
        with patch.dict(os.environ,env,clear=True):
            self.assertIsNone(preview.preview_planner())
            with patch.dict(os.environ,{"BANIK_PREVIEW_MODEL_ENABLED":"1"}):
                p=preview.preview_planner()
                self.assertEqual(p.timeout,5)
                with patch.object(p,"plan",return_value={}) as callback:
                    preview.dispatch("POST",HEADER,json.dumps({"question":"Mám chuť na kebab"}).encode())
                    callback.assert_not_called()
                    preview.dispatch("POST",HEADER,json.dumps({"question":"Mám chuť na kebab","use_model":True}).encode())
                    callback.assert_called_once()
            with patch.dict(os.environ,{"VERCEL_ENV":"production","BANIK_PREVIEW_MODEL_ENABLED":"1"}):
                self.assertIsNone(preview.preview_planner())
                self.assertEqual(preview.dispatch("GET",{})[0],503)
        preview._planner.cache_clear()

if __name__=="__main__":
    unittest.main()

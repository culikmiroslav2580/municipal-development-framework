"""Public chat contract, privacy gates, parameter extraction and mocked model."""
import json
import sys
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from banik_chat import ModelPlanner, chat, MAX_MODEL_CALLS  # noqa: E402

NOW = datetime(2026, 12, 23, 10, 30, tzinfo=ZoneInfo("Europe/Bratislava"))


def perform(question, **kwargs):
    return chat({"question": question, **kwargs}, reference=NOW)


def model_reply(**overrides):
    fields = dict.fromkeys(["day","after","origin","destination","place","need","locality"])
    fields.update(overrides)
    return {"status":"completed","output":[{"type":"message","content":[
        {"type":"output_text","text":json.dumps(fields)}]}]}


class ChatTests(unittest.TestCase):
    def test_calendar_and_scheduled_train(self):
        r = perform("Kedy ide vlak z Handlovej do Prievidze 14.1.2027 o 8:00?")
        self.assertEqual(r["answer"]["status"], "published_timetable")
        self.assertEqual(r["interpreted"]["day"], "2027-01-14")
        self.assertEqual(r["interpreted"]["origin"], "Handlová")
        self.assertTrue(r["answer"]["details"]["journeys"])

    def test_relative_date(self):
        r = perform("Dokedy je otvorený Kaufland zajtra?")
        self.assertEqual(r["answer"]["details"]["places"][0]["hours"]["intervals"], [["07:00","11:00"]])

    def test_follow_up_context(self):
        r = perform("Dokedy je otvorený Kaufland zajtra?")
        next_ = perform("A pozajtra?", context=r["context"])
        self.assertEqual(next_["interpreted"]["day"], "2026-12-25")
        self.assertEqual(next_["answer"]["details"]["places"][0]["hours"]["intervals"], [])

    def test_new_question_does_not_inherit_filters(self):
        r = perform("Dokedy je otvorený Kaufland zajtra?")
        next_ = perform("Kde kúpim chlieb?", context=r["context"])
        self.assertEqual(next_["interpreted"], {})
        self.assertEqual(len(next_["answer"]["details"]["places"]), 6)

    def test_now_is_local_not_live(self):
        r = perform("Je teraz otvorený Kaufland?")
        self.assertEqual(r["interpreted"]["after"], "10:30")
        self.assertFalse(r["answer"]["live_data_verified"])

    def test_ambiguous_needs_input(self):
        r = perform("Kedy ide vlak?")
        self.assertIn("Doplň", r["answer"]["message"])
        self.assertNotIn("details", r["answer"])

    def test_explicit_filters_for_transit(self):
        r = perform("Kedy ide vlak?", filters={"origin":"Handlová","destination":"Prievidza",
                                              "day":"2027-01-14","after":"11:00","arrive_by":True})
        self.assertEqual(r["answer"]["status"], "published_timetable")
        self.assertTrue(r["interpreted"]["arrive_by"])

    def test_date_range_not_silently_inferred(self):
        r = perform("Kedy ide vlak 14.1.2027 alebo 15.1.2027?")
        self.assertNotIn("day", r["interpreted"])

    def test_no_private_path_or_history_injection(self):
        for data in ({"question":"Faktúry", "private_db":"/private.sqlite"},
                     {"question":"Faktúry", "filters":{"private_db":"x"}},
                     {"question":"A zajtra?", "context":{"anchor":"Faktúry", "filters":{}}},
                     {"question":"Kde kúpim chlieb?", "filters":{"after":"08:00+02:00"}}):
            if "context" in data:
                r = chat(data, reference=NOW)
                self.assertNotEqual(r["answer"]["status"], "private_snapshot_aggregate")
            else:
                with self.assertRaises(ValueError):
                    chat(data, reference=NOW)

    def test_finance_and_urgent_do_not_call_model(self):
        planner = ModelPlanner(key="test", model="test", transport=lambda _: self.fail("model called"))
        for question in ("Koľko mesto minulo na MHD?", "Mám infarkt"):
            r = chat({"question":question,"use_model":True}, reference=NOW, planner=planner)
            self.assertEqual(r["model_status"], "not_used")
            self.assertNotEqual(r["answer"]["status"], "private_snapshot_aggregate")
        self.assertEqual(planner.calls, 0)

    def test_model_only_with_consent(self):
        planner = ModelPlanner(key="test",model="test",transport=lambda _: self.fail("model called"))
        r = chat({"question":"Mám chuť na pizzu"}, reference=NOW, planner=planner)
        self.assertEqual(r["model_status"],"not_used")

    def test_model_extraction_and_no_private_payload(self):
        captured = []
        def transport(p):
            captured.append(p)
            return model_reply(origin="Handlová", destination="Prievidza")
        planner = ModelPlanner(key="test",model="test",transport=transport)
        r = chat({"question":"Vlak Handlová smer Prievidza 14.1.2027 o 8:00", "use_model":True},
                 reference=NOW, planner=planner)
        self.assertEqual(r["answer"]["status"], "published_timetable")
        self.assertTrue(r["answer"]["model_used"])
        self.assertFalse(captured[0]["store"])
        self.assertEqual(captured[0]["max_output_tokens"], 400)
        self.assertNotIn("tools", captured[0])
        self.assertEqual(captured[0]["input"], "Vlak Handlová smer Prievidza 14.1.2027 o 8:00")

    def test_luna_low_latency_request(self):
        captured = []
        def transport(payload):
            captured.append(payload)
            return model_reply(need="kebab")
        planner = ModelPlanner(key="test", model="gpt-6-luna", transport=transport)
        self.assertEqual(planner.plan("Mám chuť na kebab"), {"need":"kebab"})
        self.assertEqual(captured[0]["reasoning"], {"effort":"none"})
        self.assertEqual(captured[0]["max_output_tokens"], 400)
        self.assertFalse(captured[0]["store"])
        self.assertNotIn("tools", captured[0])

    def test_model_cannot_invent_date_or_name(self):
        planner = ModelPlanner(key="x",model="test", transport=lambda _: model_reply(
            origin="Praha",day="2027-01-01",after="15:00"))
        r = chat({"question":"Kedy ide vlak?", "use_model":True}, reference=NOW, planner=planner)
        self.assertEqual(r["interpreted"], {})
        self.assertFalse(r["answer"]["model_used"])

    def test_model_refusal_falls_back(self):
        planner = ModelPlanner(key="x",model="test",transport=lambda _: {"status":"incomplete"})
        r = chat({"question":"Kde kúpim chlieb?", "use_model":True}, reference=NOW, planner=planner)
        self.assertEqual(r["model_status"], "fallback")
        self.assertEqual(r["answer"]["status"], "directory_matches")

    def test_model_cap(self):
        planner = ModelPlanner(key="x",model="test",transport=lambda _: model_reply())
        planner.calls = MAX_MODEL_CALLS
        with self.assertRaises(ValueError):
            planner.plan("pizza")

    def test_disabled_model_with_environment_key(self):
        with patch.dict("os.environ",{"OPENAI_API_KEY":"test","BANIK_OPENAI_ENABLED":"0","BANIK_OPENAI_MODEL":"test"}):
            self.assertIsNone(ModelPlanner.from_env())

    def test_input_validation(self):
        for data in ({"question":"x"*1001},{"question":" "},{"question":"x","use_model":"yes"},
                     {"question":"Kedy ide vlak?", "filters":{"day":"2027-02-31"}}):
            with self.assertRaises(ValueError):
                chat(data, reference=NOW)


if __name__ == "__main__":
    unittest.main()

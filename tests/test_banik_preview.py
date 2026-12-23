"""Public preview endpoint and generated runtime, no network or private snapshot."""
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from package_banik_preview import package  # noqa: E402

spec = importlib.util.spec_from_file_location("banik_preview_api", ROOT / "portal/api/banik.py")
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)
HEADER = {"Host": "test.vercel.app", "Origin": "https://test.vercel.app", "Content-Type": "application/json"}


class PreviewTests(unittest.TestCase):
    def call(self, question, **kwargs):
        with patch.dict(os.environ, {"VERCEL_ENV":"preview"}):
            return preview.dispatch("POST", HEADER, json.dumps({"question":question, **kwargs}).encode())

    def test_preview_off_in_production_and_missing_env(self):
        for env in ("production", "", "development"):
            with patch.dict(os.environ, {"VERCEL_ENV":env}):
                self.assertEqual(preview.dispatch("GET", {})[0], 503)

    def test_preview_status(self):
        with patch.dict(os.environ, {"VERCEL_ENV":"preview"}):
            self.assertEqual(preview.dispatch("GET", {}), (200, {"available":True,"model_available":False,"mode":"preview"}))

    def test_train_and_place(self):
        status, result = self.call("Kedy ide vlak z Handlovej do Prievidze 14.1.2027 o 8:00?")
        self.assertEqual(status, 200)
        self.assertEqual(result["answer"]["status"], "published_timetable")
        status, result = self.call("Dokedy je otvorený Kaufland 24.12.2026?")
        self.assertEqual(result["answer"]["details"]["places"][0]["hours"]["intervals"], [["07:00","11:00"]])

    def test_egov_private_data_not_routed(self):
        status, data = self.call("Koľko mesto zaplatilo za cesty?", use_model=True)
        self.assertEqual(status, 200)
        self.assertEqual(data["answer"]["status"], "private_data_review_required")
        self.assertFalse(data["answer"]["model_used"])
        self.assertEqual(self.call("Faktúry", private_db="/tmp/secret.sqlite")[0], 400)

    def test_no_paid_model_even_with_key(self):
        with patch.dict(os.environ, {"BANIK_OPENAI_ENABLED":"1","OPENAI_API_KEY":"fake","BANIK_OPENAI_MODEL":"fake"}):
            status, data = self.call("Mám chuť na pizzu", use_model=True)
        self.assertEqual(status, 200)
        self.assertFalse(data["answer"]["model_used"])

    def test_bad_origin_and_body(self):
        with patch.dict(os.environ, {"VERCEL_ENV":"preview"}):
            self.assertEqual(preview.dispatch("POST", {**HEADER, "Origin":"https://evil.example"}, b"{}")[0], 403)
            self.assertEqual(preview.dispatch("POST", HEADER, b"x"*9000)[0], 413)
            self.assertEqual(preview.dispatch("POST", HEADER, b"{")[0], 400)
            self.assertEqual(preview.dispatch("POST", {**HEADER,"Content-Type":"text/plain"}, b"{}")[0], 415)

    def test_generated_runtime_is_reproducible_and_public_only(self):
        target = ROOT / "portal" / "banik_runtime"
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            package(out)
            actual = {p.relative_to(target) for p in target.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
            expected = {p.relative_to(out) for p in out.rglob("*") if p.is_file()}
            self.assertEqual(actual, expected)
            for path in expected:
                self.assertEqual((target/path).read_bytes(), (out/path).read_bytes())
            source = (target/"tools/banik.py").read_text()
            self.assertNotIn("private_db", source)
            self.assertNotIn("banik_egov", source)
            self.assertFalse(any(p.suffix == ".sqlite" for p in actual))


if __name__ == "__main__":
    unittest.main()

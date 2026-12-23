"""Private eGov analytics acceptance; entirely synthetic records."""
import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from banik import answer
from banik_egov import SOURCE, infer, query_snapshot, topic_matches


class EgovAnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "snapshot.sqlite"
        with sqlite3.connect(self.path) as conn:
            conn.executescript("""
                CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE documents(source_id TEXT PRIMARY KEY, document_type TEXT NOT NULL,
                    published_at TEXT NOT NULL, currency TEXT NOT NULL,
                    amount_cents INTEGER, raw_json TEXT NOT NULL);
            """)
            items = [
                ("invoice", "2026-01-01", 10000, "Brigády pri fare v Novej Lehote", "s DPH"),
                ("invoice", "2026-01-31", -2000, "Fara", "s DPH"),
                ("invoice", "2026-02-01", 3000, "Farňa družstvo", "bez DPH"),
                ("invoice", "2026-02-10", 0, "Údržba ciest", "bez DPH"),
                ("order", "2026-01-02", 999999, "Fara", "s DPH"),
                ("contract", "2026-01-03", 555555, "Fara", "s DPH"),
                ("invoice", "2026-02-28", None, "Fara", "neznáme"),
            ]
            for index, (kind, day, cents, subject, vat) in enumerate(items, 1):
                raw = {"predmet": subject, "informácia o DPH": vat,
                       "partner názov": "Testovacia Firma s.r.o." if index <= 4 else "Fyzická Osoba",
                       "partner IČO": "12345678", "partner adresa": "PRIVATE ADDRESS",
                       "poznámka": "PRIVATE NOTE", "partner DIČ": "PRIVATE TAX"}
                conn.execute("INSERT INTO documents VALUES (?,?,?,?,?,?)",
                             (str(index), kind, day+"T23:59:59", "EUR", cents, json.dumps(raw)))
            report = {"contract_version": "1.0.0", "source_url": SOURCE,
                      "distribution": "private_snapshot_only",
                      "financial_interpretation": "not_validated_as_expenditure",
                      "source_archive_sha256": "a"*64, "export_date": "2026-03-01",
                      "first_publication_date": "2026-01-01", "last_publication_date": "2026-02-28",
                      "documents": 7, "unique_source_ids": 7,
                      "counts_by_type": {"invoice": 5, "order": 1, "contract": 1},
                      "coverage": "partial_or_unverified", "portal_minus_export": 11}
            conn.execute("INSERT INTO metadata VALUES (?,?)", ("report", json.dumps(report)))

    def run_query(self, **kwargs):
        params = dict(kind="invoice", metric="summary", start=date(2026,1,1),
                      end=date(2026,2,28), topic="all")
        params.update(kwargs)
        return query_snapshot(self.path, **params)

    def test_exact_cents_and_negative(self):
        r = self.run_query(end=date(2026,1,31))
        self.assertEqual(r["summary"]["documents"], 2)
        self.assertEqual(r["summary"]["reported_amount_cents"], 8000)
        self.assertEqual(r["summary"]["negative_documents"], 1)

    def test_type_separation(self):
        self.assertEqual(self.run_query(kind="order")["summary"]["reported_amount_cents"], 999999)
        self.assertEqual(self.run_query(kind="contract")["summary"]["reported_amount_cents"], 555555)

    def test_mixed_vat_and_missing(self):
        r = self.run_query()
        self.assertIsNone(r["summary"]["reported_amount_cents"])
        self.assertEqual(r["summary"]["amount_missing"], 1)
        self.assertEqual(r["summary"]["zero_documents"], 1)
        self.assertEqual({b["vat"] for b in r["vat_breakdown"]},
                         {"with_vat", "without_vat", "unknown"})

    def test_topic_and_farna_disambiguation(self):
        r = self.run_query(topic="fara")
        self.assertEqual(r["summary"]["documents"], 3)
        self.assertFalse(topic_matches("fara", "Farňa družstvo"))
        self.assertTrue(topic_matches("nova_lehota", "v Novej Lehote"))
        self.assertEqual(self.run_query(topic="brigady_fara")["summary"]["documents"], 1)
        self.assertEqual(self.run_query(topic="roads")["summary"]["documents"], 1)

    def test_no_hits_are_not_zero_amount(self):
        r = self.run_query(topic="morovno")
        self.assertEqual(r["summary"]["documents"], 0)
        self.assertIsNone(r["summary"]["reported_amount_cents"])

    def test_monthly(self):
        r = self.run_query(metric="monthly")
        self.assertEqual(sum(m["documents"] for m in r["monthly"]), 5)

    def test_latest_evidence(self):
        r = self.run_query(metric="latest")
        self.assertEqual(r["latest"][0]["publication_date"], "2026-02-28")
        self.assertEqual(r["latest"][0]["url"], "https://zmluvy.egov.sk/Egov/detail/id:7")
        self.assertNotIn("PRIVATE", json.dumps(r))

    def test_private_supplier_candidates(self):
        r = self.run_query(metric="supplier_count")
        self.assertEqual(r["supplier_candidates"], [{"name":"Testovacia Firma s.r.o.","documents":4}])
        self.assertNotIn("Fyzická Osoba", json.dumps(r))
        self.assertNotIn("12345678", json.dumps(r))

    def test_coverage_and_no_live_claim(self):
        r = self.run_query(start=date(2025,1,1), end=date(2026,12,31))
        self.assertFalse(r["period_fully_within_snapshot_dates"])
        self.assertEqual(r["portal_minus_export"], 11)
        self.assertFalse(r["public_release_approved"])
        self.assertFalse(r["live_data_verified"])

    def test_read_only(self):
        before = hashlib.sha256(self.path.read_bytes()).digest()
        self.run_query()
        self.assertEqual(before, hashlib.sha256(self.path.read_bytes()).digest())

    def test_bad_params_and_sql_injection(self):
        for kwargs in ({"topic":"all' OR 1=1 --"}, {"kind":"invoice; DROP TABLE documents"},
                       {"metric":"sql"}, {"end":date(2020,1,1)}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.run_query(**kwargs)

    def test_untrusted_or_changed_snapshot(self):
        with sqlite3.connect(self.path) as conn:
            conn.execute("DELETE FROM documents WHERE source_id='1'")
        with self.assertRaises(ValueError):
            self.run_query()

    def test_non_euro_rejected(self):
        with sqlite3.connect(self.path) as conn:
            conn.execute("UPDATE documents SET currency='USD' WHERE source_id='1'")
        with self.assertRaises(ValueError):
            self.run_query()

    def test_no_public_query_by_default(self):
        r = answer("Koľko faktúr zverejnilo mesto?", document_type="invoice",
                   metric="summary", topic="all", period_start=date(2026,1,1),
                   period_end=date(2026,2,28))
        self.assertEqual(r["status"], "private_data_review_required")
        self.assertNotIn("details", r)

    def test_banik_integration(self):
        r = answer("Koľko faktúr na faru zverejnilo mesto v roku 2026?",
                   private_db=self.path, metric="summary")
        self.assertEqual(r["status"], "private_snapshot_aggregate")
        self.assertEqual(r["details"]["summary"]["documents"], 3)
        self.assertFalse(r["details"]["public_release_approved"])

    def test_ambiguous_request_requires_context(self):
        r = answer("Koľko mesto investovalo do Novej Lehoty?", private_db=self.path)
        self.assertEqual(r["status"], "clarification_required")
        self.assertNotIn("details", r)

    def test_nonexistent_db_not_created(self):
        missing = Path(self.temp.name) / "absent.sqlite"
        r = answer("Koľko faktúr zverejnilo mesto v roku 2026?", private_db=missing,
                   metric="summary", topic="all")
        self.assertEqual(r["status"], "private_data_review_required")
        self.assertFalse(missing.exists())

    def test_no_incorrect_year_inference(self):
        for q in ("Faktúry v januári 2026", "Faktúry v roku 2026-01-02",
                  "Faktúry od 2025 do 2026", "Faktúry tento mesiac"):
            self.assertIsNone(infer(q)["start"])

    def test_urgent_and_nonfinancial_never_query(self):
        self.assertEqual(answer("Mám infarkt", private_db=self.path)["status"], "urgent_redirect")
        self.assertEqual(answer("Kde je mestský úrad?", private_db=self.path)["status"], "verified_static")


if __name__ == "__main__":
    unittest.main()

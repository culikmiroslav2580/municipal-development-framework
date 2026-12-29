"""Offline checks for pagination, evidence, display and shared calendar."""
import gzip
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "portal"))

import collect_grants as collector
import grant_itms as itms
import grant_radar as radar


class GrantIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.registry, self.reviews, _ = radar.inputs()
        with tarfile.open(ROOT / "audit/grants/2026-12-20.tar.gz") as archive:
            rows = []
            for entry in archive.getmembers():
                if "/vyzva-" in entry.name:
                    page = json.loads(gzip.decompress(archive.extractfile(entry).read()))
                    rows.extend(itms.extract(r, "2026-12-20") for r in page["results"])
        self.snap = dict(checked_on="2026-12-20", calls=rows, leads=[], sources=[
            dict(id=s["id"], status="baseline", last_success="2026-12-20")
            for s in self.registry["sources"]])


    def test_paginated_source_contract_and_archived_bytes(self):
        with tarfile.open(ROOT / "audit/grants/2026-12-20.tar.gz") as archive:
            def reader(url):
                params = parse_qs(urlsplit(url).query)
                self.assertEqual(params["program"], ["401000"])
                offset = int(params["offset"][0])
                raw = archive.extractfile(f"./vyzva-{offset:05}.json.gz").read()
                return gzip.decompress(raw)
            rows = list(itms.pages(reader=reader))
        self.assertEqual(len(rows), 450)
        self.assertEqual(len({r["id"] for r in rows}), 450)
        record = itms.extract(next(r for r in rows if r["id"] == 3842), "2026-12-20")
        self.assertEqual(record["deadline"], "2026-12-31")
        self.assertEqual(record["eu_eur"], 3727400)
        self.assertEqual(record["status"], "open")

    def test_replay_validates_archive_and_never_uses_network(self):
        with tempfile.TemporaryDirectory() as tmp, tarfile.open(
            ROOT / "audit/grants/2026-12-20.tar.gz"
        ) as archive:
            root = Path(tmp)
            for entry in archive.getmembers():
                if "/vyzva-" in entry.name:
                    (root / Path(entry.name).name).write_bytes(archive.extractfile(entry).read())
            with patch.object(itms, "urlopen") as opener:
                result = itms.replay(root, "2026-12-20")
                opener.assert_not_called()
            self.assertEqual(result["records"], 450)
            self.assertEqual(result["pages"], 23)
            self.assertEqual(len(result["fingerprint"]), 64)
            extra = root / "vyzva-99999.json.gz"
            extra.write_bytes(b"extra")
            with self.assertRaisesRegex(ValueError, "extra"):
                itms.replay(root, "2026-12-20")
            extra.unlink()
            file = root / "vyzva-00020.json.gz"
            file.unlink()
            with self.assertRaises(OSError):
                itms.replay(root, "2026-12-20")

    def test_require_all_preserves_snapshot_on_partial_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "snapshot.json"
            original = b'{"calls": []}\n'
            snapshot.write_bytes(original)
            partial = {"leads": [], "sources": [
                {"id": "program", "status": "error", "count": 0, "last_success": None},
            ]}
            argv = ["collector", "--snapshot", str(snapshot), "--require-all"]
            with patch.object(sys, "argv", argv), patch.object(
                collector, "update", return_value=partial
            ):
                self.assertEqual(collector.main(), 1)
            self.assertEqual(snapshot.read_bytes(), original)
            with patch.object(sys, "argv", argv[:-1]), patch.object(
                collector, "update", return_value=partial
            ):
                self.assertEqual(collector.main(), 1)
            self.assertEqual(json.loads(snapshot.read_bytes()), partial)

    def test_transient_timeout_retries_same_request(self):
        response = MagicMock()
        response.geturl.return_value = itms.API
        response.headers.get_content_type.return_value = "application/json"
        response.read.return_value = b"{}"
        context = MagicMock()
        context.__enter__.return_value = response
        with patch.object(itms, "urlopen", side_effect=[URLError(TimeoutError("wait")), context]) as opener:
            with patch.object(itms.time, "sleep") as pause:
                self.assertEqual(itms.read_page(itms.API), b"{}")
        self.assertEqual(opener.call_count, 2)
        self.assertEqual(opener.call_args_list[0].args[0].full_url, opener.call_args_list[1].args[0].full_url)
        pause.assert_called_once_with(1)

    def test_permanent_http_error_and_exhausted_budget(self):
        for code in (403, 404, 429):
            with patch.object(itms, "urlopen", side_effect=HTTPError(itms.API, code, "error", {}, None)) as opener:
                with self.assertRaises(HTTPError):
                    itms.read_page(itms.API)
                self.assertEqual(opener.call_count, 1)
        with patch.object(itms, "urlopen") as opener:
            with self.assertRaises(TimeoutError):
                itms.read_page(itms.API, deadline=0)
            opener.assert_not_called()

    def test_transport_error_reports_offset(self):
        r = {"id": 1, "program": {"kod": "401000"}, "kod": "A", "nazovSk": "Title"}
        with patch.object(itms, "read_page", side_effect=[
            json.dumps(dict(offset=0, size=2, results=[r])).encode(),
            URLError(TimeoutError("wait")),
        ]):
            with self.assertRaisesRegex(OSError, "ITMS offset 1"):
                list(itms.pages(limit=1))

    def test_failure_notice_is_visible_without_javascript(self):
        result = dict(self.snap, sources=[dict(s) for s in self.snap["sources"]])
        result["sources"][0]["status"] = "error"
        with patch.object(radar, "inputs", return_value=(self.registry, self.reviews, result)):
            html = radar.render()
            self.assertIn('id="grant-itms-health" class="note warning"', html)
            self.assertIn("posledný úspešný zber 2026-12-20", html)
            self.assertIn("Uzávierky ITMS nie sú potvrdené v kalendári.", html)
        with patch.object(radar, "inputs", return_value=(self.registry, self.reviews, self.snap)):
            self.assertIn('<p id="grant-itms-health">', radar.render())

    def test_changed_review_blocks_historical_claims_but_not_fresh_api_status(self):
        record = next(r for r in self.snap["calls"] if r["api_id"] == 3550)
        record["updated"] += 1
        rows = radar.register(self.registry, self.reviews, self.snap)
        changed = next(r for r in rows if r["id"] == "itms-3550")
        self.assertEqual(changed["status"], "open")
        self.assertTrue(changed["reviewed"])
        self.assertFalse(changed["review_current"])
        self.assertFalse(changed["conditions"])
        self.assertFalse(changed["calendar"])
        with patch.object(radar, "inputs", return_value=(self.registry, self.reviews, self.snap)):
            html = radar.render()
            detail = html.split('id="grant-itms-3550"', 1)[1].split("</details>", 1)[0]
            self.assertIn("Posúdenie z 2026-12-20 (vyžaduje novú kontrolu)", detail)
            self.assertNotIn("Spolufinancovanie:", detail)
            self.assertNotIn("Podmienky a prílohy identifikované", detail)

    def test_outage_gates_all_current_review_claims(self):
        self.snap["sources"][0]["status"] = "error"
        rows = radar.register(self.registry, self.reviews, self.snap)
        for row in rows:
            if row["source"] == "program":
                self.assertEqual(row["status"], "lead")
                self.assertFalse(row["review_current"])
                self.assertFalse(row["conditions"])
                self.assertFalse(row["calendar"])
        with patch.object(radar, "inputs", return_value=(self.registry, self.reviews, self.snap)):
            html = radar.render()
            detail = html.split('id="grant-itms-3304"', 1)[1].split("</details>", 1)[0]
            self.assertNotIn("Miestny investičný záznam", detail)
            self.assertIn("z posledného úspešného zberu", detail)

    def test_partial_run_keeps_prior_complete_calls(self):
        def broken(**kwargs):
            raise ValueError("Missing second page")
        result = collector.update(dict(self.registry, sources=[self.registry["sources"][0]]),
                                  self.snap, "2026-12-21", api_pages=broken)
        self.assertEqual(result["calls"], self.snap["calls"])
        self.assertEqual(result["sources"][0]["last_success"], self.snap["sources"][0]["last_success"])
        rows = radar.register(self.registry, self.reviews, result)
        row = next(r for r in rows if r["id"] == "itms-3842")
        self.assertEqual(row["status"], "lead")
        self.assertFalse(row["calendar"])

    def test_invalid_page_total_offset_and_duplicates(self):
        r = {"id": 1, "program": {"kod": "401000"}, "kod": "A", "nazovSk": "Title"}
        for page in [dict(offset=1, size=1, results=[r]), dict(offset=0, size=2, results=[]),
                     dict(offset=0, size=2, results=[r, r])]:
            with self.assertRaises(ValueError):
                list(itms.pages(reader=lambda _: json.dumps(page).encode()))

    def test_dedup_status_eligibility_and_deadline(self):
        rows = radar.register(self.registry, self.reviews, self.snap)
        self.assertEqual(sum(r.get("code") == "PSK-MIRRI-027-2026-DV-FST" for r in rows), 1)
        self.assertFalse(next(r for r in rows if r["id"] == "solar-fst")["municipal"])
        ids = {r["id"] for r in rows}
        self.assertTrue({"enviro-special", "enviro-emergency"} <= ids)
        self.assertTrue(all(r["reviewed"] or (r["local"] and r["municipal"]) for r in rows))
        original = dict(self.reviews["entries"][-1], source="another", url="https://example.org/c")
        other = dict(original, source="mirror", url="https://example.org/d")
        self.assertTrue(radar.identities(original) & radar.identities(other))
        later = dict(self.snap, checked_on="2027-01-12")
        later_rows = radar.register(self.registry, self.reviews, later)
        self.assertEqual(next(r for r in later_rows if r["id"] == "fpu-5-2027")["status"], "closed")

    def test_calendar_single_record_and_revision_gate(self):
        mock = patch.object(radar, "inputs", return_value=(self.registry, self.reviews, self.snap))
        mock.start()
        self.addCleanup(mock.stop)
        events = radar.deadlines()
        self.assertEqual(len(events), len({r["id"] for r in events}))
        text = radar.calendar_ics((ROOT/"portal/municipal-calendar.ics").read_text()).decode()
        self.assertEqual(text.count("UID:fpu-5-2027-20270111@"), 1)
        self.assertIn("DTSTART:20270111T140000Z", text)
        self.assertIn("UID:itms-3842@", text)
        selected = next(r for r in self.snap["calls"] if r["api_id"] == 3842)
        selected["updated"] += 1
        with patch.object(radar, "inputs", return_value=(self.registry, self.reviews, self.snap)):
            self.assertNotIn("itms-3842", {r["id"] for r in radar.deadlines()})

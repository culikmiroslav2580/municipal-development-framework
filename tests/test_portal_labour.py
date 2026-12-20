"""Offline publication and failure-path tests for the monthly collector."""
import hashlib
import json
import sys
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "portal"))

import collect_labour as c  # noqa: E402


def href(url):
    return f'<a href="{url}">source</a>'.encode()


YEAR_URL = "https://www.upsvr.gov.sk/statistiky/mesacne-statistiky-miest-a-obci/2026.html?page_id=1500350"
PREFIX = "https://www.upsvr.gov.sk/buxus/docs/statistic/mesta_a_oibce_-_mesacne/2026/UoZobce_MS_26"


def book(m):
    return PREFIX + f"{m:02}.xlsx"


def fixture(n):
    return {c.INDEX: href(YEAR_URL), YEAR_URL: b"".join(href(book(m)) for m in range(1, n+1)),
            **{book(m): f"mock{m}".encode() for m in range(1, n+1)}}


def parse(raw, month, names):
    return {"period": month, "count": len(raw), "names": names}


class TestCollector(unittest.TestCase):
    def run_fixture(self, data, prev=None, parser=parse):
        return c.refresh(prev or {}, "2026-12-20", ["Handlová"], data.__getitem__, parser)

    def test_collector_import_preserves_module_search_path(self):
        code = "import sys; sys.path.insert(0, 'portal'); before=list(sys.path); import collect_labour; assert before == sys.path"
        subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)

    def test_records_order_and_pins(self):
        r = self.run_fixture(fixture(3))
        self.assertEqual(r["status"], "success")
        self.assertEqual([x["month"] for x in r["observations"]], ["2026-01","2026-02","2026-03"])
        self.assertEqual(r["observations"][0]["sha256"], hashlib.sha256(b"mock1").hexdigest())

    def test_reuses_exact_hash(self):
        prev = self.run_fixture(fixture(2))
        r = self.run_fixture(fixture(3), prev, lambda raw,m,n: self.assertEqual(m,"2026-03"))
        self.assertEqual(r["status"], "success")
        self.assertEqual(r["observations"][:2], prev["observations"])

    def test_gap_shrink_and_download_error_preserve(self):
        prev = self.run_fixture(fixture(2))
        missing = fixture(3)
        del missing[book(3)]
        gap = fixture(3)
        gap[YEAR_URL] = href(book(1)) + href(book(3))
        for bad in (missing, fixture(1), gap, {}):
            r = self.run_fixture(bad, prev)
            self.assertEqual(r["status"], "error")
            self.assertEqual(r["observations"], prev["observations"])
            self.assertEqual(r["last_success"], prev["last_success"])

    def test_modified_workbook_must_validate(self):
        prev = self.run_fixture(fixture(2))
        changed = fixture(3)
        changed[book(2)] = b"changed"
        def reject(*args):
            raise ValueError("schema")
        r = self.run_fixture(changed, prev, reject)
        self.assertEqual(r["status"], "error")
        self.assertEqual(r["observations"], prev["observations"])

    def test_only_official_https_sources(self):
        result = c.select_links(href(book(1)) + href(book(2).replace("www.upsvr.gov.sk", "other.net")),
                                YEAR_URL, c.BOOK_PATH)
        self.assertEqual(result, {"2026-01": book(1)})

    def test_snapshot_last_value_and_pins(self):
        s = json.loads(c.SNAPSHOT.read_text())
        rows = s["observations"]
        self.assertTrue(rows)
        self.assertEqual(len({r["month"] for r in rows}), len(rows))
        self.assertEqual([r["month"] for r in rows], sorted(r["month"] for r in rows))
        for r in rows:
            self.assertEqual(len(r["sha256"]), 64)
            for k in ("handlova", "district_municipality_aggregate"):
                v = r["values"][k]
                self.assertGreater(v["opv"], 0)
                self.assertLessEqual(abs(v["pdu_pct"] - 100*v["available_pv"]/v["opv"]), .0051)


if __name__ == "__main__":
    unittest.main()

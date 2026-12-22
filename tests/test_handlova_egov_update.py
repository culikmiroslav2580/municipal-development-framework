"""Private comparison and provisional RSS signal tests."""
import csv
import io
import json
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from update_handlova_egov import (  # noqa: E402
    compare_exports,
    file_hash,
    parse_rss,
    probe_rss,
)

FAMILIES = [
    ("zmluvy", "číslo zmluvy"),
    ("objednavky", "číslo objednávky"),
    ("faktury", "číslo faktúry"),
    ("dodatky_vypovede", "číslo zmluvy"),
]


def fixture(path, date, *, added=False, missing=False, changed=False):
    with zipfile.ZipFile(path, "w") as archive:
        for i, (family, number) in enumerate(FAMILIES, 1):
            headers = [number, "cena", "mena", "dátum zverejnenia", "odkaz na detail"]
            headers += ["predmet"]
            row = ["1", "99,00" if changed and i == 1 else "12,00", "EUR",
                   "2026-01-03 12:00:00",
                   f"http://zmluvy.egov.sk/Egov/detail/id:{i}", "test"]
            if family == "dodatky_vypovede":
                headers += ["dodatok/výpoveď"]
                row += ["dodatok"]
            stream = io.StringIO(newline="")
            writer = csv.writer(stream, delimiter=";")
            writer.writerow(headers)
            if not (missing and i == 2):
                writer.writerow(row)
            if added and i == 1:
                extra = row.copy()
                extra[0] = "2"
                extra[4] = "http://zmluvy.egov.sk/Egov/detail/id:5"
                writer.writerow(extra)
            archive.writestr(
                f"Handlova_{family}_{date}.csv", stream.getvalue().encode("cp1250")
            )


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.old = self.root / "old.zip"
        self.new = self.root / "new.zip"
        self.bundle = self.root / "bundle"
        fixture(self.old, "20261221")

    def compare(self, count=4):
        return compare_exports(self.old, self.new, self.bundle, 4, count)

    def test_change_add_and_integrity(self):
        fixture(self.new, "20261222", added=True, changed=True)
        old_hash = file_hash(self.old)
        result = self.compare(5)
        self.assertEqual(result["status"], "candidate_for_private_use")
        self.assertEqual(result["delta"]["changed"], 1)
        self.assertEqual(result["delta"]["added"], 1)
        self.assertEqual(result["delta"]["unchanged"], 3)
        self.assertFalse(result["automatic_replacement"])
        self.assertEqual(file_hash(self.old), old_hash)
        self.assertTrue((self.bundle / "READY").is_file())
        hashes = json.loads((self.bundle / "sha256.json").read_text())
        self.assertTrue(all(file_hash(self.bundle / p) == h for p, h in hashes.items()))
        with sqlite3.connect(self.bundle / "reference.sqlite") as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM documents").fetchone()[0], 4)
        with sqlite3.connect(self.bundle / "candidate.sqlite") as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM documents").fetchone()[0], 5)

    def test_missing_is_not_deleted(self):
        fixture(self.new, "20261222", missing=True)
        result = self.compare(3)
        self.assertEqual(result["status"], "review_required")
        self.assertIn("missing_ids_require_review", result["reasons"])
        self.assertEqual(result["delta"]["missing_from_export"], 1)
        self.assertTrue((self.bundle / "reference.sqlite").exists())

    def test_count_mismatch(self):
        fixture(self.new, "20261222")
        self.assertIn("candidate_count_unverified", self.compare(5)["reasons"])

    def test_same_day_changed(self):
        fixture(self.new, "20261221", changed=True)
        self.assertIn("same_day_change_requires_order_verification", self.compare()["reasons"])

    def test_older_export(self):
        fixture(self.new, "20261220")
        self.assertIn("older_export", self.compare()["reasons"])

    def test_identical_and_no_overwrite(self):
        fixture(self.new, "20261222")
        self.assertEqual(self.compare()["status"], "no_document_changes")
        with self.assertRaises(FileExistsError):
            self.compare()

    def test_broken_zip_preserves_old(self):
        self.new.write_bytes(b"not zip")
        with self.assertRaises(zipfile.BadZipFile):
            self.compare()
        self.assertFalse(self.bundle.exists())
        self.assertTrue(self.old.exists())

    def feed(self, item_count=1, source="vsetky", item_id="1"):
        link = f"https://zmluvy.egov.sk/Egov/detail/id:{item_id}"
        item = (f"<item><link>{link}</link><guid>{link}</guid>"
                "<pubDate>Tue, 22 Dec 2026 13:57:41 +0100</pubDate></item>")
        head = ('<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">'
                '<channel><link>https://zmluvy.egov.sk/Egov/contracts/place:337</link>'
                '<atom:link rel="self" href="https://zmluvy.egov.sk/egov/rss/'
                f'place:337/type:{source}"/>')
        return (head + item * item_count + "</channel></rss>").encode()

    def test_rss_signal_only(self):
        result = parse_rss(self.feed())
        self.assertEqual(result["items"], 1)
        self.assertEqual(result["recognized_unique_ids"], 1)
        self.assertTrue(result["signal_only"])
        self.assertTrue(result["live_format_verified"])

    def test_rss_rejects_non_rss_and_entities(self):
        for data in (b"<html/>", b'<!DOCTYPE rss [<!ENTITY x "x">]><rss/>'):
            with self.assertRaises(ValueError):
                parse_rss(data)

    def test_rss_wrong_channel_duplicate_or_empty(self):
        for data in (self.feed(source="faktury"), self.feed(item_count=2),
                     self.feed(item_count=0), self.feed(item_id="bad")):
            with self.assertRaises(ValueError):
                parse_rss(data)

    def test_rss_category_and_time(self):
        result = parse_rss(self.feed(source="faktury"), "faktury")
        self.assertEqual(result["last_publication"], "2026-12-22T13:57:41+01:00")

    def test_rss_403(self):
        error = HTTPError("https://zmluvy.egov.sk", 403, "Forbidden", {}, None)
        with patch("update_handlova_egov.build_opener") as opener:
            opener.return_value.open.side_effect = error
            self.assertEqual(probe_rss()["http_status"], 403)


if __name__ == "__main__":
    unittest.main()

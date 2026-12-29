"""Offline regression tests for eGov export ingestion."""
import csv
import importlib.util
import io
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "egov", Path(__file__).resolve().parents[1] / "tools/import_handlova_egov.py"
)
egov = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(egov)


def fixture_zip(path, *, duplicate=False, missing_family=False, malformed=False):
    with zipfile.ZipFile(path, "w") as archive:
        for index, (family, (kind, key)) in enumerate(egov.FAMILIES.items(), 1):
            if missing_family and index == 4:
                continue
            headers = [key, "cena", "mena", "dátum zverejnenia", "odkaz na detail"]
            row = ["1", ["0,00", "", "-12,30", "5,01"][index - 1], "EUR",
                   "2026-01-03 12:00:00",
                   f"http://zmluvy.egov.sk/Egov/detail/id:{1 if duplicate else index}"]
            if kind == "amendment":
                headers.append("dodatok/výpoveď")
                row.append("výpoveď")
            if malformed:
                row.pop()
            output = io.StringIO(newline="")
            writer = csv.writer(output, delimiter=";")
            writer.writerow(headers)
            writer.writerow(row)
            archive.writestr(
                f"Handlova_{family}_20261222.csv", output.getvalue().encode("cp1250")
            )


def check_import_preserves_exact_values_and_source(tmp_path):
    source, db = tmp_path / "source.zip", tmp_path / "out.sqlite"
    fixture_zip(source)
    result = egov.import_export(source, db, 5)
    assert result["documents"] == result["unique_source_ids"] == 4
    assert result["coverage"] == "partial_or_unverified"
    assert result["portal_minus_export"] == 1
    assert result["counts_by_type"]["termination"] == 1
    with sqlite3.connect(db) as conn:
        assert conn.execute(
            "SELECT amount_cents FROM documents ORDER BY source_id"
        ).fetchall() == [(0,), (None,), (-1230,), (501,)]
        assert conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 4
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    with unittest.TestCase().assertRaises(FileExistsError):
        egov.import_export(source, db, 4)


def check_bad_inputs_do_not_publish_snapshot(tmp_path, kwargs, error):
    source, db = tmp_path / "source.zip", tmp_path / "out.sqlite"
    fixture_zip(source, **kwargs)
    with unittest.TestCase().assertRaises(error):
        egov.import_export(source, db)
    assert not db.exists()


def check_count_match_and_invalid_price(tmp_path):
    source, db = tmp_path / "source.zip", tmp_path / "out.sqlite"
    fixture_zip(source)
    assert egov.import_export(source, db, 4)["coverage"] == "count_matched"
    with unittest.TestCase().assertRaises(ValueError):
        egov.cents("1.234,56")

class TestEgovImport(unittest.TestCase):
    def run_check(self, fn, *args):
        with tempfile.TemporaryDirectory() as temp:
            fn(Path(temp), *args)

    def test_import(self):
        self.run_check(check_import_preserves_exact_values_and_source)

    def test_duplicate(self):
        self.run_check(check_bad_inputs_do_not_publish_snapshot,
                       {"duplicate": True}, sqlite3.IntegrityError)

    def test_missing_family(self):
        self.run_check(check_bad_inputs_do_not_publish_snapshot,
                       {"missing_family": True}, ValueError)

    def test_malformed(self):
        self.run_check(check_bad_inputs_do_not_publish_snapshot,
                       {"malformed": True}, ValueError)

    def test_count_match(self):
        self.run_check(check_count_match_and_invalid_price)


if __name__ == "__main__":
    unittest.main()

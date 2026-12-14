"""Read and audit versioned economic source observations."""

import csv
import io
import math
from zipfile import ZipFile


def rows(path, *, delimiter=",", encoding="utf-8-sig", zipped=False):
    if zipped:
        with ZipFile(path) as archive:
            members = [n for n in archive.namelist() if n.lower().endswith(".csv")]
            if len(members) != 1:
                raise ValueError(f"Expected one CSV in {path.name}")
            with archive.open(members[0]) as source:
                yield from csv.DictReader(
                    io.TextIOWrapper(source, encoding=encoding), delimiter=delimiter
                )
    else:
        with path.open(encoding=encoding, newline="") as stream:
            yield from csv.DictReader(stream, delimiter=delimiter)


def xls_rows(path):
    import xlrd

    with xlrd.open_workbook(path, on_demand=True) as workbook:
        sheet = workbook.sheet_by_index(0)
        yield from ((i + 1, sheet.row_values(i)) for i in range(sheet.nrows))


class Record:
    def __init__(self, names):
        self.items = {}
        self.names = names
        self.check_count = 0
        self.review = []

    @staticmethod
    def number(value):
        if value is None or str(value).strip() in {"", ".", "-", "x", "X", "i.d.", "N"}:
            return None
        parsed = float(str(value).replace(",", "."))
        if not math.isfinite(parsed):
            raise ValueError(f"Nonfinite source value {value}")
        return parsed

    @staticmethod
    def integer(value, *, historical=False):
        parsed = Record.number(value)
        if parsed is None:
            return None
        if not parsed.is_integer() or (parsed < 0 and not historical):
            raise ValueError(f"Invalid count {value}")
        return int(parsed)

    def add(
        self,
        code,
        date,
        indicator,
        value,
        source,
        source_row,
        *,
        basis,
        unit="person",
        dimension=None,
        label=None,
        level="municipality",
        name=None,
        additional_source=None,
    ):
        key = level, code, date, indicator, dimension, basis
        if key in self.items:
            raise ValueError(f"Duplicate observation {key}")
        self.items[key] = {
            "geographic_level": level,
            "geographic_code": code,
            "geography": name or self.names.get(code),
            "reference_date": date,
            "indicator": indicator,
            "dimension_code": dimension,
            "source_label": label,
            "unit": unit,
            "value": value,
            "basis": basis,
            "source_id": source,
            "source_row": str(source_row),
            "additional_source_id": additional_source,
        }

    def check(self, check, code, calculated, reference, tolerance=0):
        self.check_count += 1
        if calculated is None or reference is None or abs(calculated - reference) > tolerance:
            self.review.append(
                {
                    "check": check,
                    "geographic_code": code,
                    "observed": calculated,
                    "reference": reference,
                    "tolerance": tolerance,
                    "status": "coverage_gap"
                    if None in (calculated, reference)
                    else "review_required",
                }
            )

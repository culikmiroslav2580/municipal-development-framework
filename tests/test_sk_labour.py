import hashlib
from io import BytesIO

import pytest
from openpyxl import Workbook

from municipal_framework.sk import labour

NAMES = ["Handlová", "Bojnice"]
ROW = (None, "Handlová", 10, 0, 0, 1, 2, 100, 8, 10, 8)


def make_book(month="2025-01", names=NAMES, women_count=5):
    workbook = Workbook()
    workbook.remove(workbook.active)
    for sheet_name, is_women in (("Tab01_3", False), ("Tab02_zeny_4", True)):
        sheet = workbook.create_sheet(sheet_name)
        for _ in range(5):
            sheet.append([None])
        sheet.append([f"Obdobie: {month.replace('-', '/')}"])
        sheet.append([None])
        sheet.append(labour.HEADER)
        sheet.append([None])
        for i, name in enumerate(names):
            n = women_count if is_women else 10
            sheet.append(["Prievidza" if i == 0 else None, name, n, 0, 0, 0, 0, 100, n, n, n])
        sheet.append(["Púchov", "Handlová", 1, 0, 0, 0, 0, 100, 1, 1, 1])
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_book_and_geography():
    r = labour.workbook_month(make_book(), "2025-01", NAMES)
    assert r["handlova"]["registered"] == 10
    assert r["handlova_women"]["registered"] == 5
    assert r["district_municipality_aggregate"]["registered"] == 20
    assert r["pdu_gap_pp"] == 0


@pytest.mark.parametrize(
    "kwargs",
    [
        {"month": "2025-02"},
        {"names": ["Handlová"]},
        {"names": ["Handlová", "Handlová"]},
        {"women_count": 11},
    ],
)
def test_bad_workbook(kwargs):
    with pytest.raises(ValueError):
        labour.workbook_month(make_book(**kwargs), "2025-01", NAMES)


@pytest.mark.parametrize("index,value", [(2, None), (2, -1), (7, 0), (8, 11), (10, 7)])
def test_bad_indicator(index, value):
    values = list(ROW)
    values[index] = value
    with pytest.raises(ValueError):
        labour.indicators(values)


def test_zero_and_rounding():
    assert labour.indicators((None, "Handlová", 0, 0, 0, 0, 0, 100, 0, 0, 0))["pdu_pct"] == 0
    assert labour.ratio(1, 32) == 3.13


def test_pins_and_missing(tmp_path):
    raw = make_book()
    path = tmp_path / "2025-01.xlsx"
    path.write_bytes(raw)
    manifest = {
        "municipalities": NAMES,
        "months": {
            "2025-01": {"sha256": hashlib.sha256(raw).hexdigest()},
        },
    }
    result = labour.review(tmp_path, manifest)
    assert result["status"] == "partial"
    assert len(result["missing_months"]) == 11
    assert result["observations"][1]["values"] is None
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Changed workbook"):
        labour.review(tmp_path, manifest)

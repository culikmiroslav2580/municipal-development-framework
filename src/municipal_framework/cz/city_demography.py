"""Shared components extracted from city demography."""

from io import BytesIO
from string import ascii_uppercase
from xml.etree import ElementTree
from zipfile import ZipFile

NAMESPACE = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def xlsx_cells(payload, worksheet=1):
    with ZipFile(BytesIO(payload)) as book:
        strings = [
            "".join(node.text or "" for node in item.iterfind(".//x:t", NAMESPACE))
            for item in ElementTree.fromstring(book.read("xl/sharedStrings.xml"))
        ]
        sheet = ElementTree.fromstring(book.read(f"xl/worksheets/sheet{worksheet}.xml"))
        cells = {}
        for cell in sheet.iterfind(".//x:c", NAMESPACE):
            value = cell.findtext("x:v", namespaces=NAMESPACE)
            if value is not None:
                cells[cell.attrib["r"]] = strings[int(value)] if cell.get("t") == "s" else value
        return cells


def xls_cells(path):
    import xlrd

    book = xlrd.open_workbook(path, on_demand=True)
    try:
        table = book.sheet_by_index(0)
        return {
            f"{ascii_uppercase[col]}{row + 1}": str(int(value))
            if isinstance(value, float) and value.is_integer()
            else str(value)
            for row in range(table.nrows)
            for col, value in enumerate(table.row_values(row))
        }
    finally:
        book.release_resources()


def yearbook_count(value):
    marker = (value or "").strip()
    if marker in {"", ".", "x"}:
        return None
    if marker == "-":
        return 0
    if not marker.isdecimal():
        raise ValueError(f"Unexpected city yearbook count {value!r}")
    return int(marker)

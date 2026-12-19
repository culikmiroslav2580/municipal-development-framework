import json
from pathlib import Path

import pytest

from municipal_framework.cli import main
from municipal_framework.sk import housing_analysis as ha
from municipal_framework.sk import housing_space as hs


def test_history_crosscheck():
    header = [""] * 24
    row = [""] * 24
    row[1] = "Handlová"
    row[-2:] = ["513997", "mesto"]
    for i, year in enumerate(ha.YEARS):
        header[4 + 3 * i] = f"Byty {year}"
        row[4 + 3 * i] = "2"
    raw = (";".join(header) + "\n" + ";".join(row)).encode("cp1250")
    assert ha.history(raw, 2)["annual_completions"] is None
    with pytest.raises(ValueError):
        ha.history(raw, 3)


def test_demand():
    text = (Path(__file__).parents[1] / "docs/sk/PHASE_2_PROJECTION.md").read_text()
    rows = ha.demand(text)
    assert len(rows) == 135
    assert rows[-1]["flats"] == 4279
    assert rows[-5]["flats"] == 5314
    with pytest.raises(ValueError):
        ha.demand(text.replace("| 2040 |", "| 2041 |"))


def test_flow():
    row = dict(municipality="513997", year=2025, completed_flats=0, selector="A1")
    data = ha.annual_flow([row, dict(row, year=2024, completed_flats=None)])
    assert data[2025]["count"] == 0 and data[2025]["method_review"]
    assert data[2024]["count"] is None
    for bad in (
        [row, row],
        [dict(row, municipality="other")],
        [dict(row, completed_flats=-1)],
        [dict(row, completed_flats=True)],
    ):
        with pytest.raises(ValueError):
            ha.annual_flow(bad)


def test_coverage():
    sh = pytest.importorskip("shapely")
    box = sh.box
    stats, _ = hs.coverage([box(0, 0, 2, 1), box(1, 0, 3, 1), sh.Polygon()], box(0, 0, 4, 1))
    assert stats["coverage_pct"] == 75 and stats["overlap_m2"] == 1 and stats["excluded"] == 1


def test_pagination():
    sh = pytest.importorskip("shapely")
    feature = dict(
        id="EP.1",
        properties=dict(inspireId=dict(localId="815608_1.E")),
        geometry=sh.box(0, 0, 1, 1).__geo_interface__,
    )
    data = dict(
        features=[feature],
        numberMatched=1,
        numberReturned=1,
        crs=dict(properties=dict(name="urn:ogc:def:crs:EPSG::4326")),
    )

    def read(name):
        return json.dumps(data)

    assert hs.parcels(read, ["x"], "E")[1] == 1
    for pages, register in [(["x", "y"], "E"), (["x"], "C")]:
        with pytest.raises(ValueError):
            hs.parcels(read, pages, register)
    data["numberMatched"] = 2
    with pytest.raises(ValueError):
        hs.parcels(read, ["x"], "E")
    data["crs"]["properties"]["name"] = "unknown"
    with pytest.raises(ValueError):
        hs.features(data)


def test_cli(tmp_path):
    args = ["audit-housing-sk", "--inputs", str(tmp_path), "--out", str(tmp_path / "report")]
    assert main(args) == 7
    (tmp_path / "SLO2021IV.csv").write_bytes(b"changed")
    assert main(args) == 6
    assert not (tmp_path / "report").exists()


def test_timestamp():
    assert ha.canonical("a.json", b'{"timeStamp":"a","value":2}') == b'{"value":2}'

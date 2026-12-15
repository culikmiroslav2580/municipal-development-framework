"""Regression cases for the Hranice black-box findings and historical validation."""

from pathlib import Path

import pytest

from municipal_framework.cz import demography_backtest
from municipal_framework.cz.demography_diagnostics import jump_off, migration_context
from municipal_framework.cz.demography_sources import identify
from municipal_framework.demography import annual_coverage, history, run, summary


def test_mos_present_and_missing_metrics_are_distinct(tmp_path):
    header = "kodukaz,nazev,mj,platiod,platido,okruh,zdroj,verifikace_csu,metodika\n"
    (tmp_path / "indicators").write_text(
        header + "110900,Stav,osoba,2000,9999,,,ano,\n"
        "113000,Věk,roky,2001,9999,,,ano,\n"
        "121800,Byty,počet,2000,9999,,,ano,\n"
        "121810,Rodinné,počet,2000,9999,,,ano,\n"
        "121820,Bytové,počet,2000,9999,,,ano,\n"
    )
    paths = {"mos_indicators": tmp_path / "indicators"}
    periods = (2024, 2025)
    for year in periods:
        path = tmp_path / str(year)
        path.write_text(
            f"rok,kodukaz,koduzemi,hodnota\n{year},110900,111111,1000\n"
            + (
                "2024,113000,111111,44.1293\n2024,121800,111111,45\n"
                "2024,121810,111111,18\n2024,121820,111111,21\n"
                if year == 2024
                else ""
            )
        )
        paths[f"mos_{year}"] = path
    registry = {("111111", year): ("A", "B", "C") for year in periods}
    _, annual, _, _ = history(paths, registry, "111111", 2024, 2025, tmp_path)
    assert annual[0]["average_age"] == 44.1293
    assert annual[0]["completed_dwellings"] == 45
    assert annual[0]["completed_dwellings_family_mos"] == 18
    assert annual[0]["completed_dwellings_apartment_mos"] == 21
    assert annual[1]["housing_method_break"]
    coverage = annual_coverage(annual)
    assert coverage["average_age"]["unavailable_years"] == [2025]
    assert coverage["completed_dwellings"]["unavailable_years"] == [2025]
    assert set(coverage) >= {key for key in annual[0] if all(r[key] is None for r in annual)}


def test_balance_components_reconcile_and_report_missing_values():
    annual = [
        {"year": 2020, "population": 100},
        {
            "year": 2021,
            "population": 90,
            "natural_change": -4,
            "net_migration": -2,
            "statistical_residual": -4,
            "census_break": True,
        },
        {
            "year": 2022,
            "population": 87,
            "natural_change": -3,
            "net_migration": 0,
            "statistical_residual": 0,
        },
    ]
    evidence = summary(annual, [], {})
    refs = {row["id"]: row["value"] for row in evidence["findings"]}
    assert sum(value for key, value in refs.items() if key.startswith("BAL-")) == -13
    assert refs["BAL-STATISTICAL_RESIDUAL"] == -4
    assert evidence["long_term_balance"]["census_years"] == [2021]
    annual[1]["net_migration"] = None
    assert summary(annual, [], {})["long_term_balance"]["status"] == "unavailable"


def test_jump_off_and_migration_detection_work_in_arbitrary_years():
    code = "x"
    panel = {
        (code, y): {"births": 100, "deaths": 80, "immigration": 90, "emigration": 110}
        for y in range(2010, 2017)
    }
    panel[code, 2015]["immigration"] = 200
    diagnostic, flags = jump_off(
        panel,
        [
            {"scenario": "recent", "reference_date": "2017-12-31", "births": 116, "deaths": 98},
        ],
        code,
        2016,
    )
    assert diagnostic["recent"]["births"]["difference_pct"] == 16
    assert set(flags) == {"jump_off/recent/births", "jump_off/recent/deaths"}
    assert migration_context(panel, code, 2016)[1][0]["year"] == 2015


def test_qualified_nonofficial_name_lists_candidates_and_keeps_workspace_clean(
    tmp_path, monkeypatch
):
    registry = tmp_path / "registry"
    registry.write_text(
        "koduzemi,obec,platiod,platido,okres,soorp\n513750,Hranice,2000,9999,Přerov,HRANICE\n"
    )
    monkeypatch.setattr(
        "municipal_framework.demography.acquire",
        lambda *_a, **_kw: ({"mos_territories": registry}, {}, {}),
    )
    output = tmp_path / "out"
    with pytest.raises(ValueError, match="513750"):
        run(
            "Hranice na Moravě",
            district=None,
            first=2000,
            last=2025,
            horizon=2040,
            out=output,
            cache=tmp_path,
        )
    assert not output.exists()
    assert (
        identify({("513750", 2025): ("Hranice", "Přerov", "HRANICE")}, "Hranice", "Prerov", 2025)[
            "code"
        ]
        == "513750"
    )


def test_backtest_never_passes_post_origin_observations_to_fit(monkeypatch):
    code = "111111"
    place = {"code": code, "orp_name": "A"}
    panel = {
        (code, year): {
            "population": 100 + year,
            "orp": "A",
            "territorial_break": False,
            "census_break": False,
        }
        for year in range(2000, 2026)
    }
    broad = {(code, year, "male", "65_plus"): year for year in range(2000, 2026)}
    origins = []

    def evaluate(_paths, _place, training, origin, horizon, age):
        assert max(y for _, y in training) == max(y for _, y, *_ in age) == origin
        assert horizon == origin + 3
        assert "ql_csu_population_age" not in _paths
        origins.append(origin)
        return [], [], {}, {}

    monkeypatch.setattr(demography_backtest, "calculate", evaluate)
    rows, _ = demography_backtest.evaluate(
        {"ql_csu_population_age": Path("future.csv")}, place, panel, 2025, broad
    )
    assert origins == [2015, 2019, 2022]
    assert {row["scenario"] for row in rows} == {"persistence", "median_stock_change"}
    assert all(
        row["forecast"] == row["observed"]
        for row in rows
        if row["scenario"] == "median_stock_change"
    )

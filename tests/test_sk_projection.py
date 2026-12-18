"""Synthetic scenarios only."""

import pytest

from municipal_framework.sk.projection import calculate, step, validate

CONFIG = dict(start=2020, cutoff=2021, opening=2023, changes=["max", "median", "min"])
STOCKS = {2020: 120, 2021: 110, 2022: 105, 2023: 102}


def test_calendar_and_components():
    result = calculate(
        STOCKS, CONFIG, 2025, dict(births=1, deaths=3, in_migration=3, out_migration=4)
    )
    assert [r["persons"] for r in result["annual"]] == [102, 99, 96, 102, 97, 92, 102, 92, 82]
    assert [r["closing"] for r in result["components"]] == [99, 96, 100, 98]
    assert result["components"][-1]["out_migration"] == 3
    assert result["components"][-1]["period"] == ["2024-01-01", "2025-01-01"]
    assert step(100, 2, 7, 5, 4, -1) == 95
    assert not calculate(STOCKS, CONFIG, 2024)["components"]


def test_holdout_isolation_and_errors():
    a = calculate(STOCKS, CONFIG, 2024)["validation"]
    b = calculate(STOCKS | {2022: 112, 2023: 113}, CONFIG, 2024)["validation"]
    assert [r["estimate"] for r in a["errors"]] == [r["estimate"] for r in b["errors"]]
    assert [r["signed"] for r in a["errors"][:2]] == [-5, -12]
    assert a["scores"]["linear"]["mae"] == 8.5
    assert validate([0, 1], [0], 2020)["errors"][0]["relative"] is None
    assert validate([0, 1], [0], 2020)["scores"]["relative"] == "unavailable"


def test_invalid_projection():
    with pytest.raises(ValueError):
        calculate(STOCKS, CONFIG, 2040)
    with pytest.raises(ValueError):
        step(3, 0, 9, 0, 0)
    with pytest.raises(ValueError):
        calculate(STOCKS, CONFIG, 2023)

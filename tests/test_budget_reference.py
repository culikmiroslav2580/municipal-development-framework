"""Independent Decimal ledger, reconstructed from source amounts and the demographic series."""

import json
import subprocess
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
D = Decimal


def cents(amount):
    return int(amount.quantize(D("1"), rounding=ROUND_HALF_UP))


@pytest.mark.parametrize(
    "name,column,tax,other,grants,wages,energy,prices,capital_grant",
    [
        ("optimistic", 1, 3, 3, 3, 3, 2, 2, 9352931),
        ("reference", 2, 2, 2, 2, 3, 2, 2, 9352931),
        ("pessimistic", 3, 1, 1, 1, 4, 4, 3, 9352931),
        ("stress", 3, 0, 0, 0, 5, 7, 4, 0),
    ],
)
def test_independent_annual_ledger(name, column, tax, other, grants, wages, energy, prices,
                                   capital_grant):
    js = """
    const {simulate,PRESETS}=require('./portal/assets/budget-impact.js');
    console.log(JSON.stringify(simulate(PRESETS[process.argv[1]]).annual));
    """
    actual = json.loads(subprocess.check_output(["node", "-e", js, name], cwd=ROOT))
    population = json.loads((ROOT / "portal/data/evidence.json").read_text())["projection"]
    # Cents. Historical current receipts less PIT and identified operating grants.
    other_income = D(1756233007 - 624295233 - 841274310)
    transfers = D(841274310)
    operating = D(1690296447 - 4666473)
    payroll = D(cents(operating * D(".45")))
    utilities = D(cents(operating * D(".08")))
    residual = operating - payroll - utilities
    pit = D(712152600)
    previous_people = D(15595)
    gap = 0
    assert len(actual) == len(population) == 15
    for row, counts in zip(actual, population, strict=True):
        year, people = counts[0], D(counts[column])
        # Advance unrounded series from last year's level, independently of JS powers.
        other_income *= 1 + D(other) / 100
        transfers *= 1 + D(grants) / 100
        payroll *= 1 + D(wages) / 100
        utilities *= 1 + D(energy) / 100
        residual *= 1 + D(prices) / 100
        if year > 2027:
            pit *= 1 + D(tax) / 100
            shared = cents(pit * (D(".331") + D(".669") * previous_people / 15595))
        else:
            shared = 687023100 if year == 2026 else 712152600
        volume = D(".9") + D(".1") * people / 15595
        receipts = shared + cents(other_income) + cents(transfers)
        costs = sum(cents(item * volume) for item in (payroll, utilities, residual)) + 4666473
        balance = receipts - costs
        cash = balance - 25344440 + capital_grant
        gap += max(-cash, 0)
        expected = (year, people, shared, receipts, costs, balance, cash, gap)
        keys = ("year", "people", "dpfo", "revenue", "expense", "balance", "cash", "gap")
        assert tuple(row[key] for key in keys) == expected
        previous_people = people

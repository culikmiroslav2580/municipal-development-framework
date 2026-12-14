"""Shared components extracted from rud rules."""

import csv
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from io import TextIOWrapper
from zipfile import ZipFile

from municipal_framework.cz.finance_ingest import archive_members
from municipal_framework.ingest import checksum

D = Decimal

CITY_FACTORS = {"554782": D("4.0641"), **dict.fromkeys(("582786", "554821", "554791"), D("2.2961"))}

WEIGHTS = tuple(map(D, ("0.0280", "0.0932", "0.1515", "0.7273")))

SHARED_BUDGET_ITEMS = {"1111", "1112", "1113", "1121", "1211"}


@dataclass(frozen=True)
class AnnexRow:
    code: str
    population: Decimal
    area: Decimal
    pupils: Decimal
    employees: Decimal | None
    share_pct: Decimal
    employment_share_pct: Decimal | None


def number(value):
    return D(str(value).replace("\u00a0", "").replace(" ", "").replace(",", "."))


def progressive(n):
    if n < 0:
        raise ValueError("Negative resident count")
    return sum(
        max(D(0), min(n, end) - first) * multiplier
        for first, end, multiplier in (
            (0, 50, D(1)),
            (50, 2000, D("1.07")),
            (2000, 30000, D("1.1523")),
            (30000, n, D("1.3663")),
        )
    )


def property_size_coefficient(n):
    if n < 0:
        raise ValueError("Negative resident count")
    return next(
        D(c)
        for upper, c in (
            (1000, "1"),
            (6000, "1.4"),
            (10000, "1.6"),
            (25000, "2"),
            (50000, "2.5"),
            (n, "3.5"),
        )
        if n <= upper
    )


def national_denominators(rows):
    residents = sum(x.population for x in rows)
    area = sum(min(x.area, 10 * x.population) for x in rows)
    pupils = sum(x.pupils for x in rows)
    employees = sum(x.employees for x in rows if x.employees is not None)
    others = sum(x.population for x in rows if x.code not in CITY_FACTORS)
    adjusted = sum(x.population * CITY_FACTORS.get(x.code, D(1)) for x in rows)
    bands = sum(progressive(x.population) for x in rows if x.code not in CITY_FACTORS)
    return residents, area, pupils, employees, others, adjusted, bands


def components(row, denominators):
    population, area, pupils, employees, others, adjusted, bands = denominators
    factor = CITY_FACTORS.get(row.code)
    progressive_share = (
        factor * row.population / adjusted
        if factor
        else others * progressive(row.population) / (adjusted * bands)
    )
    fractions = (
        min(row.area, 10 * row.population) / area,
        row.population / population,
        row.pupils / pupils,
        progressive_share,
    )
    result = {
        k: 100 * fraction * weight
        for k, fraction, weight in zip(
            ("area", "population", "pupils", "progressive"), fractions, WEIGHTS, strict=True
        )
    }
    return {
        **result,
        "main_pct": sum(result.values()),
        "employment_pct": None if row.employees is None else 100 * row.employees / employees,
    }


def source_path(raw, entry):
    obj = raw / "sha256" / entry["sha256"]
    if checksum(obj) != entry["sha256"]:
        raise ValueError(f"Incorrect source bytes: {obj}")
    return obj


def read_annex(path, read_sheet):
    rows = read_sheet(path.read_bytes())["Priloha_2"]
    records = {}
    note = None
    for cells in rows:
        if cells and str(cells[0]).startswith("POZN"):
            note = number(cells[1].split("činí", 1)[1])
        if len(cells) < 11 or len(str(cells[3])) != 6 or not str(cells[3]).isdigit():
            continue
        code = str(cells[3])
        if code in records:
            raise ValueError(f"Duplicate municipality {code}")
        records[code] = AnnexRow(
            code,
            number(cells[4]),
            number(cells[5]),
            number(cells[6]),
            number(cells[9]) if cells[9] else None,
            number(cells[8]),
            number(cells[10]) if cells[10] else None,
        )
    if note is None or not records:
        raise ValueError("Incomplete RUD annex")
    return records, note


def reconciliation(rows, expected_progressive):
    d = national_denominators(list(rows.values()))
    expected = D("0.00000101")
    main_error = D(0)
    employment_error = D(0)
    shares = D(0)
    for row in rows.values():
        actual = components(row, d)
        shares += actual["main_pct"]
        main_error = max(main_error, abs(round(actual["main_pct"], 6) - row.share_pct))
        if row.employment_share_pct is not None and actual["employment_pct"] is not None:
            employment_error = max(
                employment_error, abs(round(actual["employment_pct"], 6) - row.employment_share_pct)
            )
    if (
        main_error > expected
        or employment_error > expected
        or abs(d[-1] - expected_progressive) > D("0.00001")
    ):
        raise ValueError(f"Published shares differ: {main_error}, {employment_error}")
    return {
        "municipalities": len(rows),
        "national_population": d[0],
        "counted_area_ha": d[1],
        "weighted_pupils": d[2],
        "employment_denominator": d[3],
        "progressive_denominator": d[-1],
        "recomputed_shares_sum_pct": shares,
        "max_main_error_pct_points": main_error,
        "max_employee_error_pct_points": employment_error,
    }


def historical_monitor(raw, manifest, year, ico):
    items = defaultdict(Decimal)
    entry = manifest[f"finm_{year}"]
    with ZipFile(source_path(raw, entry)) as z:
        member = archive_members(z, "FINM", year)["FINM201"]
        with z.open(member) as binary, TextIOWrapper(binary, encoding="utf-8-sig") as file:
            table = csv.reader(file, delimiter=";")
            fields = {v.rsplit(":", 1)[-1]: i for i, v in enumerate(next(table))}
            for line in table:
                if not line or line[fields["ZC_ICO"]] != ico:
                    continue
                code = line[fields["ZCMMT_ITM"]]
                if code in SHARED_BUDGET_ITEMS | {"1122", "1511", "1345"}:
                    items[code] += number(line[fields["ZU_ROZKZ"]].strip())
    if not SHARED_BUDGET_ITEMS <= set(items):
        raise ValueError(f"Missing MONITOR tax item in {year}")
    return {
        "year": year,
        "budget_items_czk": dict(sorted(items.items())),
        "shared_receipts_including_employee_czk": sum(items[x] for x in SHARED_BUDGET_ITEMS),
        "employee_share_separately_observed": None,
        "source": entry["sha256"],
    }

"""Financial reconciliation and descriptive municipal indicators."""

from collections import defaultdict
from decimal import Decimal
from statistics import mean, pstdev

from municipal_framework.cz.finance_ingest import AMOUNTS, YEAR_RANGE
from municipal_framework.validate import records

ZERO = Decimal(0)
PENNY = Decimal("0.01")
SUMMARY_LINES = {
    "tax_revenue": "4010",
    "non_tax_revenue": "4020",
    "capital_revenue": "4030",
    "total_transfers_gross": "4040",
    "total_revenue_gross": "4050",
    "revenue_consolidation": "4060",
    "total_revenue": "4200",
    "current_expenditure_gross": "4210",
    "capital_expenditure": "4220",
    "total_expenditure_gross": "4240",
    "expenditure_consolidation": "4250",
    "total_expenditure": "4430",
    "budget_balance": "4440",
    "financing_operations": "4450",
    "financing_consolidation": "4460",
    "financing_operations_after_consolidation": "4470",
}
DETAIL_FILTERS = {
    "tax_revenue": "item LIKE '1%'",
    "non_tax_revenue": "item LIKE '2%'",
    "capital_revenue": "item LIKE '3%'",
    "total_transfers_gross": "item LIKE '4%'",
    "current_transfers_gross": "item LIKE '41%'",
    "capital_transfers": "item LIKE '42%'",
    "current_expenditure_gross": "item LIKE '5%'",
    "capital_expenditure": "item LIKE '6%'",
    "interest": "item = '5141' AND part = '000200'",
    "land_purchases": "item = '6130' AND part = '000200'",
    "buildings_and_structures_acquisition": "item = '6121' AND part = '000200'",
    "land_sale_revenue": "item = '3111' AND part = '000100'",
    "other_real_estate_sale_revenue": "item = '3112' AND part = '000100'",
    "property_rental_revenue": "item IN ('2131', '2132') AND part = '000100'",
    "housing_rental_revenue": "item = '2132' AND paragraph = '3612' AND part = '000100'",
    "capital_internal_warning": "item LIKE '425%' OR item LIKE '636%'",
}
PRINCIPAL = ("8112", "8114", "8122", "8124", "8212", "8214", "8222", "8224")
DEBT_ACCOUNTS = ("281", "282", "283", "289", "322", "326", "362", "451", "452", "453", "456", "457")
CASH_ACCOUNTS = ("068", "231", "236", "241", "244", "261")
REAL_KEYS = (
    "current_revenue",
    "current_expenditure",
    "operating_balance",
    "operating_balance_excluding_tagged_events",
    "capital_expenditure",
    "capital_transfers",
    "debt_balance",
    "debt_service",
    "bank_reserves",
    "operating_balance_after_principal",
)


def add_if_known(*values):
    return sum(values) if all(value is not None for value in values) else None


def subtract(value, *deductions):
    if value is None or any(cost is None for cost in deductions):
        return None
    return value - sum(deductions)


def per(value, base, scale=1):
    if value is None or base is None or base <= 0:
        return None
    return round(scale * float(value) / float(base), 6)


def by_municipality(rows):
    grouped = defaultdict(dict)
    for row in rows:
        code = row.pop("municipality_code")
        item = row.pop("item")
        if item in grouped[code]:
            raise ValueError(f"Duplicate return line {code}/{item}")
        grouped[code][item] = row
    return grouped


def selected_flows(db, table, column, filters, codes, *, actual_only=False):
    """Distinguish a known zero on a valid report from an incomplete record group."""
    stages = ("actual",) if actual_only else AMOUNTS
    columns = [
        f"CASE WHEN count(*) FILTER (WHERE {condition} AND {stage} IS NULL) = 0 "
        f"THEN coalesce(sum({stage}) FILTER (WHERE {condition}),0) END AS {key}_{stage}"
        for key, condition in filters.items()
        for stage in stages
    ]
    return {
        row["municipality_code"]: row
        for row in records(
            db.execute(
                f"SELECT {column}, {', '.join(columns)} FROM {table} "
                f"WHERE {column} IN (SELECT unnest(?)) GROUP BY {column}",
                [list(codes)],
            )
        )
    }


def audit_checks(db, year, recap, financing, detail):
    mismatches = []
    actual_checks = 0
    code_order = sorted(recap.keys() & financing.keys() & detail.keys())

    def check(code, stage, field, observed, expected, tolerance=PENNY):
        nonlocal actual_checks
        if observed is None or expected is None:
            return
        actual_checks += 1
        delta = observed - expected
        if abs(delta) > tolerance:
            mismatches.append(
                {
                    "municipality_code": code,
                    "year": year,
                    "stage": stage,
                    "check": field,
                    "calculated": observed,
                    "published": expected,
                    "difference_czk": delta,
                }
            )

    def prior_basis(code, stage, year, tolerance):
        # The 2010 bulk tables visibly quantize values to whole CZK tens.
        if year != 2010:
            return
        for item in mismatches:
            if (item["year"], item["municipality_code"], item["stage"]) == (year, code, stage):
                if abs(item["difference_czk"]) <= tolerance:
                    item["explanation"] = "consistent_with_2010_bulk_rounding"

    count = dict(
        db.execute("SELECT municipality_code, count(*) FROM FINM201 GROUP BY 1").fetchall()
    )
    for code in code_order:
        for stage in AMOUNTS:
            summary = {k: recap[code].get(item, {}).get(stage) for k, item in SUMMARY_LINES.items()}
            for field in sorted(DETAIL_FILTERS.keys() & SUMMARY_LINES.keys()):
                check(code, stage, field, detail[code][f"{field}_{stage}"], summary[field])
            check(
                code,
                stage,
                "revenue_after_consolidation",
                subtract(summary["total_revenue_gross"], summary["revenue_consolidation"]),
                summary["total_revenue"],
            )
            check(
                code,
                stage,
                "expenditure_after_consolidation",
                subtract(summary["total_expenditure_gross"], summary["expenditure_consolidation"]),
                summary["total_expenditure"],
            )
            check(
                code,
                stage,
                "budget_balance",
                subtract(summary["total_revenue"], summary["total_expenditure"]),
                summary["budget_balance"],
            )
            check(
                code,
                stage,
                "financing_line_8000",
                financing[code].get("8000", {}).get(stage),
                summary["financing_operations"],
            )
            check(
                code,
                stage,
                "financing_minus_cash_balance",
                subtract(ZERO, summary["budget_balance"]),
                summary["financing_operations_after_consolidation"],
            )
            prior_basis(code, stage, year, Decimal(5 * (count[code] + 1)))
    return actual_checks, mismatches


def data_for_year(db, year, codes, event_available):
    keys = {
        "FINM201": "municipality_code, part, item_type, paragraph, item",
        "FINM202": "municipality_code, item",
        "FINM203": "municipality_code, item",
        "FINM204": "municipality_code, item",
        "ROZV": "municipality_code, item, account",
    }
    for table, fields in keys.items():
        duplicates = db.execute(
            f"SELECT {fields} FROM {table} GROUP BY {fields} HAVING count(*) > 1 LIMIT 5"
        ).fetchall()
        if duplicates:
            raise ValueError(f"Conflicting rows in {year} {table}: {duplicates}")
    invalid = db.execute("""
        SELECT municipality_code, part, item_type, paragraph, item FROM FINM201
        WHERE NOT regexp_full_match(item, '[1-6][0-9]{3}')
           OR (part = '000100' AND (item_type <> '2' OR left(item,1) > '4'))
           OR (part = '000200' AND (item_type <> '3' OR left(item,1) < '5'))
           OR part NOT IN ('000100','000200')
        LIMIT 5
    """).fetchall()
    if invalid:
        raise ValueError(f"Unexpected flow codes for {year}: {invalid}")

    recap = by_municipality(records(db.execute("SELECT * FROM FINM203 ORDER BY 1,7")))
    bank = by_municipality(records(db.execute("SELECT * FROM FINM204 ORDER BY 1,7")))
    financing = by_municipality(records(db.execute("SELECT * FROM FINM202 ORDER BY 1,7")))
    detail = selected_flows(db, "FINM201", "municipality_code", DETAIL_FILTERS, codes)
    count, audit = audit_checks(db, year, recap, financing, detail)
    stocks = defaultdict(dict)
    for code, item, account, closing in db.execute(
        "SELECT municipality_code, item, account, closing FROM ROZV ORDER BY 1,2,3"
    ).fetchall():
        if account in CASH_ACCOUNTS or (account in DEBT_ACCOUNTS and item.startswith("D.")):
            if account in stocks[code]:
                raise ValueError(f"Ambiguous synthetic account {year} {code}/{account}")
            stocks[code][account] = closing
        if item in ("AKTIVA", "PASIVA"):
            stocks[code][item] = closing
    events = {}
    if event_available:
        for kind, table, condition in (
            ("revenue", "FINM210", "left(item,1) in ('1','2') OR item LIKE '41%'"),
            ("expenditure", "FINM211", "item LIKE '5%'"),
        ):
            events[kind] = selected_flows(
                db, table, "municipality_code", {"current": condition}, codes, actual_only=True
            )
    copied = {
        table: {
            code: count
            for code, count in db.execute(
                f"SELECT municipality_code,count(*) FROM {table} WHERE coalesce(copied,'')<>'' "
                "GROUP BY 1 ORDER BY 1"
            ).fetchall()
        }
        for table in ("FINM201", "FINM202", "FINM203", "FINM204")
    }
    data = {}
    for code in sorted(codes):
        data[code] = {
            "recap": recap.get(code, {}),
            "detail": detail.get(code, {}),
            "stock": stocks[code],
            "financing": financing.get(code, {}),
            "bank": bank.get(code, {}),
            "events": {
                kind: group.get(code, {}).get("current_actual", ZERO)
                for kind, group in events.items()
            }
            if recap.get(code, {}).get("4200", {}).get("actual") is not None
            else {},
            "has_copied_lines": any(code in groups for groups in copied.values()),
        }
        assets, liabilities = (stocks[code].get(item) for item in ("AKTIVA", "PASIVA"))
        if assets is not None and liabilities is not None:
            count += 1
            if abs(assets - liabilities) > PENNY:
                audit.append(
                    {
                        "municipality_code": code,
                        "year": year,
                        "stage": "actual",
                        "check": "balance_sheet_assets_liabilities",
                        "calculated": assets,
                        "published": liabilities,
                        "difference_czk": assets - liabilities,
                    }
                )
    return data, {"checks": count, "discrepancies": audit, "copied_rows": copied}


def fiscal_metrics(data, stage):
    summary = {key: data["recap"].get(item, {}).get(stage) for key, item in SUMMARY_LINES.items()}
    mapping = {key: data["detail"].get(f"{key}_{stage}") for key in DETAIL_FILTERS}
    summary.update({key: value for key, value in mapping.items() if key not in summary})
    capital_internal = summary.pop("capital_internal_warning")
    # Keep economic capital totals if internal statutory city/borough capital rows are absent.
    allow_split = capital_internal == 0
    summary["current_revenue"] = (
        subtract(summary["total_revenue"], summary["capital_revenue"], summary["capital_transfers"])
        if allow_split
        else None
    )
    summary["current_expenditure"] = (
        subtract(summary["total_expenditure"], summary["capital_expenditure"])
        if allow_split
        else None
    )
    summary["current_transfers_net_of_local_consolidation"] = subtract(
        summary["current_revenue"], summary["tax_revenue"], summary["non_tax_revenue"]
    )
    summary["operating_balance"] = subtract(
        summary["current_revenue"], summary["current_expenditure"]
    )
    finance = data["financing"]
    summary["principal_repayments"] = (
        subtract(ZERO, *(finance.get(line, {}).get(stage) for line in PRINCIPAL))
        if finance
        else None
    )
    summary["debt_service"] = add_if_known(summary["interest"], summary["principal_repayments"])
    summary["operating_balance_after_principal"] = subtract(
        summary["operating_balance"], summary["principal_repayments"]
    )
    tagged = data["events"] if stage == "actual" else {}
    summary["tagged_current_revenue"] = tagged.get("revenue")
    summary["tagged_current_expenditure"] = tagged.get("expenditure")
    summary["operating_balance_excluding_tagged_events"] = add_if_known(
        subtract(summary["operating_balance"], tagged.get("revenue")),
        tagged.get("expenditure"),
    )
    stock = data["stock"] if stage == "actual" else {}
    debt = [value for account, value in stock.items() if account in DEBT_ACCOUNTS]
    cash = [stock.get(account) for account in CASH_ACCOUNTS]
    bank = data["bank"] if stage == "actual" else {}
    summary["bank_reserves"] = bank.get("6030", {}).get("closing")
    if summary["bank_reserves"] is None:
        summary["bank_reserves"] = add_if_known(
            bank.get("6010", {}).get("closing"), bank.get("6020", {}).get("closing")
        )
    summary["bank_fund_balances"] = bank.get("6020", {}).get("closing")
    summary["debt_balance"] = add_if_known(*debt) if debt else None
    summary["cash_and_bank_deposits"] = add_if_known(*cash) if stock else None
    summary["debt_accounts_observed"] = ";".join(sorted(set(stock) & set(DEBT_ACCOUNTS))) or None
    return summary


def annual_record(base, budget, stage, factor):
    row = {**base, "budget_stage": stage}
    row.update(
        {
            name + "_czk_nominal": value
            for name, value in budget.items()
            if name != "debt_accounts_observed"
        }
    )
    row["debt_accounts_observed"] = budget["debt_accounts_observed"]
    for key in REAL_KEYS:
        value = budget[key]
        row[f"{key}_czk_2025"] = real_value(value, factor)
    for key in ("current_revenue", "current_expenditure", "capital_expenditure"):
        row[f"{key}_per_capita_nominal"] = per(budget[key], row["population_exposure"])
        row[f"{key}_per_capita_2025"] = per(row[f"{key}_czk_2025"], row["population_exposure"])
    row["received_transfers_pct_revenue"] = per(
        add_if_known(
            budget["current_transfers_net_of_local_consolidation"], budget["capital_transfers"]
        ),
        budget["total_revenue"],
        100,
    )
    row["capital_transfers_pct_capital_expenditure"] = per(
        budget["capital_transfers"], budget["capital_expenditure"], 100
    )
    for metric, numerator in (
        ("debt_pct_current_revenue", "debt_balance"),
        ("debt_service_pct_current_revenue", "debt_service"),
        ("operating_margin_pct", "operating_balance"),
    ):
        row[metric] = per(budget[numerator], budget["current_revenue"], 100)
    return row


def real_value(value, factor):
    return round(float(value) * factor, 2) if value is not None and factor is not None else None


def cpi_factors(annual):
    if set(annual) != set(YEAR_RANGE) or any(value <= -100 for value in annual.values()):
        raise ValueError("Invalid CPI coverage for finance years")
    factors = {YEAR_RANGE.stop - 1: 1.0}
    for year in reversed(list(YEAR_RANGE)[:-1]):
        factors[year] = factors[year + 1] * (1 + annual[year + 1] / 100)
    return factors


def add_five_year_indicators(rows):
    actual = {
        (row["municipality_code"], row["year"]): row
        for row in rows
        if row["budget_stage"] == "actual"
    }
    for row in rows:
        history = (
            []
            if row["budget_stage"] != "actual"
            else [
                actual.get((row["municipality_code"], year), {})
                for year in range(row["year"] - 4, row["year"] + 1)
            ]
        )
        for key, target in (
            ("operating_balance_after_principal_czk_2025", "five_year_operating_capacity_czk_2025"),
            ("capital_expenditure_per_capita_2025", "five_year_capex_volatility_cv_pct"),
        ):
            values = [element.get(key) for element in history]
            margin = sum(values) if values and None not in values else None
            if target.endswith("pct"):
                margin = per(pstdev(values), mean(values), 100) if margin is not None else None
            row[target] = margin


def functional_expenditure(db, mapped, profiles, year, population, factor):
    db.execute("CREATE OR REPLACE TEMP TABLE finance_map (paragraph VARCHAR, category VARCHAR)")
    db.executemany("INSERT INTO finance_map VALUES (?,?)", sorted(mapped.items()))
    groups = {}
    counts = defaultdict(int)
    for row in records(
        db.execute(
            """
        SELECT d.municipality_code,m.category,
               CASE WHEN left(d.item,1)='5' THEN 'current' ELSE 'capital' END AS spending,
               count(*) AS lines,
               CASE WHEN count(*)=count(approved) THEN sum(approved) END AS approved,
               CASE WHEN count(*)=count(amended) THEN sum(amended) END AS amended,
               CASE WHEN count(*)=count(actual) THEN sum(actual) END AS actual
        FROM FINM201 d JOIN finance_map m ON d.paragraph=m.paragraph
        WHERE d.part='000200' AND d.municipality_code IN (SELECT unnest(?))
         AND NOT (starts_with(d.item, '534') OR starts_with(d.item, '636'))
        GROUP BY 1,2,3
        """,
            [list(profiles)],
        )
    ):
        key = row["municipality_code"], row["category"], row["spending"]
        counts[row["municipality_code"]] += row["lines"]
        groups[key] = row
    stated = {
        row["municipality_code"]: row
        for row in records(
            db.execute("""
                SELECT municipality_code, count(approved) AS approved,
                       count(amended) AS amended, count(actual) AS actual
                FROM FINM201 WHERE part='000200' GROUP BY municipality_code
            """)
        )
    }
    results = []
    for code in profiles:
        for category in sorted(set(mapped.values())):
            for spending in ("current", "capital"):
                group = groups.get((code, category, spending), {})
                for stage in AMOUNTS:
                    value = group.get(stage, ZERO if stated.get(code, {}).get(stage) else None)
                    real = real_value(value, factor)
                    results.append(
                        {
                            "municipality_code": code,
                            "year": year,
                            "function": category,
                            "expenditure_type": spending,
                            "budget_stage": stage,
                            "recorded_source_lines": group.get("lines", 0)
                            if code in stated
                            else None,
                            "czk_nominal": value,
                            "czk_2025": real,
                            "czk_2025_per_capita": per(real, population.get(code)),
                            "source_id": f"finm_{year}",
                            "classification_version": "1.0.0",
                        }
                    )
    return results

"""Structural checks, coverage measurements, and record-level reconciliation."""

import json
from decimal import Decimal
from pathlib import Path

from municipal_framework.cz.normalize import DATASTAT, HOUSING, MOS, UAP, label, read_csv, zip_csv


def duplicates(db):
    result = db.execute("""
        SELECT municipality_code, year, indicator, count(*) AS records
        FROM observations
        GROUP BY municipality_code, year, indicator HAVING count(*) > 1
        ORDER BY year, municipality_code, indicator LIMIT 10
    """).fetchall()
    if result:
        raise ValueError(f"Duplicate municipality-year indicators: {result}")


def records(cursor):
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def panel_checks(db, indicators):
    coverage = records(
        db.execute(
            """
        WITH expected AS (
            SELECT year, count(*) AS municipality_years FROM territories GROUP BY year
        ), available AS (
            SELECT year, indicator, count(*) AS recorded,
                   count(value) AS observed,
                   count(*) FILTER (WHERE status = 'protected') AS protected
            FROM observations GROUP BY year, indicator
        )
        SELECT year, indicator, municipality_years,
               coalesce(recorded, 0) AS recorded, coalesce(observed, 0) AS observed,
               coalesce(protected, 0) AS protected,
               municipality_years - coalesce(recorded, 0) AS missing_records
        FROM expected CROSS JOIN unnest(?) i(indicator) LEFT JOIN available USING (year, indicator)
        ORDER BY year, indicator
    """,
            [list(indicators)],
        )
    )
    discrepancies = records(
        db.execute("""
        SELECT municipality_code, year, census_break, territorial_break, accounting_basis,
               population_accounting_residual, opening_transition_residual,
               natural_change_reported - natural_change_calculated AS natural_residual,
               net_migration_reported - net_migration_calculated AS migration_residual,
               age_0_14 + age_15_64 + age_65_plus - population AS age_residual,
               completed_dwellings_mos - completed_dwellings AS housing_mos_residual,
               completed_dwellings_family + completed_dwellings_apartment
                   - completed_dwellings AS housing_component_excess
        FROM panel
        WHERE population_accounting_residual <> 0 OR opening_transition_residual <> 0
              OR housing_mos_residual <> 0 OR natural_residual <> 0
              OR migration_residual <> 0 OR age_residual <> 0 OR housing_component_excess > 0
        ORDER BY year, municipality_code
    """)
    )
    return coverage, discrepancies


def reconcile(db, paths, focus, fixtures_path):
    targets = records(
        db.execute(
            """
        SELECT municipality_code, year, indicator, source_id, source_record, raw_value,
               value, unit, source_unit
        FROM observations WHERE municipality_code = ?
        QUALIFY row_number() OVER (
            PARTITION BY indicator ORDER BY value IS NULL, year DESC
        ) <= 2
        ORDER BY indicator, year
    """,
            [focus],
        )
    )
    for source in sorted({target["source_id"] for target in targets}):
        if source.startswith("mos_"):
            original = read_csv(paths[source], MOS)
            code_column = "koduzemi"
        elif source in DATASTAT:
            fields, code_column = DATASTAT[source]
            original = read_csv(paths[source], fields)
        elif source == "housing_archive":
            original = zip_csv(paths[source], HOUSING)
            code_column = "vuzemi_kod"
        elif source == "housing_2025":
            original = zip_csv(paths[source], UAP)
            code_column = "uzemi_kod"
        else:
            raise ValueError(f"No reconciliation reader for {source}")
        pending = {
            target["source_record"]: target for target in targets if target["source_id"] == source
        }
        for record, row in original:
            if str(record) not in pending:
                continue
            target = pending.pop(str(record))
            if (row[code_column], row["rok"], row["hodnota"]) != (
                target["municipality_code"],
                str(target["year"]),
                target["raw_value"],
            ):
                raise ValueError(f"Original record disagrees with normalized record {target}")
            raw = row["hodnota"]
            expected = None if raw in ("", "i.d.") else Decimal(raw.replace(",", "."))
            if (
                expected is not None
                and target["unit"] == "hectares"
                and label(target["source_unit"]) in {"m2", "m 2"}
            ):
                expected /= 10_000
            if expected != target["value"]:
                raise ValueError(f"Original value disagrees with normalized value {target}")
            if not pending:
                break
        if pending:
            raise ValueError(f"Original records could not be located: {pending}")

    references = json.loads(Path(fixtures_path).read_text(encoding="utf-8"))
    independent = []
    for expected in references["records"]:
        value = db.execute(
            """
            SELECT value FROM observations WHERE municipality_code = ? AND year = ?
                AND indicator = ?
        """,
            [expected["municipality_code"], expected["year"], expected["indicator"]],
        ).fetchone()
        actual = None if not value or value[0] is None else float(value[0])
        outcome = (
            "unavailable"
            if actual is None
            else (
                "match"
                if abs(actual - expected["value"]) <= expected.get("tolerance", 0)
                else "disagreement"
            )
        )
        independent.append({**expected, "normalized_value": actual, "outcome": outcome})
    return {"source_row_checks": targets, "published_reference_checks": independent}

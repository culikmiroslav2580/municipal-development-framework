import csv
import hashlib
import json
import shutil
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

from municipal_framework import fiscal_scenarios
from municipal_framework.cz import rud_rules, rud_sources
from municipal_framework.cz.rud_rules import AnnexRow
from municipal_framework.profile import sha256

CODE = "111111"
OTHER = "222222"

WEIGHTS_2026 = (D("0.0280"), D("0.0932"), D("0.1515"), D("0.7273"))
STEPS_2026 = (
    (D(0), D(50), D(1)),
    (D(50), D(2000), D("1.07")),
    (D(2000), D(30000), D("1.1523")),
    (D(30000), None, D("1.3663")),
)
WEIGHTS_2025 = (D("0.03"), D("0.10"), D("0.09"), D("0.78"))
CITY_FACTORS = {
    "554782": D("4.0641"), "582786": D("2.2961"),
    "554821": D("2.2961"), "554791": D("2.2961"),
}


def _csv_text(header, rows):
    return "\n".join([",".join(header), *(",".join(map(str, row)) for row in rows)]) + "\n"


def _write_files(result_dir, files):
    result_dir.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        path = result_dir / name
        if isinstance(content, (dict, list)):
            path.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n")
        else:
            path.write_text(str(content), encoding="utf-8")


def _build_run(root, name, state, files, fingerprint):
    run_dir = root / name
    result_dir = run_dir / "results" / fingerprint
    _write_files(result_dir, files)
    inventory = {
        path.name: sha256(path)
        for path in sorted(result_dir.iterdir())
        if path.is_file()
    }
    (run_dir / "checkpoint.json").write_text(
        json.dumps(
            {
                "state": state,
                "fingerprint": fingerprint,
                "result_directory": f"results/{fingerprint}",
                "files": inventory,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return run_dir


def _base_rows():
    focus = AnnexRow(CODE, D(1000), D(5000), D(100), D(500), D(0), D(0))
    other = AnnexRow(OTHER, D(3000), D(30000), D(50), D(1000), D(0), D(0))
    return {CODE: focus, OTHER: other}


def _decree_payload(records):
    def share(row):
        return round(
            rud_rules.components(
                row,
                rud_rules.national_denominators(
                    list(records.values()),
                    city_factors=CITY_FACTORS,
                    progressive_steps=STEPS_2026,
                ),
                weights=WEIGHTS_2026,
                city_factors=CITY_FACTORS,
                progressive_steps=STEPS_2026,
            )["main_pct"],
            6,
        )

    def emp_share(row):
        return round(
            rud_rules.components(
                row,
                rud_rules.national_denominators(
                    list(records.values()),
                    city_factors=CITY_FACTORS,
                    progressive_steps=STEPS_2026,
                ),
                weights=WEIGHTS_2026,
                city_factors=CITY_FACTORS,
                progressive_steps=STEPS_2026,
            )["employment_pct"],
            6,
        )

    note = sum(
        rud_rules.progressive(row.population, STEPS_2026)
        for row in records.values()
    )
    header = [
        "Název kraje", "Název okresu", "Název obce", "Kód obce",
        "Počet obyvatel obce k 1. 1. 2026",
        "Započtená výměra katastrálních území obce k 1. 1. 2026 v hektarech",
        "Přepočtený počet dětí, žáků a studentů",
        "Koeficienty postupných přechodů",
        "Procentní podíl obce na sdílených daních",
        "Počet zaměstnanců k 1. 12. 2025",
        "Procentní podíl obce na zaměstnaneckém podílu",
    ]
    body = [header]
    for code, row in sorted(records.items()):
        body.append(
            [
                "Kraj", "Okres", "Testov" if code == CODE else "Jiná", code,
                str(row.population), str(row.area), str(row.pupils), "1.0000",
                f"{share(row):.6f}", str(row.employees), f"{emp_share(row):.6f}",
            ]
        )
    table = "<table>" + "".join(
        "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>"
        for row in body
    ) + "</table>"
    note_text = str(note).replace(".", ",")
    fragments = [
        {"xhtml": "<p>Celkové procento, kterým se obce podílejí, činí 52,789600 %.</p>"},
        {"xhtml": "<p>Tato vyhláška nabývá účinnosti dnem 1. září 2026.</p>"},
        {
            "xhtml": "<p>Pozn.: Součet násobků postupných přechodů za ostatní obce "
            f"činí {note_text}. Toto číslo je nutné použít v propočtech pro rok 2026.</p>"
        },
        {"xhtml": "<p>Vyhláška č. 511/2025 Sb., o procentním podílu, se zrušuje.</p>"},
        {"xhtml": table},
    ]
    return {
        "metadata": {"predpisCislo": "145/2026 Sb.", "castkaCislo": "145/2026"},
        "fragmenty": fragments,
    }


def _source_object(cache, content):
    data = content.encode("utf-8") if isinstance(content, str) else content
    digest = hashlib.sha256(data).hexdigest()
    objects = cache / "sha256"
    objects.mkdir(parents=True, exist_ok=True)
    (objects / digest).write_bytes(data)
    return digest


def _opening_stock_rows():
    values = {}
    for sex in ("male", "female"):
        for age in range(101):
            values[(sex, age)] = 0
    for sex in ("male", "female"):
        for age in range(6, 15):
            values[(sex, age)] = 5
    values[("male", 6)] = 15
    for sex in ("male", "female"):
        for age in range(15, 65):
            values[(sex, age)] = 6
    others = [
        (sex, age)
        for sex in ("male", "female")
        for age in list(range(0, 6)) + list(range(65, 101))
    ]
    for index, key in enumerate(others):
        values[key] = 4 if index < 48 else 3
    rows = [
        {"sex": sex, "age": age, "population": value}
        for (sex, age), value in sorted(values.items())
    ]
    assert sum(values.values()) == 1000
    return rows


def _statutory_and_legacy():
    def categories(y, dph, dppo, wage, withholding, returns):
        return {
            "dph": dph, "dppo_return": dppo, "dpfo_wage": wage,
            "dpfo_withholding": withholding, "dpfo_return": returns,
        }

    statutory = {}
    legacy = {}
    specs = {
        2024: ("580000000000", "280000000000", "200000000000", "50000000000", "15000000000"),
        2025: ("620000000000", "300000000000", "220000000000", "45000000000", "21000000000"),
    }
    for year, (dph, dppo, wage, withholding, returns) in specs.items():
        values = categories(
            year, D(dph), D(dppo), D(wage), D(withholding), D(returns)
        )
        statutory[year] = {
            "year": year,
            "complete": True,
            "last_observed_date": date(year, 12, 31),
            "reported_unit": "CZK",
            "categories_czk": values,
            "main_base_czk": sum(values.values()),
            "employment_base_czk": values["dpfo_wage"],
            "excluded_hazard_taxes_czk": {"Daň z hazardních her": D("10000000000")},
            "reported_total_shared_taxes_czk": sum(values.values()) + D("10000000000"),
        }
        # Legacy Inkasa presentation: DPH slightly lower, DPPO and withholding
        # reclassified by 5 bn CZK, combined DPPO+withholding unchanged.
        legacy_values = {
            "dph": values["dph"] - D("500000000"),
            "dppo_return": values["dppo_return"] - D("5000000000"),
            "dpfo_wage": values["dpfo_wage"],
            "dpfo_withholding": values["dpfo_withholding"] + D("5000000000"),
            "dpfo_return": values["dpfo_return"],
        }
        legacy[year] = {
            "categories_million_czk": {
                key: value / D(1_000_000) for key, value in legacy_values.items()
            },
            "main_base_million_czk": sum(legacy_values.values()) / D(1_000_000),
            "employment_base_million_czk": legacy_values["dpfo_wage"] / D(1_000_000),
            "excluded_categories_million_czk": {},
        }
    statutory[2026] = {
        "year": 2026,
        "complete": False,
        "last_observed_date": date(2026, 11, 30),
        "categories_czk": categories(
            2026, D("550000000000"), D("260000000000"), D("210000000000"),
            D("40000000000"), D("20000000000"),
        ),
        "main_base_czk": D("1080000000000"),
        "employment_base_czk": D("210000000000"),
        "excluded_hazard_taxes_czk": {},
        "reported_total_shared_taxes_czk": None,
    }
    return statutory, legacy


@pytest.fixture
def fiscal_runs(tmp_path, monkeypatch):
    runs_root = tmp_path / "runs"
    cache = tmp_path / "cache"
    municipality = {"code": CODE, "name": "Testov", "district": "Okres Test",
                    "orp_name": "ORP Test"}
    records = _base_rows()
    decree_payload = json.dumps(_decree_payload(records), ensure_ascii=False).encode(
        "utf-8"
    )
    decree_sha = _source_object(cache, decree_payload)
    act_2026_sha = _source_object(cache, "main=0.2593\nemployment=0.015\n")
    act_2025_sha = _source_object(cache, "main=0.2416\nemployment=0.015\n")
    stat_sha = _source_object(cache, b"statutory-gross-workbook")
    legacy_sha = _source_object(cache, b"legacy-inkasa-workbook")
    statutory, legacy = _statutory_and_legacy()

    def fake_parse_act(path):
        text = Path(path).read_text(encoding="utf-8")
        main = D(text.split("main=")[1].split()[0])
        employment = D(text.split("employment=")[1].split()[0])
        return {
            "main_tax_share_rate": main,
            "employment_tax_share_rate": employment,
            "weights": {
                "area": D("0.0280"), "population": D("0.0932"),
                "pupils": D("0.1515"), "progressive": D("0.7273"),
            },
            "cadastral_cap_ha_per_resident": D(10),
            "pupils_reference_day": (30, 9),
            "employees_reference_day": (1, 12),
            "included_main_tax_categories": [
                "dph", "dpfo_return", "dpfo_wage", "dpfo_withholding", "dppo_return"
            ],
            "excluded_property_tax_confirmed": True,
            "transitional_first_decree_dates": {},
        }

    monkeypatch.setattr(rud_sources, "parse_act_document", fake_parse_act)
    monkeypatch.setattr(
        rud_sources, "load_fa_statutory_gross_revenue", lambda _path: statutory
    )
    monkeypatch.setattr(rud_sources, "load_fa_tax_collections", lambda _path: legacy)

    def regime_raw(regime_id, year, weights, act_id):
        return {
            "id": regime_id,
            "allocation_year": year,
            "calculation_enabled": True,
            "weights": {
                "area": str(weights[0]), "population": str(weights[1]),
                "pupils": str(weights[2]), "progressive": str(weights[3]),
            },
            "city_factors": {key: str(value) for key, value in CITY_FACTORS.items()},
            "progressive_steps": [
                {"lower": str(lower), "upper": None if upper is None else str(upper),
                 "multiplier": str(multiplier)}
                for lower, upper, multiplier in STEPS_2026
            ],
            "act_version_id": act_id,
            "reference_dates": {
                "population": "2026-01-01", "area": "2026-01-01",
                "pupils": "2025-09-30", "employees": "2025-12-01",
            },
        }

    reg_2026 = regime_raw("rud-145-2026", 2026, WEIGHTS_2026, "act_243_2000_2026_09")
    reg_2025 = regime_raw("rud-301-2025", 2025, WEIGHTS_2025, "act_243_2000_2025")
    period_id = "rud-145-2026:2026-09-01..2026-12-15"
    rud_files = {
        "periods.csv": _csv_text(
            ["period_id", "regime_id", "allocation_year", "period_start", "period_end"],
            [[period_id, "rud-145-2026", 2026, "2026-09-01", "2026-12-15"]],
        ),
        "validation.json": {
            "status": "complete_with_limitations",
            "model_tax_base": {
                "source_id": "fa_statutory_gross_revenue",
                "source_verification": {"status": "resolved_documented_scope_differences"},
            },
            "checks": {
                period_id: {
                    "decree_number": "145/2026 Sb.",
                    "decree_source_ids": ["rud_decree_145_2026"],
                    "act_version_id": "act_243_2000_2026_09",
                    "act_validation": {"status": "validated"},
                    "annex_reconciliation": {"status": "validated"},
                    "focus_published_share": {"status": "validated"},
                    "population_crosscheck": {"status": "matched"},
                    "cadastral_area_baseline": {
                        "focus_raw_area_options_ha": [5000.0],
                        "status": "validated",
                    },
                    "modelled_revenue": {"status": "modelled"},
                }
            },
        },
        "parameters.json": {
            "municipality": municipality,
            "regimes": [reg_2026, reg_2025],
            "legal_framework": {
                "act_versions": [
                    {"id": "act_243_2000_2026_09",
                     "expected_main_tax_share_rate": 0.2593,
                     "expected_employment_tax_share_rate": 0.015},
                    {"id": "act_243_2000_2025",
                     "expected_main_tax_share_rate": 0.2416,
                     "expected_employment_tax_share_rate": 0.015},
                ]
            },
        },
        "evidence.json": {"municipality": municipality},
        "model_basis.csv": _csv_text(["period_id"], [[period_id]]),
        "sources.json": {
            "verified_objects": {
                "rud_decree_145_2026": {"sha256": decree_sha},
                "act_243_2000_2026_09": {"sha256": act_2026_sha},
                "act_243_2000_2025": {"sha256": act_2025_sha},
                "fa_statutory_gross_revenue": {"sha256": stat_sha},
                "fa_tax_collections": {"sha256": legacy_sha},
            }
        },
        "run_identity.json": {
            "request": {
                "municipality": municipality,
                "first": 2026,
                "last": 2026,
                "as_of_date": "2026-12-15",
                "periods": [{"period_id": period_id, "regime_id": "rud-145-2026"}],
            }
        },
    }
    rud_run = _build_run(runs_root, "rud-run", "complete_with_limitations", rud_files, "a" * 64)
    finance_files = {
        "annual.csv": _csv_text(
            ["municipality_code", "year", "budget_stage", "tax_revenue_czk_nominal",
             "total_revenue_czk_nominal", "operating_balance_czk_nominal"],
            [[CODE, 2025, "actual", "2000000", "3000000", "500000"]],
        ),
        "parameters.json": {"municipality": municipality},
        "validation.json": {
            "status": "complete_with_limitations",
            "price_index": {"name": "ČSÚ CPI", "base_year": 2025},
            "audit_summary": {"checked": 1},
            "population_exposure": {"source_id": "csu_population"},
            "functional_reconciliation": {"status": "reconciled"},
            "debt_metric_definition": "selected-account debt",
        },
        "evidence.json": {"municipality": municipality},
        "run_identity.json": {
            "request": {
                "municipality": municipality,
                "first": 2025,
                "last": 2025,
                "price_base_year": 2025,
                "classification": {"version": "test"},
            }
        },
    }
    finance_run = _build_run(
        runs_root, "finance-run", "complete_with_limitations", finance_files, "b" * 64
    )
    opening = _opening_stock_rows()
    projection_rows = []
    group_rows = []
    scenarios = {
        "recent": {2026: (1000, 1010, 101, 600), 2027: (1010, 1020, 102, 605),
                   2028: (1020, 1030, 103, 610), 2029: (1030, 1040, 104, 615),
                   2030: (1040, 1050, 105, 620)},
        "stress": {2026: (1000, 800, 80, 500), 2027: (800, 600, 60, 400),
                   2028: (600, 300, 40, 300), 2029: (300, 40, 20, 200),
                   2030: (40, 30, 10, 100)},
    }
    for scenario, years in scenarios.items():
        for year, (opening_pop, closing_pop, school, working) in years.items():
            projection_rows.append(
                {
                    "municipality_code": CODE, "scenario": scenario,
                    "reference_date": f"{year}-12-31",
                    "opening_population": opening_pop,
                    "closing_population": closing_pop,
                }
            )
            for group, value in (("school_6_14", school), ("working_age_15_64", working)):
                group_rows.append(
                    {
                        "municipality_code": CODE, "scenario_or_method": scenario,
                        "reference_date": f"{year}-12-31", "resolution": "policy",
                        "age_group": group, "sex": "all", "population": value,
                        "unit": "people", "status": "conditional_scenario",
                    }
                )
    demography_files = {
        "annual.csv": _csv_text(
            ["municipality_code", "year", "population"],
            [[CODE, 2025, 1000]],
        ),
        "projection.csv": _csv_text(
            ["municipality_code", "scenario", "reference_date", "opening_population",
             "closing_population"],
            [
                [row["municipality_code"], row["scenario"], row["reference_date"],
                 row["opening_population"], row["closing_population"]]
                for row in projection_rows
            ],
        ),
        "projection_groups.csv": _csv_text(
            ["municipality_code", "scenario_or_method", "reference_date", "resolution",
             "age_group", "sex", "population", "unit", "status"],
            [
                [row["municipality_code"], row["scenario_or_method"], row["reference_date"],
                 row["resolution"], row["age_group"], row["sex"], row["population"],
                 row["unit"], row["status"]]
                for row in group_rows
            ],
        ),
        "opening_stock.csv": _csv_text(
            ["sex", "age", "population"],
            [[row["sex"], row["age"], row["population"]] for row in opening],
        ),
        "scenario_parameters.json": {
            "opening_year": 2025, "end_year": 2030,
            "scenarios": {"recent": {}, "stress": {}},
            "limitations": ["synthetic fixture scenario"],
        },
        "validation.json": {"status": "complete_with_projection_limitations"},
        "evidence.json": {"municipality": municipality},
        "sources.json": {"verified_objects": {}},
        "run_identity.json": {
            "request": {
                "municipality": municipality,
                "first": 2025,
                "last": 2025,
                "horizon": 2030,
                "backtest": False,
            }
        },
    }
    demography_run = _build_run(
        runs_root, "demography-run", "complete_with_projection_limitations",
        demography_files, "c" * 64,
    )
    return {
        "tmp_path": tmp_path,
        "runs_root": runs_root,
        "cache": cache,
        "demography_run": demography_run,
        "finance_run": finance_run,
        "rud_run": rud_run,
        "records": records,
        "statutory": statutory,
        "legacy": legacy,
        "municipality": municipality,
    }


def _run_fiscal(fixture, out_name="out", **overrides):
    kwargs = dict(
        district="Okres Test",
        runs_root=fixture["runs_root"],
        out=fixture["tmp_path"] / out_name,
        cache=fixture["cache"],
        offline=True,
    )
    kwargs.update(overrides)
    return fiscal_scenarios.run("Testov", **kwargs)


def _copy_run(source_run, destination, fingerprint, changes=None, state=None):
    checkpoint = json.loads((source_run / "checkpoint.json").read_text(encoding="utf-8"))
    source_result = source_run / checkpoint["result_directory"]
    target_result = destination / "results" / fingerprint
    target_result.mkdir(parents=True, exist_ok=True)
    changes = changes or {}
    for path in sorted(source_result.iterdir()):
        if not path.is_file():
            continue
        target_path = target_result / path.name
        if path.name in changes:
            content = changes[path.name]
            if isinstance(content, (dict, list)):
                target_path.write_text(
                    json.dumps(content, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
            else:
                target_path.write_text(str(content), encoding="utf-8")
        else:
            target_path.write_bytes(path.read_bytes())
    inventory = {
        path.name: sha256(path)
        for path in sorted(target_result.iterdir())
        if path.is_file()
    }
    (destination / "checkpoint.json").write_text(
        json.dumps(
            {
                "state": state if state is not None else checkpoint["state"],
                "fingerprint": fingerprint,
                "result_directory": f"results/{fingerprint}",
                "files": inventory,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return destination


def _rewrite_run_file(run_dir, filename, content):
    checkpoint_path = run_dir / "checkpoint.json"
    checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    result_dir = run_dir / checkpoint["result_directory"]
    path = result_dir / filename
    if isinstance(content, (dict, list)):
        path.write_text(
            json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    else:
        path.write_text(str(content), encoding="utf-8")
    checkpoint["files"] = {
        item.name: sha256(item)
        for item in sorted(result_dir.iterdir())
        if item.is_file()
    }
    checkpoint_path.write_text(
        json.dumps(checkpoint, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return checkpoint


def _read_table(path):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames, list(reader)


def _table_text(fieldnames, rows):
    return _csv_text(fieldnames, [[row.get(name, "") for name in fieldnames] for row in rows])


def _make_demography_version(fixture, runs_root, name, fingerprint, opening_year, end_year):
    base_checkpoint = json.loads(
        (fixture["demography_run"] / "checkpoint.json").read_text(encoding="utf-8")
    )
    base_result = fixture["demography_run"] / base_checkpoint["result_directory"]
    municipality = fixture["municipality"]
    projection_rows = []
    group_rows = []
    for scenario in ("recent", "stress"):
        for year in range(opening_year + 1, end_year + 1):
            projection_rows.append(
                [CODE, scenario, f"{year}-12-31", 1000, 1000]
            )
            for group, value in (("school_6_14", 100), ("working_age_15_64", 500)):
                group_rows.append(
                    [
                        CODE,
                        scenario,
                        f"{year}-12-31",
                        "policy",
                        group,
                        "all",
                        value,
                        "people",
                        "conditional_scenario",
                    ]
                )
    files = {
        "annual.csv": _csv_text(
            ["municipality_code", "year", "population"], [[CODE, opening_year, 1000]]
        ),
        "projection.csv": _csv_text(
            [
                "municipality_code",
                "scenario",
                "reference_date",
                "opening_population",
                "closing_population",
            ],
            projection_rows,
        ),
        "projection_groups.csv": _csv_text(
            [
                "municipality_code",
                "scenario_or_method",
                "reference_date",
                "resolution",
                "age_group",
                "sex",
                "population",
                "unit",
                "status",
            ],
            group_rows,
        ),
        "opening_stock.csv": (base_result / "opening_stock.csv").read_text(encoding="utf-8"),
        "scenario_parameters.json": {
            "opening_year": opening_year,
            "end_year": end_year,
            "scenarios": {"recent": {}, "stress": {}},
            "limitations": ["synthetic fixture scenario"],
        },
        "validation.json": {"status": "complete_with_projection_limitations"},
        "evidence.json": {"municipality": municipality},
        "sources.json": {"verified_objects": {}},
        "run_identity.json": {
            "request": {
                "municipality": municipality,
                "first": opening_year,
                "last": opening_year,
                "horizon": end_year,
                "backtest": False,
            }
        },
    }
    return _build_run(
        runs_root,
        name,
        "complete_with_projection_limitations",
        files,
        fingerprint,
    )


def _make_finance_version(fixture, runs_root, name, fingerprint, last_year=2026, markers=True):
    municipality = fixture["municipality"]
    validation = {
        "status": "complete_with_limitations",
        "price_index": {"name": "ČSÚ CPI", "base_year": last_year},
    }
    if markers:
        validation.update(
            {
                "audit_summary": {"checked": 1},
                "population_exposure": {"source_id": "csu_population"},
                "functional_reconciliation": {"status": "reconciled"},
                "debt_metric_definition": "selected-account debt",
            }
        )
    files = {
        "annual.csv": _csv_text(
            [
                "municipality_code",
                "year",
                "budget_stage",
                "tax_revenue_czk_nominal",
                "total_revenue_czk_nominal",
                "operating_balance_czk_nominal",
            ],
            [[CODE, last_year, "actual", "2000000", "3000000", "500000"]],
        ),
        "parameters.json": {"municipality": municipality},
        "validation.json": validation,
        "evidence.json": {"municipality": municipality},
        "run_identity.json": {
            "request": {
                "municipality": municipality,
                "first": last_year,
                "last": last_year,
                "price_base_year": last_year,
                "classification": {"version": "test"},
            }
        },
    }
    return _build_run(
        runs_root, name, "complete_with_limitations", files, fingerprint
    )


def _make_rud_reference_version(fixture, runs_root, name, fingerprint, reference_year):
    checkpoint = json.loads(
        (fixture["rud_run"] / "checkpoint.json").read_text(encoding="utf-8")
    )
    result_dir = fixture["rud_run"] / checkpoint["result_directory"]
    parameters = json.loads((result_dir / "parameters.json").read_text(encoding="utf-8"))
    for regime in parameters["regimes"]:
        regime["reference_dates"]["population"] = f"{reference_year}-01-01"
    identity = json.loads((result_dir / "run_identity.json").read_text(encoding="utf-8"))
    identity["request"]["first"] = reference_year
    identity["request"]["last"] = reference_year
    return _copy_run(
        fixture["rud_run"],
        runs_root / name,
        fingerprint,
        changes={"parameters.json": parameters, "run_identity.json": identity},
    )


def test_fiscal_auto_resolves_dependencies_and_writes_required_outputs(fiscal_runs):
    checkpoint, reused = _run_fiscal(fiscal_runs)
    assert reused is False
    assert checkpoint["state"] == "complete_with_limitations"
    destination = fiscal_runs["tmp_path"] / "out" / checkpoint["result_directory"]
    for name in fiscal_scenarios.REQUIRED_OUTPUT_FILES:
        assert (destination / name).is_file()
    validation = json.loads((destination / "validation.json").read_text(encoding="utf-8"))
    assert validation["status"] == "complete_with_limitations"
    assert validation["dependencies"]["demography"]["selected"]["fingerprint"] == "c" * 64
    assert validation["dependencies"]["finance"]["selected"]["fingerprint"] == "b" * 64
    assert validation["dependencies"]["rud"]["selected"]["fingerprint"] == "a" * 64
    assert validation["tax_base_year"] == 2025
    assert validation["legislation"]["selected_regime_id"] == "rud-145-2026"
    assert validation["legislation"]["guaranteed_future_regime"] is False
    assert validation["tax_base_source_verification"]["status"] == (
        "resolved_documented_scope_differences"
    )
    assert validation["baseline"]["official_annex_share_validated"] is True
    assert validation["web_publication"] == "not_implemented"
    assert validation["publication_approval"] == "pending"
    evidence = json.loads((destination / "evidence.json").read_text(encoding="utf-8"))
    kinds = {finding["kind"] for finding in evidence["findings"]}
    assert {"conditional_scenario", "constant_population_baseline",
            "conditional_sensitivity"} <= kinds
    assert any(
        finding["effect_type"] == "legislative"
        for finding in evidence["findings"]
        if finding["kind"] == "conditional_sensitivity"
    )
    assert any(
        finding["effect_type"] == "macroeconomic"
        for finding in evidence["findings"]
        if finding["kind"] == "conditional_sensitivity"
    )


def test_fiscal_recalculates_full_rud_share_not_marginal_extrapolation(fiscal_runs):
    checkpoint, _ = _run_fiscal(fiscal_runs, out_name="nonlinear")
    destination = fiscal_runs["tmp_path"] / "nonlinear" / checkpoint["result_directory"]
    annual = list(csv.DictReader((destination / "annual.csv").open(encoding="utf-8")))
    baseline = list(
        csv.DictReader((destination / "constant_population_baseline.csv").open(encoding="utf-8"))
    )
    base_share = D(baseline[0]["statutory_share_pct"])
    row_2030 = next(
        row for row in annual
        if row["scenario"] == "stress" and row["year"] == "2030"
    )
    projected_share = D(row_2030["statutory_share_pct"])
    # Direct full recomputation from the complete baseline annex records.
    rows = dict(fiscal_runs["records"])
    focus = rows[CODE]
    rows[CODE] = AnnexRow(
        code=CODE,
        population=D("40"),
        area=D("400"),
        pupils=D("20"),
        employees=D("500"),
        share_pct=focus.share_pct,
        employment_share_pct=focus.employment_share_pct,
    )
    denominators = rud_rules.national_denominators(
        list(rows.values()), city_factors=CITY_FACTORS, progressive_steps=STEPS_2026
    )
    expected = rud_rules.components(
        rows[CODE],
        denominators,
        weights=WEIGHTS_2026,
        city_factors=CITY_FACTORS,
        progressive_steps=STEPS_2026,
    )
    assert projected_share == pytest.approx(expected["main_pct"], rel=D("1e-12"))
    # One-resident marginal extrapolation is not equal to the full recalculation.
    plus_one = rud_rules.components(
        AnnexRow(CODE, D(1001), D(5000), D(100), D(500), D(0), D(0)),
        rud_rules.national_denominators(
            [
                AnnexRow(CODE, D(1001), D(5000), D(100), D(500), D(0), D(0)),
                rows[OTHER],
            ],
            city_factors=CITY_FACTORS,
            progressive_steps=STEPS_2026,
        ),
        weights=WEIGHTS_2026,
        city_factors=CITY_FACTORS,
        progressive_steps=STEPS_2026,
    )["main_pct"]
    marginal_per_resident = plus_one - base_share
    linear_extrapolation = base_share + marginal_per_resident * D(-960)
    assert projected_share != pytest.approx(linear_extrapolation, rel=D("1e-3"))
    assert D(row_2030["employment_revenue_czk"]) >= 0


def test_fiscal_constant_baseline_annual_cumulative_and_effect_separation(fiscal_runs):
    checkpoint, _ = _run_fiscal(fiscal_runs, out_name="effects")
    destination = fiscal_runs["tmp_path"] / "effects" / checkpoint["result_directory"]
    annual = list(csv.DictReader((destination / "annual.csv").open(encoding="utf-8")))
    baseline = list(
        csv.DictReader((destination / "constant_population_baseline.csv").open(encoding="utf-8"))
    )
    sensitivity = list(
        csv.DictReader((destination / "sensitivity.csv").open(encoding="utf-8"))
    )
    effects = list(
        csv.DictReader((destination / "effects_summary.csv").open(encoding="utf-8"))
    )
    horizon = list(
        csv.DictReader((destination / "horizon_summary.csv").open(encoding="utf-8"))
    )
    assert [row["year"] for row in baseline] == [
        "2026", "2027", "2028", "2029", "2030"
    ]
    assert len({row["statutory_share_pct"] for row in baseline}) == 1
    recent = [row for row in annual if row["scenario"] == "recent"]
    assert len(recent) == 5
    assert D(recent[0]["annual_difference_vs_constant_population_czk"]) == 0
    running = D(0)
    for row in recent:
        running += D(row["annual_difference_vs_constant_population_czk"])
        assert D(row["cumulative_difference_vs_constant_population_czk"]) == pytest.approx(
            running
        )
    assert D(recent[-1]["cumulative_difference_vs_constant_population_czk"]) > 0
    stress = [row for row in annual if row["scenario"] == "stress"]
    assert D(stress[-1]["cumulative_difference_vs_constant_population_czk"]) < 0
    dimensions = {row["sensitivity_dimension"] for row in sensitivity}
    assert {
        "tax_base_real_growth", "legislation", "school_criterion", "employment"
    } <= dimensions
    macro_plus = next(
        row for row in sensitivity
        if row["scenario"] == "recent" and row["year"] == "2030"
        and row["sensitivity_dimension"] == "tax_base_real_growth"
        and "+1" in row["assumption_value"]
    )
    macro_minus = next(
        row for row in sensitivity
        if row["scenario"] == "recent" and row["year"] == "2030"
        and row["sensitivity_dimension"] == "tax_base_real_growth"
        and "-1" in row["assumption_value"]
    )
    assert D(macro_plus["effect_vs_core_czk"]) > 0
    assert D(macro_minus["effect_vs_core_czk"]) < 0
    legislation = next(
        row for row in sensitivity
        if row["scenario"] == "recent" and row["year"] == "2026"
        and row["sensitivity_dimension"] == "legislation"
    )
    assert D(legislation["effect_vs_core_czk"]) != 0
    assert "not a legal forecast" in legislation["note"].lower()
    school = next(
        row for row in sensitivity
        if row["scenario"] == "stress" and row["year"] == "2030"
        and row["sensitivity_dimension"] == "school_criterion"
    )
    assert D(school["effect_vs_core_czk"]) != 0
    employment = next(
        row for row in sensitivity
        if row["scenario"] == "recent" and row["year"] == "2030"
        and row["sensitivity_dimension"] == "employment"
    )
    assert D(employment["effect_vs_core_czk"]) != 0
    types = {row["effect_type"] for row in effects}
    assert {"demographic", "legislative", "macroeconomic"} <= types
    assert any(row["scenario"] == "constant_population_baseline" for row in horizon)
    recent_horizon = next(row for row in horizon if row["scenario"] == "recent")
    assert recent_horizon["legislative_assumption_status"] == (
        "hypothetical_not_guaranteed_future_law"
    )
    base_types = {row["effect_type"] for row in effects if row["scenario"] == "recent"}
    assert {"demographic", "legislative", "macroeconomic", "school_criterion_sensitivity",
            "employment_assumption_sensitivity"} <= base_types
    comparison = list(
        csv.DictReader((destination / "tax_base_comparison.csv").open(encoding="utf-8"))
    )
    dph = [row for row in comparison if row["category"] == "dph"]
    assert dph and all("documented_dph_scope_difference" in row["resolution"] for row in dph)
    combined = [
        row for row in comparison if row["category"] == "dppo_plus_withholding"
    ]
    assert combined and all(
        D(row["difference_statutory_minus_legacy_czk"]) == 0 for row in combined
    )


def test_tax_base_comparison_detects_unresolved_scope_mismatch():
    statutory = {
        2025: {
            "complete": True,
            "categories_czk": {
                "dph": D("100"), "dppo_return": D("100"), "dpfo_wage": D("100"),
                "dpfo_withholding": D("100"), "dpfo_return": D("100"),
            },
            "excluded_hazard_taxes_czk": {},
        }
    }
    legacy = {
        2025: {
            "categories_million_czk": {
                "dph": D("0.0001"), "dppo_return": D("0.0001"),
                "dpfo_wage": D("0.0001"), "dpfo_withholding": D("0.0001"),
                "dpfo_return": D("0.0001"),
            }
        }
    }
    comparison = rud_sources.compare_tax_bases(legacy, statutory)
    assert comparison["status"] == "resolved_documented_scope_differences"
    legacy[2025]["categories_million_czk"]["dpfo_wage"] = D("0.0002")
    unresolved = rud_sources.compare_tax_bases(legacy, statutory)
    assert unresolved["status"] == "unresolved_mismatch"
    assert unresolved["unresolved_mismatches"]

    # A combined DPPO + withholding invariant break is unresolved even if the
    # individual lines happen to offset differently.
    legacy[2025]["categories_million_czk"] = {
        "dph": D("0.0001"), "dppo_return": D("0.0001"),
        "dpfo_wage": D("0.0001"), "dpfo_withholding": D("0.0001"),
        "dpfo_return": D("0.0001"),
    }
    statutory[2025]["categories_czk"]["dppo_return"] = D("102")
    combined_break = rud_sources.compare_tax_bases(legacy, statutory)
    assert combined_break["status"] == "unresolved_mismatch"
    assert any(
        row["category"] == "dppo_plus_withholding"
        and row["resolution"] == "unresolved_combined_invariant_mismatch"
        for row in combined_break["unresolved_mismatches"]
    )

    # An implausibly large VAT difference is not silently accepted as documented.
    statutory[2025]["categories_czk"]["dppo_return"] = D("100")
    legacy[2025]["categories_million_czk"]["dph"] = D("0.0002")
    vat_break = rud_sources.compare_tax_bases(legacy, statutory)
    assert vat_break["status"] == "unresolved_mismatch"
    assert any(
        row["category"] == "dph" and row["resolution"] == "unresolved_statutory_scope_mismatch"
        for row in vat_break["unresolved_mismatches"]
    )


def test_fiscal_checkpoint_reuse_offline_reproducibility_and_tamper(fiscal_runs):
    checkpoint_a, _ = _run_fiscal(fiscal_runs, out_name="offline-a")
    checkpoint_b, _ = _run_fiscal(fiscal_runs, out_name="offline-b")
    assert checkpoint_a["fingerprint"] == checkpoint_b["fingerprint"]
    assert checkpoint_a["files"] == checkpoint_b["files"]
    reused, reused_flag = _run_fiscal(fiscal_runs, out_name="offline-a")
    assert reused_flag is True
    assert reused["fingerprint"] == checkpoint_a["fingerprint"]
    destination = (
        fiscal_runs["tmp_path"] / "offline-a" / checkpoint_a["result_directory"]
    )
    (destination / "annual.csv").write_text("tampered\n", encoding="utf-8")
    fresh, fresh_flag = _run_fiscal(fiscal_runs, out_name="offline-a")
    assert fresh_flag is False


def test_fiscal_rejects_rud_run_without_resolved_tax_base_verification(fiscal_runs):
    run_dir = fiscal_runs["rud_run"]
    checkpoint_path = run_dir / "checkpoint.json"
    checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    result_dir = run_dir / checkpoint["result_directory"]
    validation_path = result_dir / "validation.json"
    validation = json.loads(validation_path.read_text(encoding="utf-8"))
    validation["model_tax_base"]["source_verification"] = {"status": "unavailable"}
    validation_path.write_text(json.dumps(validation), encoding="utf-8")
    checkpoint["files"]["validation.json"] = sha256(validation_path)
    checkpoint_path.write_text(json.dumps(checkpoint), encoding="utf-8")
    with pytest.raises(ValueError, match="statutory tax-base comparison"):
        _run_fiscal(fiscal_runs, out_name="bad-rud-verification")


def test_fiscal_raw_area_uncertainty_bounds_are_preserved():
    focus = AnnexRow(CODE, D(1000), D(10000), D(100), D(500), D(0), D(0))
    low, high, status = fiscal_scenarios._focus_area_range(focus, [], D(1200))
    assert status == "uncertain_raw_area_unavailable_on_cap"
    assert low == D(10000) and high == D(12000)
    low, high, status = fiscal_scenarios._focus_area_range(focus, [], D(800))
    assert status == "cap_binding_decrease_exact"
    assert low == high == D(8000)
    low, high, status = fiscal_scenarios._focus_area_range(focus, [D(10500)], D(1200))
    assert status == "official_cadastral_area"
    assert low == high == D(10500)


def test_fiscal_outputs_inside_runs_root_do_not_change_hashes(fiscal_runs):
    first, _ = _run_fiscal(
        fiscal_runs, out_name="nested-a", out=fiscal_runs["runs_root"] / "fiscal-a"
    )
    second, _ = _run_fiscal(
        fiscal_runs, out_name="nested-b", out=fiscal_runs["runs_root"] / "fiscal-b"
    )
    assert first["fingerprint"] == second["fingerprint"]
    assert first["files"] == second["files"]
    destination_a = (
        fiscal_runs["runs_root"] / "fiscal-a" / first["result_directory"]
    )
    destination_b = (
        fiscal_runs["runs_root"] / "fiscal-b" / second["result_directory"]
    )
    validation = json.loads(
        (destination_b / "validation.json").read_text(encoding="utf-8")
    )
    assert all(
        "fiscal-a" not in str(item)
        for item in validation["dependencies"]["rejected_candidates"]
    )
    baseline = list(
        csv.DictReader(
            (destination_a / "constant_population_baseline.csv").open(encoding="utf-8")
        )
    )
    assert D(baseline[0]["counted_area_ha_upper"]) == D(
        baseline[0]["counted_area_ha_lower"]
    )
    assert D(baseline[0]["counted_area_ha_upper"]) > 1


def test_fiscal_dependency_resolution_rejects_tampered_run_and_uses_explicit(fiscal_runs):
    # A tampered result file invalidates a run candidate.
    result_dir = fiscal_runs["finance_run"] / "results" / ("b" * 64)
    (result_dir / "annual.csv").write_text("tampered\n", encoding="utf-8")
    with pytest.raises(ValueError, match="No validated reusable finance run"):
        _run_fiscal(fiscal_runs, out_name="bad-finance")
    # Restore the run, then add an older valid demography run and verify explicit
    # selection can override deterministic auto selection.
    finance_files = {
        "annual.csv": _csv_text(
            ["municipality_code", "year", "budget_stage", "tax_revenue_czk_nominal",
             "total_revenue_czk_nominal", "operating_balance_czk_nominal"],
            [[CODE, 2025, "actual", "2000000", "3000000", "500000"]],
        ),
        "parameters.json": {"municipality": fiscal_runs["municipality"]},
        "validation.json": {
            "status": "complete_with_limitations",
            "price_index": {"name": "ČSÚ CPI", "base_year": 2025},
            "audit_summary": {"checked": 1},
            "population_exposure": {"source_id": "csu_population"},
            "functional_reconciliation": {"status": "reconciled"},
            "debt_metric_definition": "selected-account debt",
        },
        "evidence.json": {"municipality": fiscal_runs["municipality"]},
        "run_identity.json": {
            "request": {
                "municipality": fiscal_runs["municipality"],
                "first": 2025,
                "last": 2025,
                "price_base_year": 2025,
                "classification": {"version": "test"},
            }
        },
    }
    _write_files(result_dir, finance_files)
    checkpoint_path = fiscal_runs["finance_run"] / "checkpoint.json"
    cp = json.loads(checkpoint_path.read_text())
    cp["files"] = {
        path.name: sha256(path) for path in sorted(result_dir.iterdir()) if path.is_file()
    }
    checkpoint_path.write_text(json.dumps(cp), encoding="utf-8")
    checkpoint, _ = _run_fiscal(fiscal_runs, out_name="explicit")
    destination = fiscal_runs["tmp_path"] / "explicit" / checkpoint["result_directory"]
    validation = json.loads((destination / "validation.json").read_text(encoding="utf-8"))
    assert validation["dependencies"]["finance"]["selected"]["fingerprint"] == "b" * 64
    report = (destination / "report.md").read_text(encoding="utf-8")
    assert "Podmíněné fiskální důsledky" in report
    assert "Ověření daňového základu" in report
    assert "hypothetical_not_guaranteed_future_law" in report or "podmíněný" in report


def test_s1_rejects_conflicting_validation_status_and_bad_identity(fiscal_runs):
    checkpoint = json.loads(
        (fiscal_runs["finance_run"] / "checkpoint.json").read_text(encoding="utf-8")
    )
    validation_path = (
        fiscal_runs["finance_run"]
        / checkpoint["result_directory"]
        / "validation.json"
    )
    validation = json.loads(validation_path.read_text(encoding="utf-8"))
    validation["status"] = "validation_failed"
    _rewrite_run_file(fiscal_runs["finance_run"], "validation.json", validation)
    with pytest.raises(ValueError, match="validation status 'validation_failed' is not accepted"):
        _run_fiscal(fiscal_runs, out_name="conflict-status")


def test_s1_rejects_inventory_and_identity_mismatches(fiscal_runs):
    result_dir = (
        fiscal_runs["finance_run"]
        / json.loads((fiscal_runs["finance_run"] / "checkpoint.json").read_text()) [
            "result_directory"
        ]
    )
    (result_dir / "unlisted.txt").write_text("extra\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Run checkpoint inventory differs"):
        _run_fiscal(fiscal_runs, out_name="inventory-mismatch")

    # Remove the unlisted file and break the run identity municipality instead.
    (result_dir / "unlisted.txt").unlink()
    identity = json.loads((result_dir / "run_identity.json").read_text(encoding="utf-8"))
    identity["request"]["municipality"]["code"] = "999999"
    _rewrite_run_file(fiscal_runs["finance_run"], "run_identity.json", identity)
    with pytest.raises(ValueError, match="Run identity municipality code differs"):
        _run_fiscal(fiscal_runs, out_name="identity-mismatch")


def test_s1_finance_vintage_prefers_supported_contract_not_fingerprint(fiscal_runs):
    older = _make_finance_version(
        fiscal_runs,
        fiscal_runs["runs_root"],
        "finance-old-contract",
        "f" * 64,
        last_year=2025,
        markers=False,
    )
    assert older.is_dir()
    checkpoint, _ = _run_fiscal(fiscal_runs, out_name="finance-vintage")
    destination = (
        fiscal_runs["tmp_path"] / "finance-vintage" / checkpoint["result_directory"]
    )
    validation = json.loads((destination / "validation.json").read_text(encoding="utf-8"))
    assert validation["dependencies"]["finance"]["selected"]["fingerprint"] == "b" * 64
    alternatives = validation["dependencies"]["decisions"]["finance"][
        "alternatives_considered"
    ]
    by_fingerprint = {item["fingerprint"]: item for item in alternatives}
    assert by_fingerprint["b" * 64]["selected"] is True
    assert by_fingerprint["f" * 64]["selected"] is False
    assert by_fingerprint["b" * 64]["contract_score"] > by_fingerprint["f" * 64][
        "contract_score"
    ]


def test_s1_horizon_selection_prefers_recent_opening_and_flags_stale(fiscal_runs):
    _make_demography_version(
        fiscal_runs, fiscal_runs["runs_root"], "demography-older-longer", "7" * 64,
        2025, 2035,
    )
    _make_demography_version(
        fiscal_runs, fiscal_runs["runs_root"], "demography-newer-short", "8" * 64,
        2026, 2028,
    )
    _make_finance_version(
        fiscal_runs, fiscal_runs["runs_root"], "finance-2026", "9" * 64,
        last_year=2026, markers=True,
    )
    _make_rud_reference_version(
        fiscal_runs, fiscal_runs["runs_root"], "rud-2027", "e" * 64, 2027
    )
    checkpoint, _ = _run_fiscal(fiscal_runs, out_name="recent-horizon", to=2028)
    destination = (
        fiscal_runs["tmp_path"] / "recent-horizon" / checkpoint["result_directory"]
    )
    validation = json.loads((destination / "validation.json").read_text(encoding="utf-8"))
    assert validation["dependencies"]["demography"]["selected"]["fingerprint"] == "8" * 64
    assert validation["dependencies"]["rud"]["selected"]["fingerprint"] == "e" * 64
    assert validation["first_fiscal_year"] == 2027
    assert validation["last_fiscal_year"] == 2028
    assert validation["tax_base_source_verification"]["status"] == (
        "resolved_documented_scope_differences"
    )
    annual = list(csv.DictReader((destination / "annual.csv").open(encoding="utf-8")))
    assert sorted({int(row["year"]) for row in annual}) == [2027, 2028]

    stale_checkpoint, _ = _run_fiscal(fiscal_runs, out_name="stale-horizon", to=2035)
    stale_destination = (
        fiscal_runs["tmp_path"] / "stale-horizon" / stale_checkpoint["result_directory"]
    )
    stale_validation = json.loads(
        (stale_destination / "validation.json").read_text(encoding="utf-8")
    )
    assert stale_validation["dependencies"]["demography"]["selected"][
        "fingerprint"
    ] == "7" * 64
    assert stale_validation["dependencies"]["decisions"]["demography"][
        "stale_opening_year"
    ] is True
    assert "stale_demography_opening_year_selected" in stale_validation["limitations"]
    assert any(
        issue["check"] == "stale_demography_opening_year_selected"
        for issue in stale_validation["issues"]
    )


def test_s1_rejects_incompatible_finance_and_rud_periods(fiscal_runs):
    incompatible_finance = _make_finance_version(
        fiscal_runs,
        fiscal_runs["runs_root"],
        "finance-2024",
        "d" * 64,
        last_year=2024,
        markers=True,
    )
    with pytest.raises(ValueError, match="Explicit finance run is incompatible"):
        _run_fiscal(
            fiscal_runs,
            out_name="bad-finance-period",
            finance_run=incompatible_finance,
        )
    incompatible_rud = _make_rud_reference_version(
        fiscal_runs, fiscal_runs["runs_root"], "rud-2025-reference", "c" * 64, 2025
    )
    with pytest.raises(ValueError, match="Explicit RUD run is incompatible"):
        _run_fiscal(
            fiscal_runs,
            out_name="bad-rud-period",
            rud_run=incompatible_rud,
        )


def test_s2_tax_base_comparison_coverage_states():
    statutory, legacy = _statutory_and_legacy()
    empty = rud_sources.compare_tax_bases({}, statutory)
    assert empty["status"] == "unavailable_no_comparable_years"
    assert empty["comparison_checked"] is False
    assert empty["years_compared"] == []
    assert empty["complete_statutory_years"] == [2024, 2025]
    assert empty["missing_statutory_years"] == [2024, 2025]

    partial = rud_sources.compare_tax_bases({2024: legacy[2024]}, statutory)
    assert partial["status"] == "partial_documented_scope_differences"
    assert partial["years_compared"] == [2024]
    assert partial["missing_statutory_years"] == [2025]

    full = rud_sources.compare_tax_bases(legacy, statutory)
    assert full["status"] == "resolved_documented_scope_differences"
    assert full["years_compared"] == [2024, 2025]
    assert full["missing_statutory_years"] == []


def test_s2_fiscal_requires_selected_tax_base_year_comparison(fiscal_runs, monkeypatch):
    legacy = fiscal_runs["legacy"]
    monkeypatch.setattr(
        rud_sources,
        "load_fa_tax_collections",
        lambda _path: {2024: legacy[2024]},
    )
    with pytest.raises(ValueError, match="Fiscal scenario validation failed"):
        _run_fiscal(fiscal_runs, out_name="partial-missing-base")
    results_root = fiscal_runs["tmp_path"] / "partial-missing-base" / "results"
    destination = next(results_root.iterdir())
    validation = json.loads((destination / "validation.json").read_text(encoding="utf-8"))
    evidence = json.loads((destination / "evidence.json").read_text(encoding="utf-8"))
    assert validation["status"] == "validation_failed"
    assert validation["tax_base_source_verification"]["status"] == (
        "partial_documented_scope_differences"
    )
    assert validation["tax_base"]["comparison_base_year_covered"] is False
    assert any(
        issue["check"] == "tax_base_base_year_not_compared"
        for issue in validation["issues"]
    )
    assert evidence["status"] == "validation_failed"
    assert evidence["consumption_contract"]["usable"] is False
    assert validation["consumption_contract"]["usable"] is False
    assert evidence["findings"]
    assert all(finding["status"] == "rejected" for finding in evidence["findings"])
    assert all("numeric_status" in finding for finding in evidence["findings"])


def test_s2_partial_comparison_covering_base_year_is_explicit(fiscal_runs, monkeypatch):
    legacy = fiscal_runs["legacy"]
    monkeypatch.setattr(
        rud_sources,
        "load_fa_tax_collections",
        lambda _path: {2025: legacy[2025]},
    )
    checkpoint, _ = _run_fiscal(fiscal_runs, out_name="partial-covered-base")
    destination = (
        fiscal_runs["tmp_path"] / "partial-covered-base" / checkpoint["result_directory"]
    )
    validation = json.loads((destination / "validation.json").read_text(encoding="utf-8"))
    assert validation["status"] == "complete_with_limitations"
    assert validation["tax_base_source_verification"]["status"] == (
        "partial_documented_scope_differences"
    )
    assert validation["tax_base"]["comparison_base_year_covered"] is True
    assert any(
        issue["check"] == "legacy_tax_base_comparison_partial_base_year_covered"
        for issue in validation["issues"]
    )
    assert "partial_legacy_tax_base_comparison_base_year_covered" in validation[
        "limitations"
    ]


def test_s3_sensitivity_inputs_are_actual_and_recomputable(fiscal_runs):
    checkpoint, _ = _run_fiscal(fiscal_runs, out_name="sensitivity-inputs")
    destination = (
        fiscal_runs["tmp_path"] / "sensitivity-inputs" / checkpoint["result_directory"]
    )
    rows = list(csv.DictReader((destination / "sensitivity.csv").open(encoding="utf-8")))
    school = next(
        row
        for row in rows
        if row["scenario"] == "recent"
        and row["year"] == "2030"
        and row["sensitivity_dimension"] == "school_criterion"
    )
    employment = next(
        row
        for row in rows
        if row["scenario"] == "recent"
        and row["year"] == "2030"
        and row["sensitivity_dimension"] == "employment"
    )
    assert D(school["school_input"]) == D("100")
    assert D(school["core_school_input"]) == D("104")
    assert D(employment["employees_input"]) == D("512.5")
    assert D(employment["core_employees_input"]) == D("500")

    for row in (school, employment):
        records = dict(fiscal_runs["records"])
        focus = records[CODE]
        alternative = AnnexRow(
            CODE,
            D(row["population_input"]),
            focus.area,
            D(row["school_input"]),
            D(row["employees_input"]),
            D(0),
            D(0),
        )
        records[CODE] = alternative
        components = rud_rules.components(
            alternative,
            rud_rules.national_denominators(
                list(records.values()),
                city_factors=CITY_FACTORS,
                progressive_steps=STEPS_2026,
            ),
            weights=WEIGHTS_2026,
            city_factors=CITY_FACTORS,
            progressive_steps=STEPS_2026,
        )
        assert D(row["statutory_share_pct"]) == pytest.approx(
            components["main_pct"], rel=D("1e-12")
        )
        expected_main = (
            components["main_pct"]
            / D(100)
            * D(row["main_tax_share_rate"])
            * D(row["main_tax_base_czk"])
        )
        expected_employment = (
            components["employment_pct"]
            / D(100)
            * D(row["employment_tax_share_rate"])
            * D(row["employment_tax_base_czk"])
        )
        assert D(row["main_revenue_czk"]) == pytest.approx(expected_main, rel=D("1e-12"))
        assert D(row["employment_revenue_czk"]) == pytest.approx(
            expected_employment, rel=D("1e-12")
        )
        assert D(row["total_revenue_czk"]) == pytest.approx(
            expected_main + expected_employment, rel=D("1e-12")
        )
        assert D(row["effect_vs_core_czk"]) == pytest.approx(
            D(row["total_revenue_czk"]) - D(row["core_total_revenue_czk"]), rel=D("1e-12")
        )
        assert row["legislation_regime_id"] == "rud-145-2026"
        assert row["legislation_parameters_reference"]
        assert row["tax_base_year"] == "2025"


def test_s3_evidence_ids_are_unique_and_traceable_for_signed_and_fractional_rates(
    fiscal_runs,
):
    checkpoint, _ = _run_fiscal(
        fiscal_runs,
        out_name="evidence-ids",
        tax_base_growth=[-1.0, -0.5, -0.25, 0.1234567, 0.1234568, 0.25, 0.5, 1.0],
    )
    destination = (
        fiscal_runs["tmp_path"] / "evidence-ids" / checkpoint["result_directory"]
    )
    evidence = json.loads((destination / "evidence.json").read_text(encoding="utf-8"))
    findings = evidence["findings"]
    ids = [finding["id"] for finding in findings]
    assert len(ids) == len(set(ids))
    macro = [
        finding
        for finding in findings
        if finding["kind"] == "conditional_sensitivity"
        and finding["effect_type"] == "macroeconomic"
        and finding["scenario"] == "recent"
    ]
    values = {finding["assumption_value"] for finding in macro}
    assert any("+1" in value for value in values)
    assert any("-1" in value for value in values)
    assert any("+0.25" in value for value in values)
    assert any("-0.25" in value for value in values)
    assert any("+0.1234567" in value for value in values)
    assert any("+0.1234568" in value for value in values)
    assert len({finding["id"] for finding in macro}) == len(macro)
    effects = list(
        csv.DictReader((destination / "effects_summary.csv").open(encoding="utf-8"))
    )
    expected_trace = {
        (
            row["scenario"],
            row["effect_type"],
            row["assumption_value"],
        )
        for row in effects
        if row["effect_type"] != "demographic"
    }
    actual_trace = {
        (
            finding["scenario"],
            finding["effect_type"],
            finding["assumption_value"],
        )
        for finding in findings
        if finding["kind"] == "conditional_sensitivity"
    }
    assert actual_trace == expected_trace
    for finding in findings:
        if finding["kind"] == "conditional_sensitivity":
            assert finding["traceability"]["summary_file"] == "effects_summary.csv"
            assert finding["traceability"]["scenario"] == finding["scenario"]


def test_s4_middle_year_missing_and_all_unavailable_do_not_fake_bounds(fiscal_runs):
    demography_result = (
        fiscal_runs["demography_run"]
        / json.loads(
            (fiscal_runs["demography_run"] / "checkpoint.json").read_text()
        )["result_directory"]
    )
    fieldnames, rows = _read_table(demography_result / "projection_groups.csv")
    missing_one = [
        row
        for row in rows
        if not (
            row["scenario_or_method"] == "recent"
            and row["reference_date"].startswith("2027-")
            and row["age_group"] == "working_age_15_64"
        )
    ]
    _rewrite_run_file(
        fiscal_runs["demography_run"],
        "projection_groups.csv",
        _table_text(fieldnames, missing_one),
    )
    checkpoint, _ = _run_fiscal(fiscal_runs, out_name="missing-middle-year")
    destination = (
        fiscal_runs["tmp_path"]
        / "missing-middle-year"
        / checkpoint["result_directory"]
    )
    sensitivity = list(
        csv.DictReader((destination / "sensitivity.csv").open(encoding="utf-8"))
    )
    unavailable = next(
        row
        for row in sensitivity
        if row["scenario"] == "recent"
        and row["year"] == "2028"
        and row["sensitivity_dimension"] == "employment"
    )
    assert unavailable["status"] == "unavailable"
    assert unavailable["effect_vs_core_czk"] == ""
    effects = list(
        csv.DictReader((destination / "effects_summary.csv").open(encoding="utf-8"))
    )
    group = next(
        row
        for row in effects
        if row["scenario"] == "recent"
        and row["effect_type"] == "employment_assumption_sensitivity"
    )
    assert group["coverage_status"] == "partial"
    assert group["cumulative_status"] == "partial_unavailable"
    assert group["years_unavailable"] == "2028"
    assert group["cumulative_effect_czk"] == ""
    assert group["cumulative_effect_lower_czk"] == ""
    assert group["cumulative_effect_upper_czk"] == ""
    assert group["partial_cumulative_effect_lower_czk"] != ""
    assert group["partial_cumulative_effect_upper_czk"] != ""
    assert group["status"] == "partial_unavailable"
    evidence = json.loads((destination / "evidence.json").read_text(encoding="utf-8"))
    finding = next(
        item
        for item in evidence["findings"]
        if item["kind"] == "conditional_sensitivity"
        and item["scenario"] == "recent"
        and item["effect_type"] == "employment_assumption_sensitivity"
    )
    assert finding["status"] == "partial_unavailable"
    assert finding["value"] is None
    assert finding["value_lower"] is None and finding["value_upper"] is None
    assert finding["partial_cumulative_effect_lower_czk"] is not None
    report = (destination / "report.md").read_text(encoding="utf-8")
    employment_lines = [
        line
        for line in report.splitlines()
        if "| recent | employment_assumption_sensitivity |" in line
    ]
    assert employment_lines
    assert "—" in employment_lines[0]
    assert "partial_unavailable" in employment_lines[0]

    all_missing = [
        row
        for row in rows
        if not (
            row["scenario_or_method"] == "recent"
            and row["age_group"] == "working_age_15_64"
        )
    ]
    _rewrite_run_file(
        fiscal_runs["demography_run"],
        "projection_groups.csv",
        _table_text(fieldnames, all_missing),
    )
    stock_fields, stock_rows = _read_table(demography_result / "opening_stock.csv")
    moved = sum(
        int(row["population"])
        for row in stock_rows
        if 15 <= int(row["age"]) < 65
    )
    for row in stock_rows:
        if 15 <= int(row["age"]) < 65:
            row["population"] = "0"
    for row in stock_rows:
        if row["sex"] == "female" and row["age"] == "0":
            row["population"] = str(int(row["population"]) + moved)
            break
    _rewrite_run_file(
        fiscal_runs["demography_run"],
        "opening_stock.csv",
        _table_text(stock_fields, stock_rows),
    )
    checkpoint_all, _ = _run_fiscal(fiscal_runs, out_name="all-unavailable")
    destination_all = (
        fiscal_runs["tmp_path"] / "all-unavailable" / checkpoint_all["result_directory"]
    )
    effects_all = list(
        csv.DictReader((destination_all / "effects_summary.csv").open(encoding="utf-8"))
    )
    group_all = next(
        row
        for row in effects_all
        if row["scenario"] == "recent"
        and row["effect_type"] == "employment_assumption_sensitivity"
    )
    assert group_all["coverage_status"] == "unavailable"
    assert group_all["cumulative_status"] == "unavailable"
    assert group_all["cumulative_effect_czk"] == ""
    assert group_all["cumulative_effect_lower_czk"] == ""
    assert group_all["cumulative_effect_upper_czk"] == ""
    assert group_all["partial_cumulative_effect_czk"] == ""
    assert group_all["partial_cumulative_effect_lower_czk"] == ""
    assert group_all["partial_cumulative_effect_upper_czk"] == ""
    assert group_all["status"] == "unavailable"
    evidence_all = json.loads(
        (destination_all / "evidence.json").read_text(encoding="utf-8")
    )
    finding_all = next(
        item
        for item in evidence_all["findings"]
        if item["kind"] == "conditional_sensitivity"
        and item["scenario"] == "recent"
        and item["effect_type"] == "employment_assumption_sensitivity"
    )
    assert finding_all["status"] == "unavailable"
    assert finding_all["value"] is None
    assert finding_all["partial_cumulative_effect_lower_czk"] is None


def test_s4_bounded_middle_year_propagates_to_cumulative_horizon_and_evidence(
    fiscal_runs, monkeypatch
):
    original = fiscal_scenarios._focus_area_range

    def bounded_once(focus_row, raw_area_options, population):
        if D(population) == D("1010"):
            return D("5000"), D("5200"), "uncertain_raw_area_unavailable_on_cap"
        return original(focus_row, raw_area_options, population)

    monkeypatch.setattr(fiscal_scenarios, "_focus_area_range", bounded_once)
    checkpoint, _ = _run_fiscal(fiscal_runs, out_name="bounded-middle")
    destination = (
        fiscal_runs["tmp_path"] / "bounded-middle" / checkpoint["result_directory"]
    )
    annual = list(csv.DictReader((destination / "annual.csv").open(encoding="utf-8")))
    recent = [row for row in annual if row["scenario"] == "recent"]
    row_2027 = next(row for row in recent if row["year"] == "2027")
    row_2030 = next(row for row in recent if row["year"] == "2030")
    assert row_2027["status"] == "bounded_uncertain_raw_area"
    assert row_2027["cumulative_status"] == "bounded_uncertain_raw_area"
    assert row_2030["status"] == "exact"
    assert row_2030["cumulative_status"] == "bounded_uncertain_raw_area"
    assert row_2030["cumulative_difference_vs_constant_population_czk"] == ""
    assert D(row_2030["cumulative_difference_vs_constant_population_lower_czk"]) < D(
        row_2030["cumulative_difference_vs_constant_population_upper_czk"]
    )
    horizon = list(
        csv.DictReader((destination / "horizon_summary.csv").open(encoding="utf-8"))
    )
    recent_horizon = next(row for row in horizon if row["scenario"] == "recent")
    assert recent_horizon["status"] == "bounded_uncertain_raw_area"
    assert recent_horizon["final_year_status"] == "exact"
    assert recent_horizon["cumulative_demographic_effect_czk"] == ""
    assert recent_horizon["final_statutory_share_pct"] != ""
    assert recent_horizon["final_statutory_share_pct_lower"] == (
        recent_horizon["final_statutory_share_pct_upper"]
    )
    evidence = json.loads((destination / "evidence.json").read_text(encoding="utf-8"))
    finding = next(
        item
        for item in evidence["findings"]
        if item["id"] == "FISCAL-DEMOGRAPHIC-CUMULATIVE-recent"
    )
    assert finding["status"] == "bounded_uncertain_raw_area"
    assert finding["final_year_status"] == "exact"
    assert finding["value"] is None
    assert finding["value_lower"] is not None and finding["value_upper"] is not None
    report = (destination / "report.md").read_text(encoding="utf-8")
    assert "bounded_uncertain_raw_area" in report


def test_s5_requested_horizon_clips_projection_and_rejects_early_to(fiscal_runs):
    full_checkpoint, _ = _run_fiscal(fiscal_runs, out_name="full-horizon")
    short_checkpoint, _ = _run_fiscal(fiscal_runs, out_name="short-horizon", to=2027)
    assert short_checkpoint["fingerprint"] != full_checkpoint["fingerprint"]
    destination = (
        fiscal_runs["tmp_path"] / "short-horizon" / short_checkpoint["result_directory"]
    )
    annual = list(csv.DictReader((destination / "annual.csv").open(encoding="utf-8")))
    assert sorted({int(row["year"]) for row in annual}) == [2026, 2027]
    baseline = list(
        csv.DictReader(
            (destination / "constant_population_baseline.csv").open(encoding="utf-8")
        )
    )
    assert [int(row["year"]) for row in baseline] == [2026, 2027]
    validation = json.loads((destination / "validation.json").read_text(encoding="utf-8"))
    assert validation["requested_to"] == 2027
    assert validation["last_fiscal_year"] == 2027
    assert validation["horizon_clipped_to_requested_to"] is True
    report = (destination / "report.md").read_text(encoding="utf-8")
    assert "--to 2027" in report
    with pytest.raises(ValueError, match="precedes first fiscal year"):
        _run_fiscal(fiscal_runs, out_name="too-early", to=2024)


def test_s6_analytical_identity_is_normalized_and_execution_metadata_is_separate(
    fiscal_runs, tmp_path
):
    offline_checkpoint, _ = _run_fiscal(
        fiscal_runs, out_name="mode-offline", offline=True
    )
    online_checkpoint, _ = _run_fiscal(
        fiscal_runs, out_name="mode-online", offline=False
    )
    assert offline_checkpoint["analytical_fingerprint"] == (
        online_checkpoint["analytical_fingerprint"]
    )
    assert offline_checkpoint["analytical_files"] == online_checkpoint["analytical_files"]
    assert offline_checkpoint["artifact_fingerprint"] != (
        online_checkpoint["artifact_fingerprint"]
    )
    changed = {
        name
        for name in offline_checkpoint["files"]
        if offline_checkpoint["files"][name] != online_checkpoint["files"][name]
    }
    assert changed == {"execution.json"}
    offline_dir = (
        tmp_path / "mode-offline" / offline_checkpoint["result_directory"]
    )
    online_dir = tmp_path / "mode-online" / online_checkpoint["result_directory"]
    offline_execution = json.loads((offline_dir / "execution.json").read_text())
    online_execution = json.loads((online_dir / "execution.json").read_text())
    assert offline_execution["analytical_fingerprint"] == (
        online_execution["analytical_fingerprint"]
    )
    assert offline_execution["invocation"]["offline"] is True
    assert online_execution["invocation"]["offline"] is False

    auto_checkpoint, _ = _run_fiscal(fiscal_runs, out_name="auto-selection")
    explicit_checkpoint, _ = _run_fiscal(
        fiscal_runs,
        out_name="explicit-selection",
        demography_run=fiscal_runs["demography_run"],
        finance_run=fiscal_runs["finance_run"],
        rud_run=fiscal_runs["rud_run"],
    )
    assert auto_checkpoint["analytical_fingerprint"] == (
        explicit_checkpoint["analytical_fingerprint"]
    )
    assert auto_checkpoint["analytical_files"] == explicit_checkpoint["analytical_files"]
    assert auto_checkpoint["artifact_fingerprint"] != (
        explicit_checkpoint["artifact_fingerprint"]
    )
    explicit_execution = json.loads(
        (
            tmp_path
            / "explicit-selection"
            / explicit_checkpoint["result_directory"]
            / "execution.json"
        ).read_text()
    )
    assert explicit_execution["invocation"]["demography_run"] is not None

    copied_runs = tmp_path / "workspace-copy" / "runs"
    copied_cache = tmp_path / "workspace-copy" / "cache"
    shutil.copytree(fiscal_runs["runs_root"], copied_runs)
    shutil.copytree(fiscal_runs["cache"], copied_cache)
    copied_checkpoint, _ = _run_fiscal(
        fiscal_runs,
        out_name="equivalent-path",
        runs_root=copied_runs,
        cache=copied_cache,
    )
    assert copied_checkpoint["analytical_fingerprint"] == (
        auto_checkpoint["analytical_fingerprint"]
    )
    assert copied_checkpoint["analytical_files"] == auto_checkpoint["analytical_files"]
    assert copied_checkpoint["artifact_fingerprint"] != (
        auto_checkpoint["artifact_fingerprint"]
    )

    first_reuse, _ = _run_fiscal(fiscal_runs, out_name="reuse-mode", offline=True)
    second_reuse, reused_flag = _run_fiscal(
        fiscal_runs, out_name="reuse-mode", offline=False
    )
    assert reused_flag is True
    assert first_reuse["analytical_fingerprint"] == second_reuse["analytical_fingerprint"]
    assert first_reuse["analytical_files"] == second_reuse["analytical_files"]
    assert first_reuse["artifact_fingerprint"] != second_reuse["artifact_fingerprint"]
    reused_execution = json.loads(
        (
            tmp_path / "reuse-mode" / second_reuse["result_directory"] / "execution.json"
        ).read_text()
    )
    assert reused_execution["invocation"]["offline"] is False

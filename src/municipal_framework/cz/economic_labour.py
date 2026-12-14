"""Normalize municipal MOS, RES and labour-office returns."""

from collections import defaultdict

from municipal_framework.cz.economic_census import DATE01, DATE11, DATE21, complete_sum, ratio
from municipal_framework.cz.economic_io import Record, rows

MOS_LABOUR = {
    "500020": ("registered_unemployment_share", "pct"),
    "501000": ("registered_applicants", "person"),
    "505000": ("registered_vacancies_municipal_archive", "post"),
    "506000": ("available_applicants", "person"),
}
MOS_CENSUS = {
    2001: (DATE01, {"400910": "resident_employed", "400920": "census_unemployed"}),
    2011: (
        DATE11,
        {
            "410402": "resident_employed_mos_check",
            "410406": "census_unemployed",
            "410413": "resident_agriculture",
            "410414": "resident_industry_be",
            "410415": "resident_construction",
            "410416": "resident_trade",
            "410417": "resident_transport",
            "410418": "resident_property_and_professional",
            "410419": "resident_public_administration",
            "410420": "resident_education",
            "410421": "resident_health_and_social_care",
            "410422": "resident_other_sector",
            "410423": "resident_unknown_sector",
        },
    ),
    2021: (DATE21, {"420422": "resident_industry_be_mos_check"}),
}
LABOUR_BASIS = "registered_applicant_residence"
RES_BASIS = "registered_seat"


def mos(paths, scope, records, db):
    schema = {r["kodukaz"]: r for r in rows(paths["mos_indicators"])}
    required = set(MOS_LABOUR) | {"160100"}
    required.update(key for _, codebook in MOS_CENSUS.values() for key in codebook)
    if not required <= schema.keys():
        raise ValueError(f"MOS economic codebook changed: {required - schema.keys()}")
    observed, labels = {}, {}
    sources = [str(paths[f"mos_{year}"]) for year in range(2000, 2026)]
    sql = """
        SELECT CAST(rok AS INTEGER),koduzemi,kodukaz,hodnota
        FROM read_csv(?, header=true, all_varchar=true, delim=',')
        WHERE koduzemi IN (SELECT unnest(?)) AND kodukaz IN (SELECT unnest(?))
        ORDER BY 1, 2, 3
    """
    for year, code, series, raw in db.execute(
        sql, [sources, sorted(scope), sorted(required)]
    ).fetchall():
        value = Record.number(raw)
        source = f"mos_{year}"
        label = schema[series]["nazev"]
        date = f"{year}-12-31"
        if series == "160100":
            if year == 2025:
                labels["mos_2025_register_placeholder"] = {
                    "excluded_source_indicator": "160100",
                    "verified_by": "res_2025",
                    "reason": "zero stock placeholders in benchmark; use independent RES product",
                }
                continue
            metric, unit, basis = "registered_subjects_mos", "entity", RES_BASIS
        elif series in MOS_LABOUR:
            metric, unit = MOS_LABOUR[series]
            basis = "labour_office_legacy_municipal_area" if series == "505000" else LABOUR_BASIS
        else:
            census = MOS_CENSUS.get(year)
            if not census or series not in census[1]:
                continue
            date, names = census
            metric, unit, basis = names[series], "person", "census_resident"
        if value is not None and value < 0:
            raise ValueError(f"Negative MOS observation {year}/{code}/{series}")
        records.add(
            code,
            date,
            metric,
            value,
            source,
            f"{year}/{code}/{series}",
            unit=unit,
            basis=basis,
            label=label,
        )
        observed[year, code, metric] = value
    for code in sorted(scope):
        total = observed.get((2011, code, "resident_employed_mos_check"))
        unknown = observed.get((2011, code, "resident_unknown_sector"))
        industry = observed.get((2011, code, "resident_industry_be"))
        if total is None:
            continue
        records.add(
            code,
            DATE11,
            "resident_industry_be_share_known_sector",
            ratio(industry, total - unknown if unknown is not None else None),
            "mos_2011",
            "410414 / (410402 minus 410423)",
            unit="pct",
            basis="known_resident_sector",
        )
    for r in rows(paths["nez24_check"], zipped=True):
        if r["obdobi"] != "20241231" or r["uzemi_cis"] != "43" or r["uzemi_kod"] not in scope:
            continue
        metric = {
            "NEZ0001": "available_applicants",
            "NEZ0004": "registered_unemployment_share",
            "NEZ0007": "registered_applicants",
        }.get(r["vuk"])
        if metric is not None:
            code = r["uzemi_kod"]
            tolerance = 0.051 if metric.endswith("share") else 0
            records.check(
                f"mos_dec2024_{metric}",
                code,
                observed.get((2024, code, metric)),
                Record.number(r["hodnota"]),
                tolerance,
            )
    coverage = defaultdict(set)
    for year, code, metric in observed:
        if observed[year, code, metric] is not None:
            coverage[metric].add(year)
    return {
        **labels,
        "observed_mos_years_by_indicator": {k: sorted(v) for k, v in coverage.items()},
    }


def res(paths, scope, records):
    area_types = {"43": "municipality", "65": "administrative_district_orp"}
    observed_levels = defaultdict(set)
    registered, active = {}, {}
    for year in range(2021, 2026):
        source = f"res_{year}"
        for r in rows(paths[source], zipped=True):
            code, geography = r["vuzemi_kod"], r["vuzemi_cis"]
            if not r["casref"].endswith("12-31"):
                continue
            observed_levels[source].add(geography)
            if geography != "43" or code not in scope:
                continue
            dimension = r["odvetvi_kod"] or None
            if r["aktivita_kod"] not in ("", "1") or r["stapro_kod"] != "4958":
                raise ValueError("Unexpected RES activity or indicator")
            metric = (
                "subjects_detected_activity_res"
                if r["aktivita_kod"] == "1"
                else "registered_subjects_res"
            )
            if dimension:
                metric += "_by_sector"
                dimension = f"{r['odvetvi_cis']}:{dimension}"
            count = Record.integer(r["hodnota"])
            records.add(
                code,
                r["casref"],
                metric,
                count,
                source,
                r["idhod"],
                unit="entity",
                basis=RES_BASIS,
                dimension=dimension,
                label=r["odvetvi_txt"] or None,
            )
            if not dimension:
                groups = active if r["aktivita_kod"] else registered
                groups[code, r["casref"]] = count
    for (code, date), n in sorted(registered.items()):
        estimated = active.get((code, date))
        if None not in (n, estimated) and estimated > n:
            records.check("res_active_not_above_registered", code, estimated, n)
        records.add(
            code,
            date,
            "share_register_detected_activity",
            ratio(estimated, n),
            f"res_{date[:4]}",
            "4958; activity=1 / all activities; sector aggregate",
            basis=RES_BASIS,
            unit="pct",
        )
    return {
        key: sorted(area_types.get(code, code) for code in codes)
        for key, codes in observed_levels.items()
    }


def mpsv(paths, scope, records, db):
    schema = {"M", "Ž"}
    groups = defaultdict(dict)
    for line, r in enumerate(rows(paths["mpsv_address_data"], delimiter=";"), 2):
        code, date, sex = r["obec_kod"], r["rozhodne_datum"], r["uchazec_pohlavi"]
        if code not in scope or date > "2025-12-31":
            continue
        if sex in groups[code, date] or sex not in schema:
            raise ValueError(f"Unexpected MPSV sex category or duplicate {code}/{date}/{sex}")
        groups[code, date][sex] = line, r
    fields = {
        "resident_age_15_64_mpsv": "pocet_obyvatel_vek_15_64",
        "available_applicants": "pocet_uchazeci_dosazitelni_trvala",
        "registered_applicants": "pocet_uchazeci_v_evidenci_trvala",
        "available_applicants_contact_address": "pocet_uchazeci_dosazitelni_kontaktni",
        "registered_applicants_contact_address": "pocet_uchazeci_v_evidenci_kontaktni",
    }
    for (code, date), members in sorted(groups.items()):
        complete = set(members) == schema
        ref = ";".join(str(line) for line, _ in members.values())
        values = {
            k: complete_sum(Record.integer(r[field]) for _, r in members.values())
            if complete
            else None
            for k, field in fields.items()
        }
        for metric, basis in (
            ("available_applicants", LABOUR_BASIS),
            ("available_applicants_contact_address", "registered_applicant_contact_address"),
        ):
            values[metric.replace("available_applicants", "registered_unemployment_share")] = ratio(
                values[metric],
                values["resident_age_15_64_mpsv"],
            )
            for sex, (line, row) in members.items():
                source_rate = Record.number(
                    row["pno" if basis == LABOUR_BASIS else "pno_kontaktni"]
                )
                expected = ratio(
                    Record.integer(row[fields[metric]]),
                    Record.integer(row[fields["resident_age_15_64_mpsv"]]),
                    scale=1,
                )
                if source_rate is not None and expected is not None:
                    records.check(
                        f"mpsv_address_rate_{date}_{sex}_{basis}",
                        code,
                        expected,
                        source_rate,
                        1e-10,
                    )
        for metric, value in values.items():
            basis = (
                "registered_applicant_contact_address"
                if "contact_address" in metric
                else LABOUR_BASIS
            )
            records.add(
                code,
                date,
                metric,
                value,
                "mpsv_address_data",
                ref,
                basis=basis,
                unit="pct" if "share" in metric else "person",
            )
    query = """
        SELECT rozhodne_datum,kod_okres_pobocky_up,okres_pobocky_up,
               CASE WHEN count(volna_mista_rozhodne_datum) = count(*)
                    THEN sum(CAST(volna_mista_rozhodne_datum as INTEGER)) END
        FROM read_csv(?,header=true,all_varchar=true,delim=';')
        WHERE rozhodne_datum BETWEEN '2025-01-01' AND '2025-12-31'
        GROUP BY 1,2,3 ORDER BY 1,2
    """
    national = defaultdict(list)
    for date, code, name, value in db.execute(
        query, [str(paths["mpsv_vacancies_data"])]
    ).fetchall():
        if not code:
            raise ValueError("Vacancies row has an unmapped reporting office district")
        national[date].append(value)
        records.add(
            code,
            date,
            "registered_vacancies",
            value,
            "mpsv_vacancies_data",
            f"{date}/{code}/volna_mista_rozhodne_datum",
            basis="labour_office_branch_district",
            name=name,
            level="labour_office_district",
            unit="post",
        )
    for date, observations in sorted(national.items()):
        total = complete_sum(observations)
        if date == "2025-12-31":
            records.check("mpsv_vacancies_2025_dec_release", "19", total, 87422)
        records.add(
            "19",
            date,
            "registered_vacancies",
            total,
            "mpsv_vacancies_data",
            f"{date}/all branching districts",
            basis="labour_office_branch_district_sum",
            name="Czechia",
            level="country",
            unit="post",
        )

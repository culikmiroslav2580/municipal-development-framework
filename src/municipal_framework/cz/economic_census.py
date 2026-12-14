"""Standardize census workplace, commuting and resident-employment evidence."""

from collections import defaultdict

from municipal_framework.cz.economic_io import Record, rows, xls_rows

LOCATIONS = {
    "0_na_adrese_OP": "at_residence",
    "1_meziobecni": "domestic_between_municipalities",
    "2_zahranici": "abroad",
    "3_v_ramci_obce": "elsewhere_in_home_municipality",
    "4_bez_staleho_mista": "no_fixed_place",
    "99_nezjisteno": "unknown_place",
}
PLACE_CODES = {
    "": "resident_employed",
    "11": "work_at_residence",
    "57": "work_elsewhere_local",
    "2": "work_other_municipality_same_district",
    "51": "work_other_district_same_region",
    "55": "work_other_region",
    "54": "work_abroad",
    "8": "work_no_fixed_place",
    "99": "work_place_unknown",
}
DATE21 = "2021-03-26"
DATE11 = "2011-03-26"
DATE01 = "2001-03-01"
OL = "500496"
FLOW_COLUMNS = (
    "census_date",
    "origin_code",
    "destination_code",
    "destination_source_code",
    "origin_name_source",
    "destination_name_source",
    "location_kind",
    "work_people",
    "education_people",
    "combined_people",
    "daily_combined_people",
    "daily_work_people",
    "scope",
    "source_id",
    "source_row",
)


def ratio(num, denom, scale=100):
    return num * scale / denom if num is not None and denom else None


def complete_sum(values):
    values = list(values)
    return sum(values) if all(value is not None for value in values) else None


def flow_record(
    date,
    origin,
    destination,
    origin_name,
    destination_name,
    kind,
    work,
    school,
    combined,
    daily_combined,
    daily_work,
    scope,
    source,
    row,
    destination_source=None,
):
    return dict(
        zip(
            FLOW_COLUMNS,
            (
                date,
                origin,
                destination,
                destination_source or destination,
                origin_name,
                destination_name,
                kind,
                work,
                school,
                combined,
                daily_combined,
                daily_work,
                scope,
                source,
                row,
            ),
            strict=True,
        )
    )


def read_2021_flows(path, scope, codes):
    output = []
    sent, received, special = defaultdict(list), defaultdict(list), defaultdict(dict)
    seen = set()
    for pos, r in enumerate(rows(path), 2):
        origin, dest, kind = r["op_obec_kod"], r["doj_obec_kod"], LOCATIONS[r["lokalizace"]]
        if origin not in scope and dest not in scope:
            continue
        key = origin, dest, kind
        if key in seen:
            raise ValueError(f"Duplicated commuting cell {key}")
        seen.add(key)
        count_fields = ("prace", "skola", "celkova", "celkova_denni")
        work, school, combined, daily = (Record.integer(r[f"dojizdka_{k}"]) for k in count_fields)
        if all(v is not None for v in (work, school, combined)) and work + school != combined:
            raise ValueError(f"Work and school do not reconcile in OD row {pos}")
        if daily is not None and combined is not None and daily > combined:
            raise ValueError(f"Daily commuting exceeds total in OD row {pos}")
        domestic = kind == "domestic_between_municipalities"
        local = kind in ("at_residence", "elsewhere_in_home_municipality")
        if origin not in codes or ((domestic or local) and dest not in codes):
            raise ValueError(f"Unknown census geography {key}")
        if (domestic and origin == dest) or (local and origin != dest):
            raise ValueError(f"Inter- and intramunicipal row mismatch {key}")
        normalized = flow_record(
            DATE21,
            origin,
            dest if domestic or local else None,
            r["op_obec"],
            r["doj_obec"],
            kind,
            work,
            school,
            combined,
            daily,
            None,
            "published_census_matrix",
            "sldb21_od",
            pos,
            dest,
        )
        output.append(normalized)
        if domestic:
            sent[origin].append(normalized)
            received[dest].append(normalized)
        elif origin in scope:
            special[origin][kind] = normalized
    return output, sent, received, special


def amounts_2021(paths, scope, records):
    places, industry = {}, defaultdict(dict)
    sources = (
        ("sldb21_place", "pracoviste", "workplace"),
        ("sldb21_school_place", "skola", "schoolplace"),
        ("sldb21_industry", "odvetvi", "resident_employment"),
        ("sldb21_work_mode", "prostredek", "journey_to_work"),
        ("sldb21_school_mode", "prostredek", "journey_to_education"),
    )
    for source, field, basis in sources:
        selected = set()
        for row in rows(paths[source]):
            code, level = row["uzemi_kod"], row["uzemi_cis"]
            national = source == "sldb21_industry" and (level, code) == ("97", "19")
            if not (national or (level == "43" and code in scope)) or row["pohlavi_kod"]:
                continue
            category = row[field + "_kod"]
            key = code, category
            if key in selected:
                raise ValueError(f"Duplicated {source} {key}")
            selected.add(key)
            value = Record.integer(row["hodnota"])
            metric = {
                "workplace": PLACE_CODES.get(category),
                "schoolplace": "resident_students_by_school_place",
                "resident_employment": "resident_employed_by_sector",
                "journey_to_work": "work_main_transport_mode",
                "journey_to_education": "education_main_transport_mode",
            }[basis]
            if metric is None:
                raise ValueError(f"Unknown workplace-place category {category}")
            if basis == "workplace":
                places[code, metric] = value
            if basis == "resident_employment":
                industry[code][category] = value
            records.add(
                code,
                DATE21,
                metric,
                value,
                source,
                row["idhod"],
                basis=basis,
                dimension=category or None if basis != "workplace" else None,
                label=row[field + "_txt"] or None,
                level="country" if national else "municipality",
            )
    return places, industry


def commuting_indicators(places, sent, received, special, code):
    employed = places.get((code, "resident_employed"))
    domestic_reference = complete_sum(
        places.get((code, key))
        for key in (
            "work_other_municipality_same_district",
            "work_other_district_same_region",
            "work_other_region",
        )
    )
    inbound, outbound = received[code], sent[code]
    domestic = complete_sum(r["work_people"] for r in outbound)
    domestic = domestic if outbound or domestic_reference == 0 else None
    local = complete_sum(
        places.get((code, key))
        for key in (
            "work_at_residence",
            "work_elsewhere_local",
        )
    )
    abroad = places.get((code, "work_abroad"))
    outside = complete_sum((domestic, abroad))
    arrivals = complete_sum(r["work_people"] for r in inbound) if employed is not None else None
    school_out = (
        complete_sum(r["education_people"] for r in outbound) if employed is not None else None
    )
    school_in = (
        complete_sum(r["education_people"] for r in inbound) if employed is not None else None
    )
    ol_flow = next((r["work_people"] for r in outbound if r["destination_code"] == OL), None)
    if (
        ol_flow is None
        and domestic is not None
        and not any(r["destination_code"] == OL for r in outbound)
    ):
        ol_flow = 0 if code != OL else None
    locations = special[code]
    return (
        {
            "work_inbound_domestic": arrivals,
            "work_outbound_domestic": domestic,
            "work_outbound_including_abroad": outside,
            "work_balance_domestic": arrivals - domestic
            if None not in (arrivals, domestic)
            else None,
            "work_balance_with_abroad_outbound": (
                arrivals - outside if None not in (arrivals, outside) else None
            ),
            "workplace_workers_identified": complete_sum((local, arrivals)),
            "work_outside_share_of_employed": ratio(outside, employed),
            "work_self_containment_known_fixed_place": ratio(local, complete_sum((local, outside))),
            "work_olomouc_destination": ol_flow,
            "work_olomouc_share_domestic_outbound": ratio(ol_flow, domestic),
            "education_inbound_domestic": school_in,
            "education_outbound_domestic": school_out,
            "education_balance_domestic": (
                school_in - school_out if None not in (school_in, school_out) else None
            ),
        },
        domestic_reference,
        locations,
    )


def census21(paths, scope, all_codes, records):
    flows, sent, received, special = read_2021_flows(paths["sldb21_od"], scope, all_codes)
    places, industry = amounts_2021(paths, scope, records)
    for code in sorted(scope):
        if (code, "resident_employed") not in places:
            continue
        metrics, reference, locations = commuting_indicators(places, sent, received, special, code)
        for key, value in metrics.items():
            records.add(
                code,
                DATE21,
                key,
                value,
                "sldb21_od",
                "origin and/or destination municipality code",
                unit="pct" if "share" in key or "containment" in key else "person",
                basis="usual_residence_and_identified_workplace",
                additional_source="sldb21_place",
            )
        records.check(
            "sldb21_municipal_outbound_work", code, metrics["work_outbound_domestic"], reference
        )
        for kind, field in (
            ("at_residence", "work_at_residence"),
            ("elsewhere_in_home_municipality", "work_elsewhere_local"),
            ("abroad", "work_abroad"),
            ("unknown_place", "work_place_unknown"),
            ("no_fixed_place", "work_no_fixed_place"),
        ):
            actual = locations.get(kind, {}).get("work_people")
            records.check(f"sldb21_{kind}", code, actual, places.get((code, field)))
    national = industry["19"]
    sectors = tuple("ABCDEFGHIJKLMNOPQRSTU")
    national_total = complete_sum(national.get(c) for c in sectors)
    national_c = ratio(national.get("C"), national_total, scale=1)
    for code, composition in sorted(industry.items()):
        known = complete_sum(composition.get(c) for c in sectors)
        level = "country" if code == "19" else "municipality"
        manufacturing = ratio(composition.get("C"), known)
        for metric, value, unit in (
            ("resident_manufacturing_share_known_sector", manufacturing, "pct"),
            (
                "resident_industry_be_share_known_sector",
                ratio(complete_sum(composition.get(c) for c in "BCDE"), known),
                "pct",
            ),
            (
                "resident_manufacturing_location_quotient",
                ratio(manufacturing, national_c, scale=0.01),
                "ratio",
            ),
            (
                "resident_sector_concentration_hhi",
                sum((composition[c] / known) ** 2 for c in sectors) if known else None,
                "ratio",
            ),
        ):
            records.add(
                code,
                DATE21,
                metric,
                value,
                "sldb21_industry",
                "NACE A–U and X by geography",
                level=level,
                unit=unit,
                basis="known_resident_sector",
            )
        if level == "municipality":
            records.check(
                "sldb21_sector_resident_employed",
                code,
                complete_sum(
                    (
                        known,
                        composition.get("X"),
                    )
                ),
                places.get((code, "resident_employed")),
            )
    return flows


def historical(paths, scope, crosswalk, records):
    flows = []
    layouts = {
        "sldb01_work_cities": (
            DATE01,
            0,
            {
                1: "workplace_accounting_resident_base",
                2: "work_inbound_published",
                3: "work_inbound_daily",
                4: "work_outbound_published",
                5: "work_outbound_daily",
                6: "work_balance_published",
                8: "occupied_workplaces_published",
            },
        ),
        "sldb01_school_totals": (
            DATE01,
            0,
            {
                1: "education_inbound_published",
                4: "education_outbound_published",
                7: "education_balance_published",
            },
        ),
        "sldb11_totals": (
            DATE11,
            1,
            {
                2: "workplace_accounting_resident_base",
                4: "work_inbound_published",
                6: "work_inbound_daily",
                7: "education_inbound_published",
                8: "work_outbound_published",
                10: "work_outbound_daily",
                11: "education_outbound_published",
                12: "work_balance_published",
                14: "occupied_workplaces_published",
            },
        ),
    }
    for source, (date, label_col, layout) in layouts.items():
        by_excel_row = dict(xls_rows(paths[source]))
        for row_index, (code, name) in crosswalk[source].items():
            row = by_excel_row[row_index]
            if row[label_col].strip() != name:
                raise ValueError(f"Historical table {source}, row {row_index}: changed geography")
            values = {key: Record.integer(row[i], historical=True) for i, key in layout.items()}
            for metric, value in values.items():
                records.add(
                    code,
                    date,
                    metric,
                    value,
                    source,
                    row_index,
                    basis="published_census_commuting_universe",
                )
            if "work_balance_published" in values:
                inbound, outbound = (
                    values["work_inbound_published"],
                    values["work_outbound_published"],
                )
                accounting_base = values["workplace_accounting_resident_base"]
                difference = inbound - outbound
                records.check(
                    f"{source}_balance", code, difference, values["work_balance_published"]
                )
                records.check(
                    f"{source}_occupied_workplaces",
                    code,
                    accounting_base + difference,
                    values["occupied_workplaces_published"],
                )
                records.add(
                    code,
                    date,
                    "work_outside_share_of_commuting_accounting_base",
                    ratio(outbound, accounting_base),
                    source,
                    row_index,
                    unit="pct",
                    basis="published_census_commuting_universe",
                )
    usual_residence = {}
    for source, layout in (
        (
            "sldb11_out",
            {
                "vse9131": "work_local_travellers_only",
                "vse9141": "work_other_municipality_same_district",
                "vse9151": "work_other_district_same_region",
                "vse9161": "work_other_region",
                "vse9171": "work_abroad",
                "vse91101": "education_outbound_published_all_municipalities",
            },
        ),
        ("sldb11_population", {"vse6121": "resident_employed"}),
    ):
        for index, row in enumerate(rows(paths[source], encoding="cp1250", zipped=True), 2):
            code = row["uzkod"]
            if row["uzcis"] != "43" or code not in scope:
                continue
            values = {
                name: Record.integer(row[key], historical=True) for key, name in layout.items()
            }
            for metric, value in values.items():
                records.add(code, DATE11, metric, value, source, index, basis="usual_residence")
            usual_residence[code, source] = (index, values)
            if source == "sldb11_out":
                extra = complete_sum(
                    values[key]
                    for key in (
                        "work_other_municipality_same_district",
                        "work_other_district_same_region",
                        "work_other_region",
                        "work_abroad",
                    )
                )
                records.add(
                    code,
                    DATE11,
                    "work_outbound_all_municipalities",
                    extra,
                    source,
                    index,
                    basis="usual_residence",
                )
                values["work_outbound_all_municipalities"] = extra
    for code in sorted(scope):
        outbound = usual_residence.get((code, "sldb11_out"))
        employed = usual_residence.get((code, "sldb11_population"))
        if outbound and employed:
            records.add(
                code,
                DATE11,
                "work_outside_share_of_employed",
                ratio(
                    outbound[1]["work_outbound_all_municipalities"],
                    employed[1]["resident_employed"],
                ),
                "sldb11_out",
                f"outbound CSV row {outbound[0]}, employment CSV row {employed[0]}",
                basis="usual_residence_coded_outbound",
                unit="pct",
                additional_source="sldb11_population",
            )
    for source in ("sldb01_work_main", "sldb01_olomouc_e03"):
        by_excel_row = dict(xls_rows(paths[source]))
        for row_index, entry in crosswalk[source].items():
            code, name = entry[:2]
            row = by_excel_row[row_index]
            if row[0].strip() != name:
                raise ValueError(f"Historical geography changed for {source}/{row_index}")
            if source == "sldb01_work_main":
                dest, dest_name = entry[2:]
                if row[5].strip() != dest_name:
                    raise ValueError(f"Unexpected historical destination {row[5]}")
                flows.append(
                    flow_record(
                        DATE01,
                        code,
                        dest,
                        name,
                        dest_name,
                        "domestic_between_municipalities",
                        None,
                        None,
                        None,
                        None,
                        Record.integer(row[6], historical=True),
                        "publisher_primary_daily_work_destination_only",
                        source,
                        row_index,
                    )
                )
            else:
                flows.append(
                    flow_record(
                        DATE01,
                        code,
                        OL,
                        name,
                        "Olomouc",
                        "domestic_between_municipalities",
                        None,
                        Record.integer(row[11], historical=True),
                        Record.integer(row[1], historical=True),
                        Record.integer(row[2], historical=True),
                        None,
                        "published_olomouc_corridor_table_mixed_economic_categories",
                        source,
                        row_index,
                    )
                )
    return flows


def historical_journey_context(paths, records):
    area = "124"
    region = "Olomoucký kraj"
    selections = (
        (
            "sldb01_work_mode",
            DATE01,
            6,
            4,
            2,
            14,
            "historical_work_transport_mode",
            "outbound_within_czechia",
            "Kraj celkem",
        ),
        (
            "sldb01_school_mode",
            DATE01,
            6,
            4,
            2,
            14,
            "historical_education_transport_mode",
            "daily_outbound_within_czechia",
            "Kraj celkem",
        ),
        (
            "sldb01_school_duration",
            DATE01,
            6,
            4,
            2,
            6,
            "historical_education_duration_band",
            "daily_outside_municipality",
            "Kraj celkem",
        ),
        (
            "sldb01_work_duration",
            DATE01,
            7,
            4,
            3,
            7,
            "historical_work_duration_band",
            "daily_between_municipalities_same_district",
            "Dojíždějící mezi obcemi okresu",
        ),
        (
            "sldb11_mode",
            DATE11,
            80,
            6,
            3,
            16,
            "historical_combined_transport_mode",
            "outbound_transport_categories",
            region,
        ),
        (
            "sldb11_duration",
            DATE11,
            521,
            6,
            3,
            9,
            "historical_work_duration_band",
            "between_municipalities_same_district",
            "dojíždějící mezi obcemi okresu abs.",
        ),
        (
            "sldb11_duration",
            DATE11,
            521,
            6,
            11,
            17,
            "historical_education_duration_band",
            "between_municipalities_same_district",
            "dojíždějící mezi obcemi okresu abs.",
        ),
    )
    for source, date, excel_row, header, first, last, metric, basis, expected in selections:
        tab = dict(xls_rows(paths[source]))
        if expected not in tab[excel_row][:2]:
            raise ValueError(f"Unexpected regional scope {source}, row {excel_row}")
        for column in range(first, last + 1):
            label = " ".join(tab[header][column].split())
            records.add(
                area,
                date,
                metric,
                Record.integer(tab[excel_row][column], historical=True),
                source,
                f"row {excel_row}/column {column + 1}",
                basis=basis,
                level="region",
                name=region,
                dimension=label,
            )

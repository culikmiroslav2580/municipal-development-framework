"""Check municipal domestic flow releases and calculate the cross-release remainder."""

import json

from municipal_framework.cz.normalize import valid_code

DIRECTIONS = ("in", "out")
MOVES = ("dojizdejiciPocet", "vyjizdejiciPocet")
TOTAL_MOVES = ("celkemDojizdejicich", "celkemVyjizdejich")


def read_mobility(path, code):
    payload = json.loads(path.read_bytes())
    totals = tuple(payload[field] for field in TOTAL_MOVES)
    if payload["kodUzemi"] != code:
        raise ValueError(f"Mobilita response geography disagrees with request for {code}")
    if any(type(n) is not int or n < 0 for n in totals):
        raise ValueError(f"Invalid Mobilita endpoint totals for {code}")
    pairs = {}
    for pair in payload["proudList"]:
        peer = pair["kodUzemi"]
        if not valid_code(peer) or peer == code or peer in pairs:
            raise ValueError(f"Invalid or duplicate Mobilita endpoint {code}/{peer}")
        values = tuple(pair[field] for field in MOVES)
        if any(type(n) is not int or n < 0 for n in values):
            raise ValueError(f"Invalid Mobilita pair counts for {code}/{peer}")
        if pair["rozdil"] != values[0] - values[1]:
            raise ValueError(f"Mobilita pair accounting fails for {code}/{peer}")
        pairs[peer] = values
    pair_totals = tuple(sum(counts[i] for counts in pairs.values()) for i in range(len(MOVES)))
    if pair_totals != totals:
        raise ValueError(f"Mobilita endpoint totals disagree with pairs for {code}")
    if payload["celkovyRozdil"] != totals[0] - totals[1]:
        raise ValueError(f"Mobilita net accounting fails for {code}")
    return totals, pairs


def migration_breakdown(paths, annual, names, years):
    results, published_pairs = [], {}
    for year in years:
        for code in sorted(names):
            source_id = f"mobility_{code}_{year}"
            domestic, pairs = read_mobility(paths[source_id], code)
            published_pairs[year, code] = pairs
            mos = annual[code].get(year, {})
            combined = mos.get("immigration"), mos.get("emigration")
            remainder = [
                None if whole is None or whole < part else int(whole) - part
                for whole, part in zip(combined, domestic, strict=True)
            ]
            if any(
                whole is not None and whole < part
                for whole, part in zip(combined, domestic, strict=True)
            ):
                status = "source_disagreement"
            elif None in combined:
                status = "missing_combined_flow"
            else:
                status = "cross_release_calculation"
            row = {
                "municipality_code": code,
                "municipality": names[code],
                "year": year,
                "domestic_source_id": source_id,
                "combined_source_id": f"mos_{year}",
                "combined_indicator_codes": "110400/110500",
                "international_remainder_status": status,
            }
            for label, values in (
                ("combined", combined),
                ("domestic", domestic),
                ("international_remainder", remainder),
            ):
                row.update(
                    {
                        f"{label}_{direction}": value
                        for direction, value in zip(DIRECTIONS, values, strict=True)
                    }
                )
                row[f"{label}_net"] = None if None in values else values[0] - values[1]
            results.append(row)
    for (year, code), peers in published_pairs.items():
        for peer, values in peers.items():
            reciprocal = published_pairs.get((year, peer))
            if reciprocal is not None and reciprocal.get(code) != values[::-1]:
                raise ValueError(f"Mobilita reciprocal pair disagrees for {year} {code}/{peer}")
    return results

"""Reproduce the exact upstream evidence and select a reviewed municipal panel."""

from municipal_framework.sk import demography as d
from municipal_framework.sk import demography_input, sources, territory
from municipal_framework.sk.demography_cli import json_payload
from municipal_framework.sk.population_input import json_bytes, local_bytes, pinned


def replay(args, config):
    if args.code != config["code"]:
        raise ValueError("Wrong municipality")
    manifest = json_bytes(pinned(local_bytes(args.manifest), config["manifest"], "Manifest"))
    d.check_schema("demography-input.schema.json", manifest)
    if manifest["synthetic"] != args.synthetic:
        raise ValueError("Synthetic import requires --synthetic")
    snapshot, _ = sources.load(args.territory_snapshot, config["territory"])
    match = territory.resolve(
        snapshot, code=args.code, registry=config["registry"], territory_type="municipality"
    )
    if match["status"] != "resolved":
        raise ValueError("Unresolved municipality")
    docs = demography_input.originals(manifest, args.originals)
    result = d.normalize(manifest, docs, match["territory"], config["manifest"])
    for key, expected in [("observations", result), ("checks", result["checks"])]:
        raw = pinned(local_bytes(args.input / f"{key}.json"), config[key], key)
        if raw != json_payload(expected):
            raise ValueError(f"{key} differs from pinned 1C replay")
    return result


def select(result, config):
    rows = {r["id"]: r for r in result["observations"]}
    checks = result["checks"]
    if any(c["type"] == "sex_sum" and c["status"] != "checked" for c in checks):
        raise ValueError("Unresolved sex totals")
    reports = set(config["reports"])
    web, census = config["web"], config["census"]
    if len(reports | {web, census}) != len(reports) + 2:
        raise ValueError("Overlapping series")
    stocks, controls, flows, ids = {}, {}, {}, {}
    definitions = set()
    for r in rows.values():
        series = r["series_id"]
        if series not in reports | {web} or r["sex"] != "total":
            continue
        if (
            r["source_kind"] != "municipal_register"
            or r["publisher"] != config["publisher"]
            or r["status"] != "observed"
            or r["quality"]
            or r["territory"] != result["territory"]
        ):
            raise ValueError("Incompatible municipal evidence")
        if series in reports and r["definition_id"] != config["definition"]:
            raise ValueError("Incompatible definition")
        if r["metric_id"] != d.STOCK:
            continue
        date = r["reference_date"]
        year = int(date[:4])
        target = controls if series == web else stocks
        if date != f"{year}-01-01" or year in target:
            raise ValueError("Ambiguous January stock")
        target[year] = r["value"]
        if series in reports:
            definitions.add((r["definition"], r["mapping"]["source_registry"], r["source_code"]))
            ids[str(year)] = r["id"]
    years = set(range(config["start"], config["opening"] + 1))
    if (
        set(stocks) != years
        or len(definitions) != 1
        or any(controls.get(y) != stocks[y] for y in years)
    ):
        raise ValueError("Incomplete, conflicting or incompatible stocks")
    profiles = []
    for c in checks:
        cells = c["cells"]
        if c["type"] == "age" and rows[cells["total"]]["series_id"] == census:
            groups = [rows[k] for k in cells["groups"]]
            total = rows[cells["total"]]
            if (
                c["status"] != "checked"
                or total["source_kind"] != "census"
                or total["sex"] != "total"
                or [r["age"] for r in groups]
                != [dict(lower=0, upper=14), dict(lower=15, upper=64), dict(lower=65, upper=None)]
            ):
                raise ValueError("Unrecognized census profile")
            profiles.append(c)
        if c["type"] != "balance" or "opening" not in cells:
            continue
        first = rows[cells["opening"]]
        if first["series_id"] not in reports or first["sex"] != "total":
            continue
        year = int(c["period"][0][:4])
        if c["status"] == "unavailable":
            continue
        if (
            year in flows
            or c["status"] != "checked"
            or c["values"]["balance_residual"] != 0
            or c["values"]["correction"] is not None
            or cells["opening"] != ids[str(year)]
            or cells["closing"] != ids[str(year + 1)]
        ):
            raise ValueError("Unreconciled municipal balance")
        flows[year] = c
    if len(profiles) != 1:
        raise ValueError("Expected one separate census profile")
    latest = config["opening"] - 1
    inputs = None
    if latest in flows and config["components"] == "repeat_latest":
        inputs = {k: rows[flows[latest]["cells"][k]]["value"] for k in d.FLOWS}
    return (
        stocks,
        inputs,
        dict(
            stock_cells=ids,
            profile=profiles[0],
            balance_checks={str(y): c["id"] for y, c in flows.items()},
            missing_flows=sorted(years - {config["opening"]} - flows.keys()),
        ),
    )

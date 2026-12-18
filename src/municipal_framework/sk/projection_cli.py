"""Offline publication of deterministic SK scenarios."""

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from pypdf.errors import PdfReadError

from municipal_framework.sk import demography, projection, projection_input, sources
from municipal_framework.sk.demography_cli import CODES, csv_payload, json_payload
from municipal_framework.sk.population_input import json_bytes, local_bytes
from municipal_framework.sk.territory import digest


def register(commands):
    p = commands.add_parser(
        "project-demography", help="Offline conditional SK population scenarios"
    )
    p.add_argument("--country", choices=["SK"], required=True)
    p.add_argument("--code", required=True)
    for name in ("input", "scenario-config", "manifest", "originals", "territory-snapshot", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--end-year", type=int, required=True)
    p.add_argument("--offline", action="store_true", help="Always offline")
    p.add_argument("--synthetic", action="store_true")


def publish(folder, payloads):
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp) / "stage"
        stage.mkdir()
        for name, data in payloads.items():
            (stage / name).write_bytes(data)
        try:
            stage.rename(folder)
        except OSError:
            if (
                not folder.is_dir()
                or {p.name for p in folder.iterdir()} != payloads.keys()
                or any((folder / k).read_bytes() != v for k, v in payloads.items())
            ):
                raise ValueError("Existing analytical output differs") from None


def project(args):
    config = json_bytes(local_bytes(args.scenario_config))
    demography.check_schema("projection-config.schema.json", config)
    if not all(type(config[k]) is int for k in ("start", "cutoff", "opening")):
        raise ValueError("Integer years required")
    upstream = projection_input.replay(args, config)
    stocks, flows, evidence = projection_input.select(upstream, config)
    identity = dict(
        contract=projection.CONTRACT,
        method=projection.METHOD,
        config=config,
        end_year=args.end_year,
        upstream=upstream["fingerprint"],
        synthetic=args.synthetic,
    )
    fingerprint = digest(identity)
    result = dict(
        **identity,
        fingerprint=fingerprint,
        status="partial",
        territory=upstream["territory"],
        evidence=evidence,
        unit="person",
        boundary=projection.BOUNDARY,
        readiness=dict(
            total="resolved" if not args.synthetic else "partial",
            flows="hypothetical" if flows else "unavailable",
            cohorts="unavailable",
            pupils="unavailable",
            seniors="unavailable",
            care="unavailable",
            services="unavailable",
        ),
        uncertainty=[
            "fixed_boundary_unverified",
            "tiny_retrospective_sample",
            "constant_parameters",
            "nonprobabilistic",
            "no_age_sex_schedules",
        ],
        **projection.calculate(stocks, config, args.end_year, flows),
    )
    demography.check_schema("demography-projection.schema.json", result)
    payloads = {
        "projection.json": json_payload(result),
        "observations.json": json_payload(upstream),
        "checks.json": json_payload(upstream["checks"]),
    }
    for name, rows in [
        ("annual", result["annual"]),
        ("holdout", result["validation"]["errors"]),
        ("components", result["components"]),
        ("observations", upstream["observations"]),
    ]:
        if not rows:
            continue
        context = dict(
            code=args.code,
            registry=config["registry"],
            boundary=projection.BOUNDARY,
            synthetic=args.synthetic,
            fingerprint=fingerprint,
            unit="person",
        )
        payloads[name + ".csv"] = csv_payload((context | r for r in rows), list(context | rows[0]))
    manifest = dict(
        **identity, fingerprint=fingerprint, sha256={k: sources.sha(v) for k, v in payloads.items()}
    )
    payloads["manifest.json"] = json_payload(manifest)
    publish(args.out / fingerprint, payloads)
    return dict(
        status=result["status"],
        fingerprint=fingerprint,
        synthetic=args.synthetic,
        manifest_sha256=sources.sha(payloads["manifest.json"]),
    )


def run(args):
    try:
        summary = project(args)
    except sources.Unavailable as exc:
        summary = dict(status="source_unavailable", reason=str(exc))
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        OSError,
        ArithmeticError,
        csv.Error,
        ParseError,
        BadZipFile,
        PdfReadError,
    ) as exc:
        summary = dict(status="invalid", reason=str(exc))
    print(json.dumps(summary, sort_keys=True, ensure_ascii=False))
    return CODES[summary["status"]]

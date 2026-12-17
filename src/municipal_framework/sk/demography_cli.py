"""Import official or explicitly synthetic demographic documents without network access."""

import csv
import io
import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from pypdf.errors import PdfReadError

from municipal_framework.sk import demography, demography_input, sources, territory
from municipal_framework.sk.population_cli import json_payload, safe_csv
from municipal_framework.sk.population_input import json_bytes, local_bytes, pinned

CODES = {"resolved": 0, "partial": 5, "invalid": 6, "source_unavailable": 7}


def register(commands):
    parser = commands.add_parser("import-demography", help="Import pinned Slovak demographic data")
    parser.add_argument("--country", required=True, choices=["SK"])
    parser.add_argument("--code", required=True)
    parser.add_argument("--registry", required=True)
    for name in ("manifest", "originals", "territory-snapshot", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("manifest-sha256", "territory-sha256"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument(
        "--retrieval-log", type=Path, help="Local execution metadata, outside identity"
    )
    parser.add_argument("--offline", action="store_true", help="Local inputs only (default)")
    parser.add_argument("--synthetic", action="store_true", help="Explicit test fixtures")


def csv_payload(rows, fields):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fields, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                k: json.dumps(v, ensure_ascii=False, sort_keys=True)
                if isinstance(v, (list, dict))
                else safe_csv(v)
                for k, v in row.items()
            }
        )
    return stream.getvalue().encode()


def publish(result, destination, execution):
    destination.parent.mkdir(parents=True, exist_ok=True)
    observed = (
        "id",
        "series_id",
        "source_kind",
        "publisher",
        "definition_id",
        "metric_id",
        "unit",
        "sex",
        "reference_date",
        "period",
        "age",
        "class_label",
        "source_code",
        "release",
        "revision",
        "status",
        "reason",
        "value",
        "bounds",
        "raw_symbol",
        "quality",
        "evidence",
        "synthetic",
    )
    fields = (
        "type",
        "id",
        "period",
        "reference_date",
        "status",
        "reason",
        "cells",
        "values",
        "residual",
        "difference",
        "denominator",
        "shares",
        "synthetic",
    )
    payloads = {
        "observations.json": json_payload(result),
        "checks.json": json_payload(result["checks"]),
        "observations.csv": csv_payload(
            (dict(row, synthetic=result["synthetic"]) for row in result["observations"]), observed
        ),
        "checks.csv": csv_payload(
            (dict(row, synthetic=result["synthetic"]) for row in result["checks"]), fields
        ),
    }
    with TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp) / "result"
        stage.mkdir()
        for filename, raw in payloads.items():
            (stage / filename).write_bytes(raw)
        try:
            stage.rename(destination)
        except OSError:
            if not destination.is_dir():
                raise
            if any(
                (destination / filename).read_bytes() != raw for filename, raw in payloads.items()
            ):
                raise ValueError("Existing analytical output differs from computed result")
    sources.atomic_write(destination / "execution.json", json_payload(execution))


def run(args):
    try:
        raw = pinned(local_bytes(args.manifest), args.manifest_sha256, "Demography manifest")
        manifest = json_bytes(raw)
        demography.check_schema("demography-input.schema.json", manifest)
        if manifest["synthetic"] != args.synthetic:
            raise ValueError("Synthetic import requires explicit --synthetic")
        if not 1 <= manifest["requested"]["from_year"] <= manifest["requested"]["to_year"] <= 9998:
            raise ValueError("Invalid requested calendar range")
        snapshot, _ = sources.load(args.territory_snapshot, args.territory_sha256)
        selected = territory.resolve(
            snapshot, code=args.code, registry=args.registry, territory_type="municipality"
        )
        if selected["status"] != "resolved":
            raise ValueError("Municipality identity was not resolved in the pinned snapshot")
        docs = demography_input.originals(manifest, args.originals)
        result = demography.normalize(manifest, docs, selected["territory"], args.manifest_sha256)
        execution = {
            "executed_at": datetime.now(UTC).isoformat(),
            "manifest_path": str(args.manifest.resolve()),
            "territory_manifest": args.territory_sha256,
            "retrieval": json_bytes(local_bytes(args.retrieval_log))
            if args.retrieval_log
            else None,
        }
        publish(result, args.out / result["fingerprint"], execution)
        summary = {k: result[k] for k in ("status", "fingerprint", "synthetic", "coverage")}
    except sources.Unavailable as exc:
        summary = {"status": "source_unavailable", "reason": str(exc)}
    except (
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        OSError,
        csv.Error,
        ParseError,
        BadZipFile,
        PdfReadError,
    ) as exc:
        summary = {"status": "invalid", "reason": str(exc)}
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return CODES[summary["status"]]

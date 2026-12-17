"""Separate CLI for Slovak annual population stock."""

import csv
import io
import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from municipal_framework.sk import population, population_input, sources, territory

CODES = {"resolved": 0, "partial": 5, "invalid": 6, "source_unavailable": 7}
COLUMNS = (
    "year",
    "reference_date",
    "metric_id",
    "sex",
    "unit",
    "source_code",
    "release",
    "revision",
    "status",
    "value",
    "raw_symbol",
    "quality",
    "raw_quality_flag",
    "reason",
    "identity_status",
    "bounds",
    "evidence_id",
    "selector",
    "synthetic",
)


def register(commands):
    parser = commands.add_parser("fetch-population", help="Import a Slovak annual population stock")
    parser.add_argument("--country", choices=["SK"], required=True)
    parser.add_argument("--code", required=True, help="Official municipality code in --registry")
    parser.add_argument("--registry", required=True, help="Territory snapshot code system")
    parser.add_argument("--from-year", type=int, required=True)
    parser.add_argument("--to-year", type=int, required=True)
    for name in ("territory-snapshot", "metadata", "cache", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--territory-sha256", required=True, help="Territory manifest SHA-256")
    parser.add_argument(
        "--metadata-sha256", required=True, help="Population input metadata SHA-256"
    )
    parser.add_argument("--evidence-dir", type=Path, help="Pinned source documents by SHA-256")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="Read pinned local objects (default)")
    mode.add_argument("--import-file", type=Path, help="Read an official export from a local file")
    mode.add_argument("--refresh", action="store_true", help="Fetch the pinned filtered export")
    parser.add_argument("--retrieved-at", help="Known original acquisition timestamp in UTC")
    parser.add_argument("--synthetic", action="store_true", help="Explicit test-only mode")
    return parser


def json_payload(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def csv_payload(result):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, COLUMNS, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    for row in result["observations"]:
        fields = dict(
            row,
            evidence_id=row["evidence"]["id"],
            selector=row["evidence"]["selector"],
            synthetic=result["synthetic"],
            quality=" ".join(row["quality"]),
            bounds=json.dumps(row["bounds"]) if row["bounds"] else None,
        )
        writer.writerow({name: safe_csv(value) for name, value in fields.items()})
    for gap in result["gaps"]:
        if gap["reason"] == "missing_source_cell":
            writer.writerow(
                dict(gap, status="unavailable", unit="person", synthetic=result["synthetic"])
            )
    return stream.getvalue().encode()


def safe_csv(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def publish(result, args, retrieved_at):
    root = args.out
    root.mkdir(parents=True, exist_ok=True)
    destination = root / result["fingerprint"]
    artifacts = {"observations.json": json_payload(result), "observations.csv": csv_payload(result)}
    with TemporaryDirectory(dir=root) as work:
        stage = Path(work) / "result"
        stage.mkdir()
        for filename, raw in artifacts.items():
            (stage / filename).write_bytes(raw)
        try:
            stage.rename(destination)
        except OSError:
            if not destination.is_dir():
                raise
            if any(
                (destination / filename).read_bytes() != raw for filename, raw in artifacts.items()
            ):
                raise ValueError("Existing analytical output differs from the computed result")
    execution = {
        "executed_at": datetime.now(UTC).isoformat(),
        "retrieved_at": retrieved_at,
        "territory_manifest": args.territory_sha256,
        "input_metadata_path": str(args.metadata.resolve()),
        "mode": "refresh" if args.refresh else ("import" if args.import_file else "offline"),
    }
    sources.atomic_write(destination / "execution.json", json_payload(execution))


def run(args):
    try:
        retrieved_at = args.retrieved_at
        if retrieved_at is not None:
            timestamp = datetime.fromisoformat(retrieved_at)
            if args.refresh or timestamp.utcoffset() != UTC.utcoffset(None):
                raise ValueError("Provide a UTC acquisition timestamp only for existing bytes")
        if not 1 <= args.from_year <= args.to_year <= 9999 or args.to_year - args.from_year >= 100:
            raise ValueError("Requested range must contain 1–100 calendar years")
        snapshot, _ = sources.load(args.territory_snapshot, args.territory_sha256)
        selected = territory.resolve(
            snapshot, code=args.code, registry=args.registry, territory_type="municipality"
        )
        if selected["status"] != "resolved":
            raise ValueError(
                "Municipality identity was not resolved in the pinned territory snapshot"
            )
        metadata, rows, pins, blobs = population_input.inputs(args)
        if not args.synthetic:
            source_id = selected["territory"]["evidence"]["source"]
            if snapshot["sources"][source_id]["publisher"] not in {
                "Štatistický úrad SR",
                "GKÚ/ÚGKK SR",
            }:
                raise ValueError("Unsupported official territory snapshot publisher")
        if args.refresh:
            retrieved_at = datetime.now(UTC).isoformat()
        result = population.normalize(
            metadata, rows, selected["territory"], args.from_year, args.to_year, pins
        )
        if args.refresh or args.import_file or args.evidence_dir:
            population_input.preserve(args.cache, blobs)
        publish(result, args, retrieved_at)
        summary = {key: result[key] for key in ("status", "fingerprint", "actual", "synthetic")}
    except sources.Unavailable as exc:
        summary = {"status": "source_unavailable", "reason": str(exc)}
    except (ValueError, KeyError, TypeError, csv.Error, OSError, ParseError, BadZipFile) as exc:
        summary = {"status": "invalid", "reason": str(exc)}
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return CODES[summary["status"]]

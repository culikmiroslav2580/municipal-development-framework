"""Run an analytical, publication or optional evidence-audit workflow."""

import argparse
import json
import logging
from datetime import date
from pathlib import Path

from municipal_framework.claim_candidates import candidates
from municipal_framework.document_text import clean_page, page_texts, sha256_file, units


def audit(document: Path, ident: str, expected_hash: str, out: Path) -> None:
    digest = sha256_file(document)
    if digest != expected_hash:
        raise ValueError("Document checksum differs")
    text_units = [
        unit
        for number, page in enumerate(page_texts(document), start=1)
        for unit in units(clean_page(page), number)
    ]
    payload = {"document_id": ident, "sha256": digest, "claims": candidates(ident, text_units)}
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def compare_documents(target: Path, target_hash: str, source: Path, source_hash: str, out: Path):
    from municipal_framework.text_similarity import compare, prepare

    def prepared(path, ident, expected):
        if sha256_file(path) != expected:
            raise ValueError(f"{ident} document checksum differs")
        extracted = [
            unit
            for number, page in enumerate(page_texts(path), start=1)
            for unit in units(clean_page(page), number)
        ]
        return prepare(
            ident,
            [
                (record["id"], unit)
                for record, unit in zip(candidates(ident, extracted), extracted, strict=True)
            ],
        )

    result = compare(
        prepared(target, "TARGET", target_hash), {"SOURCE": prepared(source, "SOURCE", source_hash)}
    )
    payload = {
        "target_sha256": target_hash,
        "source_sha256": source_hash,
        "interpretation": "Candidate passage matches requiring human review.",
        "matches": result,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("analyse")
    run.add_argument("profile", type=Path)
    run.add_argument("--out", type=Path)
    demo = commands.add_parser(
        "demography", help="Acquire and analyse public Czech population data"
    )
    demo.add_argument("municipality", help="Official name or six-digit municipality code")
    demo.add_argument("--district", help="Resolve equally named municipalities")
    demo.add_argument(
        "--from",
        type=int,
        default=2000,
        dest="first",
        help="First observation year (default: 2000)",
    )
    demo.add_argument(
        "--through",
        type=int,
        default=date.today().year - 1,
        dest="last",
        help="Last requested observation (default: last complete calendar year)",
    )
    demo.add_argument("--to", type=int, help="Optional projection endpoint year")
    demo.add_argument(
        "--out",
        type=Path,
        default=Path("runs/demography"),
        help="Run workspace (default: runs/demography in current directory)",
    )
    demo.add_argument(
        "--cache",
        type=Path,
        default=Path(".municipal-cache/cz-demography"),
        help="Source cache (default: .municipal-cache/cz-demography in current directory)",
    )
    operation = demo.add_mutually_exclusive_group()
    operation.add_argument(
        "--offline", action="store_true", help="Use verified cached objects only"
    )
    operation.add_argument("--refresh", action="store_true", help="Fetch a new vintage from ČSÚ")
    demo.add_argument(
        "--backtest",
        action="store_true",
        help="Evaluate three-year forecasts from historical origins; requires --to",
    )
    paper = commands.add_parser("publish")
    paper.add_argument("profile", type=Path)
    paper.add_argument("--analysis", type=Path, required=True)
    paper.add_argument("--out", type=Path, required=True)
    demo_site = commands.add_parser(
        "publish-demography", help="Build a local review site from a completed demographic run"
    )
    demo_site.add_argument("run", type=Path, help="Run directory containing checkpoint.json")
    demo_site.add_argument("--out", type=Path, required=True, help="New or empty site directory")
    demo_site.add_argument(
        "--interpretation", type=Path, help="Separate AI Markdown interpretation"
    )
    demo_site.add_argument(
        "--ai-tool", action="append", default=[], help="AI tool name; repeatable"
    )
    review = commands.add_parser("audit-extract")
    review.add_argument("pdf", type=Path)
    review.add_argument("--document-id", required=True)
    review.add_argument("--sha256", required=True)
    review.add_argument("--out", type=Path, required=True)
    diff = commands.add_parser("audit-compare")
    diff.add_argument("target", type=Path)
    diff.add_argument("source", type=Path)
    diff.add_argument("--target-sha256", required=True)
    diff.add_argument("--source-sha256", required=True)
    diff.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "analyse":
        from municipal_framework.workflow import run as analyse

        print(analyse(args.profile, args.out))
    elif args.command == "demography":
        from municipal_framework.demography import run as demography

        logging.basicConfig(level=logging.INFO, format="%(message)s")
        if args.backtest and args.to is None:
            parser.error("--backtest requires --to")
        try:
            result, reused = demography(
                args.municipality,
                district=args.district,
                first=args.first,
                last=args.last,
                horizon=args.to,
                out=args.out,
                cache=args.cache,
                offline=args.offline,
                refresh=args.refresh,
                backtest=args.backtest,
            )
        except ValueError as error:
            parser.exit(2, f"{error}\n")
        print(json.dumps({**result, "reused": reused}, ensure_ascii=False))
    elif args.command == "publish":
        from municipal_framework.publication import publish

        print(json.dumps(publish(args.profile, args.analysis, args.out), ensure_ascii=False))
    elif args.command == "publish-demography":
        from municipal_framework.publication_demography import publish_demography

        try:
            manifest = publish_demography(args.run, args.out, args.interpretation, args.ai_tool)
        except (ValueError, KeyError, OSError) as error:
            parser.exit(2, f"{error}\n")
        print(json.dumps(manifest, ensure_ascii=False))
    elif args.command == "audit-extract":
        audit(args.pdf, args.document_id, args.sha256, args.out)
    else:
        compare_documents(
            args.target, args.target_sha256, args.source, args.source_sha256, args.out
        )
    return 0

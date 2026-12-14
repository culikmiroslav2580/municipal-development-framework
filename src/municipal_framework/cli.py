"""Run an analytical, publication or optional evidence-audit workflow."""

import argparse
import json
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
    paper = commands.add_parser("publish")
    paper.add_argument("profile", type=Path)
    paper.add_argument("--analysis", type=Path, required=True)
    paper.add_argument("--out", type=Path, required=True)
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
    elif args.command == "publish":
        from municipal_framework.publication import publish

        print(json.dumps(publish(args.profile, args.analysis, args.out), ensure_ascii=False))
    elif args.command == "audit-extract":
        audit(args.pdf, args.document_id, args.sha256, args.out)
    else:
        compare_documents(
            args.target, args.target_sha256, args.source, args.source_sha256, args.out
        )
    return 0

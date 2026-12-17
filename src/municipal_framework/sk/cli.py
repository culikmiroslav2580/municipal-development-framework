"""Command-line entry point for Slovak territory resolution."""

import json
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from municipal_framework.sk import sources, territory

EXIT_CODES = {
    "resolved": 0,
    "ambiguous": 3,
    "not_found": 4,
    "unresolved": 5,
    "invalid": 6,
    "source_unavailable": 7,
}


def register(commands):
    parser = commands.add_parser("resolve-territory", help="Resolve a Slovak territory")
    parser.add_argument("--country", required=True, choices=["SK"])
    query = parser.add_mutually_exclusive_group(required=True)
    query.add_argument("--code", help="Official code as written in the selected registry")
    query.add_argument("--name", help="Exact name after Unicode and whitespace normalization")
    parser.add_argument("--type", dest="territory_type", choices=territory.PARENT_TYPES)
    parser.add_argument("--registry", help="Exact code system, for example REGPJ or ZBGIS")
    parser.add_argument("--municipality", help="Parent municipality code in the same registry")
    parser.add_argument("--district", help="Ancestor district code in the same registry")
    parser.add_argument("--as-of", help="ISO date requiring documented legal or registry validity")
    parser.add_argument("--snapshot", type=Path, required=True, help="Local snapshot directory")
    parser.add_argument("--manifest-sha256", help="Expected SHA-256 of the existing manifest")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--offline", action="store_true", help="Use only pinned local bytes (default)"
    )
    mode.add_argument(
        "--refresh", choices=["regpj", "zbgis"], help="Explicitly fetch a new snapshot"
    )
    parser.add_argument(
        "--include-lexicon",
        action="store_true",
        help="Also fetch the bounded first range of the SODB Lexicon IV",
    )
    parser.add_argument("--regpj-file", type=Path, help="Import a downloaded official REGPJ ZIP")
    parser.add_argument("--regpj-sha256", help="Required SHA-256 pin for --regpj-file")
    parser.add_argument("--regpj-retrieved-at", help="Recorded acquisition timestamp in UTC")
    return parser


def run(args):
    try:
        if args.include_lexicon and not args.refresh:
            raise ValueError("--include-lexicon requires --refresh")
        if args.refresh and args.manifest_sha256:
            raise ValueError("--manifest-sha256 applies to offline replay")
        if args.as_of:
            territory.date_value(args.as_of)
        if args.refresh == "zbgis" and args.territory_type not in (None, "municipality"):
            raise ValueError("ZBGIS refresh queries the municipality layer")
        local_regpj = None
        if args.regpj_file is not None:
            if args.refresh != "regpj" or not args.regpj_sha256:
                raise ValueError("--regpj-file requires --refresh regpj and --regpj-sha256")
            local_regpj = (
                sources.read_local(args.regpj_file),
                args.regpj_sha256,
                args.regpj_retrieved_at,
            )
        elif args.regpj_sha256 or args.regpj_retrieved_at:
            raise ValueError("REGPJ import metadata requires --regpj-file")
        if args.refresh:
            snapshot, _ = sources.acquire(
                args.snapshot,
                args.refresh,
                code=args.code,
                name=args.name,
                include_lexicon=args.include_lexicon,
                local_regpj=local_regpj,
            )
        else:
            snapshot, _ = sources.load(args.snapshot, args.manifest_sha256)
        result = territory.resolve(
            snapshot,
            code=args.code,
            name=args.name,
            territory_type=args.territory_type,
            registry=args.registry,
            municipality=args.municipality,
            district=args.district,
            as_of=args.as_of,
        )
        result["sources"] = {
            candidate["evidence"]["source"]: snapshot["sources"][candidate["evidence"]["source"]]
            for candidate in result["candidates"]
        }
    except (ValueError, KeyError, TypeError, ParseError, BadZipFile, OSError) as exc:
        result = error("invalid", str(exc))
    except sources.Unavailable as exc:
        result = error("source_unavailable", str(exc))
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return EXIT_CODES[result["status"]]


def error(status, reason):
    return {
        "contract": territory.CONTRACT,
        "status": status,
        "reason": reason,
        "coverage": "unknown",
        "candidates": [],
        "territory": None,
        "fingerprint": None,
        "sources": {},
    }

"""Expose the Slovak strategy audit as a local-only command."""

import json
from decimal import DecimalException
from pathlib import Path

from pypdf.errors import PdfReadError

from municipal_framework.sk import strategy
from municipal_framework.sk.demography_cli import CODES, csv_payload, json_payload
from municipal_framework.sk.population_input import json_bytes, local_bytes
from municipal_framework.sk.projection_cli import publish
from municipal_framework.sk.sources import Unavailable, sha


def register(commands):
    parser = commands.add_parser("audit-strategy-sk", help="Audit a pinned Slovak program offline")
    parser.add_argument("--country", choices=["SK"], required=True)
    parser.add_argument("--code", required=True)
    for name in ("config", "inputs", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)


def report(result):
    lines = [
        "# Audit programu rozvoja",
        "",
        result["scope"],
        "",
        "Pôvodné ručné zistenia sú v poli `manual_finding` v audit.json a claims.csv.",
        "",
        f"Rozsah vzorky je {result['coverage']['denominator']} záznamov.",
        f"Vydanie má stav {result['edition_status']}.",
        "",
    ]
    for row in result["claims"]:
        citation = row["citation"]
        lines.extend(
            [
                f"## {row['id']} · {row['verdict']}",
                "",
                f"**Tvrdenie dokumentu** — {row['claim']}",
                "",
                f"**Aktuálny záver** — {row['finding']} [PDF {citation['page']}, tlačená strana "
                f"{citation['printed']}]({citation['url']})",
                "",
                f"Priorita {row['severity']}. {row['recommendation']}",
                "",
            ]
        )
    return "\n".join(lines).encode()


def run(args):
    try:
        config = json_bytes(local_bytes(args.config))
        result = strategy.audit(config, args.inputs, args.code)
        claims = result["claims"]
        measures = [
            dict(
                id=row["id"],
                territory=row["territory"],
                unit=row["unit"],
                citation=row["citation"],
                evidence=row["evidence"],
                **row["details"],
            )
            for row in claims
            if row["details"] is not None
        ]
        measure_fields = [
            "id",
            "territory",
            "unit",
            "citation",
            "evidence",
            "measure",
            "goal",
            "problem",
            "baseline",
            "target",
            "indicator_type",
            "deadline",
            "owner",
            "reporting",
            "funding",
            "finance_status",
            "amount_eur",
        ]
        files = {
            "audit.json": json_payload(result),
            "claims.csv": csv_payload(claims, list(claims[0])),
            "measures.json": json_payload(measures),
            "measures.csv": csv_payload(measures, measure_fields),
            "evidence.json": json_payload(result["sources"]),
            "audit.md": report(result),
        }
        fingerprint = result["fingerprint"]
        files["manifest.json"] = json_payload(
            dict(
                contract=result["contract"],
                method=result["method"],
                fingerprint=fingerprint,
                sha256={key: sha(value) for key, value in files.items()},
            )
        )
        publish(args.out / fingerprint, files)
        summary = dict(
            status=result["status"],
            fingerprint=fingerprint,
            claims=len(claims),
            measures=len(measures),
        )
    except (Unavailable, FileNotFoundError, PermissionError) as exc:
        summary = dict(
            status="source_unavailable",
            reason=Path(exc.filename).name if getattr(exc, "filename", None) else str(exc),
        )
    except (
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        OSError,
        PdfReadError,
        DecimalException,
    ) as exc:
        summary = dict(status="invalid", reason=str(exc))
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return CODES[summary["status"]]

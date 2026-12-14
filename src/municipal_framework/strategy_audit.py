"""Shared components extracted from strategy audit."""

from __future__ import annotations

import csv
import hashlib
import io
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from municipal_framework import text_similarity as ts
from municipal_framework.claim_candidates import candidates
from municipal_framework.document_text import clean_page, normalize, page_texts, units
from municipal_framework.strategy_audit_page import fmt

TRIAGE_ASSESSMENTS = {
    "supported", "partially_supported", "unsupported", "contradicted", "misleading",
    "outdated", "unverifiable", "not_testable", "not_a_claim", "duplicate", "not_checked",
}  # fmt: skip

LEGACY_LABELS = {"not_yet_verifiable": "insufficient_evidence", "outdated_input": "outdated"}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def store_path(raw: Path, digest: str) -> Path:
    return raw / "sha256" / digest


def corpus_import(config: dict, raw: Path, dirs: list[Path]) -> list[str]:
    """Copy owner-supplied files whose hash is in the corpus into the store (read-only)."""
    wanted = {d["sha256"]: d["id"] for d in config["corpus"]}
    wanted[config["target"]["sha256"]] = config["target"]["id"]
    wanted[config["action_plan"]["sha256"]] = config["action_plan"]["id"]
    added = []
    for folder in dirs:
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            digest = sha256(path)
            if digest not in wanted:
                continue
            target = store_path(raw, digest)
            if target.exists():
                if sha256(target) != digest:
                    raise ValueError(f"Corrupt store object {digest}")
                continue
            tmp = target.with_suffix(".partial")
            shutil.copyfile(path, tmp)
            if sha256(tmp) != digest:
                tmp.unlink()
                raise ValueError(f"Copy of {path} changed while copying")
            tmp.chmod(0o444)
            tmp.rename(target)
            added.append(wanted[digest])
    return sorted(added)


def corpus_status(config: dict, raw: Path) -> dict[str, bool]:
    docs = [config["target"], config["action_plan"], *config["corpus"]]
    return {d["id"]: store_path(raw, d["sha256"]).exists() for d in docs}


def document_units(path: Path, header_patterns=()) -> list[tuple[int, str]]:
    """Cleaned page texts (1-based page numbers)."""
    return [
        (i, clean_page(text, tuple(header_patterns)))
        for i, text in enumerate(page_texts(path), start=1)
    ]


def target_candidates(config: dict, pages: list[tuple[int, str]]) -> list[dict]:
    """Every sentence and bullet of the target with flags and its section number."""
    start = config["target"]["analytical_start_page"]
    all_units = []
    for page, text in pages:
        all_units.extend(units(text, page))
    rows = candidates(config["target"]["id"], all_units)
    section = "front"
    for unit, row in zip(all_units, rows, strict=True):
        if unit.page >= start and unit.kind == "heading":
            section = unit.text.split()[0].rstrip(".")
        elif unit.page >= start and section == "front":
            section = "2"
        row["section"] = section if unit.page >= start else "front"
        if unit.kind == "heading":
            row["empirical"] = False
    return rows


def _match_rule(section: str, entries: list[str]) -> int:
    """Length of the longest entry that is the section or its ancestor, -1 if none."""
    best = -1
    for entry in entries:
        if section == entry or section.startswith(entry + "."):
            best = max(best, len(entry))
    return best


def dispositions(config: dict, rows: list[dict], claims: list[dict]) -> None:
    """Assign each candidate a disposition; mutates ``rows``."""
    scope = config["scope"]
    fragment = re.compile(scope["fragment_pattern"])
    by_page = defaultdict(list)
    for claim in claims:
        by_page[claim["page"]].append((normalize(claim["quote"]), claim["id"]))
    for row in rows:
        norm = normalize(row["text"])
        linked = sorted(
            {
                cid
                for quote, cid in by_page.get(row["pdf_page"], ())
                if quote in norm or (len(norm) >= 15 and norm in quote)
            }
        )
        row["claims"] = linked
        if linked:
            row["disposition"], row["reason"] = "assessed", ""
            continue
        if row["kind"] == "heading":
            row["disposition"], row["reason"] = "heading", ""
            continue
        if fragment.match(row["text"].strip()):
            row["disposition"], row["reason"] = "fragment", ""
            continue
        assessed = _match_rule(row["section"], scope["assessed_sections"])
        excluded = max(
            ((_match_rule(row["section"], r["sections"]), r) for r in scope["out_of_scope"]),
            key=lambda x: x[0],
        )
        if excluded[0] > assessed:
            row["disposition"], row["reason"] = "out_of_scope", excluded[1]["reason"]
        elif not row["empirical"]:
            row["disposition"], row["reason"] = "non_empirical", ""
        else:
            row["disposition"], row["reason"] = "unassessed", scope["unassessed"]["reason"]


def apply_triage(rows: list[dict], triage: dict) -> None:
    """Attach the hand-written triage of unlinked empirical units; mutates ``rows``.

    Every unit still ``unassessed`` after the disposition rules must be triaged. A triaged
    unit keeps its rule-based reason and gets the disposition ``triaged``.
    """
    by_id = {r["id"]: r for r in rows}
    unknown = sorted(set(triage) - set(by_id))
    if unknown:
        raise ValueError(f"triage names unknown units: {unknown[:5]}")
    for uid, t in triage.items():
        row = by_id[uid]
        if row["disposition"] == "assessed":
            continue  # The private triage remains versioned after promotion to detailed review.
        if row["disposition"] not in {"unassessed", "out_of_scope"} or not row["empirical"]:
            raise ValueError(f"triaged unit {uid} is {row['disposition']}")
        if t["materiality"] not in {"H", "M", "L"} or t["assessment"] not in TRIAGE_ASSESSMENTS:
            raise ValueError(f"bad triage entry {uid}")
        if t["assessment"] == "duplicate" and not t.get("ref"):
            raise ValueError(f"duplicate without ref: {uid}")
        row["disposition"] = "triaged"
        row["materiality"] = t["materiality"]
        row["triage"] = t["assessment"]
        row["triage_note"] = t.get("note", "")
        row["triage_ref"] = t.get("ref", "")
    left = [r["id"] for r in rows if r["disposition"] == "unassessed"]
    if left:
        raise ValueError(f"{len(left)} unassessed units lack a triage entry: {left[:5]}")


def _read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def action_plan_rows(path: Path) -> list[dict]:
    """Rows of the action-plan table: measure code, priority letter and points."""
    text = "\n".join(page_texts(path))
    starts = [(m.start(), m.group(1)) for m in re.finditer(r"\n\s*(\d\.\d\.\d)\s*\n", text)]
    rows = []
    for k, (a, code) in enumerate(starts):
        b = starts[k + 1][0] if k + 1 < len(starts) else len(text)
        m = re.search(r"\s([ABC])\s*\n\s*(\d+)\s*\n", text[a:b])
        rows.append(
            {
                "code": code,
                "priority": m.group(1) if m else None,
                "points": int(m.group(2)) if m else None,
            }
        )
    return rows


def action_plan_printed_rows(path: Path) -> list[tuple[str, int]]:
    """(priority, points) of every printed row, including rows coded only "5.x" that
    action_plan_rows (which keys on full measure codes) does not count."""
    text = "\n".join(page_texts(path))
    return [
        (m.group(1), int(m.group(2))) for m in re.finditer(r"\s([ABC])\s*\n\s*(\d+)\s*\n", text)
    ]


AP_ROW_END = re.compile(r"\s([ABC])\s*\n\s*(\d+)\s*(\n|$)")

AP_CODE = re.compile(r"\d\.(\d\.\d|x)")

AP_PRIORITY = re.compile(r"(\d\.(?:\d|x))\s*[–-]?\s+")

AP_TYPES = (
    ("study", ("studie", "projekt", "pasport", "koncepce", "dokumentace")),
    ("maintenance", ("oprava", "údržb", "udržovací")),
    ("renewal", ("rekonstrukce", "revitalizace", "obnova", "modernizace", "regenerace")),
    ("new", ("výstavba", "vybudování", "doplnění", "nová", "nové", "nový", "zřízení")),
)


def action_plan_register(path: Path, header_pattern: re.Pattern) -> list[dict]:
    """Every printed row of the action-plan table with its columns and mechanical checks.

    The published table has seven columns: pillar, strategic priority, measure, measure
    code, activity, priority letter and points. It has no column for responsible body,
    cost, funding, timing or indicator.
    """
    document_pages = [header_pattern.sub("", page) for page in page_texts(path)]
    text = "\n".join(document_pages)
    page_boundaries = []
    end = 0
    for page in document_pages:
        end += len(page) + 1
        page_boundaries.append(end)
    rows, prev = [], 0
    for n, m in enumerate(AP_ROW_END.finditer(text), start=1):
        lines = [x.strip() for x in text[prev : m.start()].strip().split("\n") if x.strip()]
        prev = m.end()
        ci = next(i for i, x in enumerate(lines) if AP_CODE.fullmatch(x))
        head = " ".join(lines[:ci])
        pm = re.match(r"(?i)pilíř\s+(\d)\s*[–-]\s*", head)
        rest = head[pm.end() :]
        qm = AP_PRIORITY.search(rest)
        name = " ".join(" ".join(lines[ci + 1 :]).split())
        low = name.lower()
        kind = next((k for k, words in AP_TYPES if any(w in low for w in words)), "other")
        rows.append(
            {
                "row": n,
                "pdf_page": next(
                    i for i, stop in enumerate(page_boundaries, 1) if m.start(1) < stop
                ),
                "responsible_body": "",
                "cost": "",
                "funding_source": "",
                "timing": "",
                "outcome_indicator": "",
                "metadata_basis": "absent from public action-plan table",
                "pillar": pm.group(1),
                "pillar_label": " ".join(rest[: qm.start()].split()) if qm else rest,
                "priority_area": qm.group(1) if qm else "",
                "priority_and_measure_label": " ".join(rest[qm.end() :].split()) if qm else "",
                "code": lines[ci],
                "activity": name,
                "priority": m.group(1),
                "points": int(m.group(2)),
                "activity_type": kind,
            }
        )
    names = Counter(" ".join(r["activity"].lower().split()) for r in rows)
    labels: dict[str, set] = defaultdict(set)
    for r in rows:
        labels[r["pillar"]].add(r["pillar_label"])
    for r in rows:
        r["code_matches_pillar"] = r["code"][0] == r["pillar"]
        r["code_matches_priority_area"] = r["code"].startswith(r["priority_area"])
        r["duplicate_activity_name"] = names[" ".join(r["activity"].lower().split())] > 1
        r["pillar_label_variants"] = len(labels[r["pillar"]])
    return rows


MEASURE = re.compile(r"Opatření\s+(\d\.\d\.\d)\s*[:–-]?\s*([^\n]+)")


def strategy_measures(pages: list[tuple[int, str]], first: int, last: int) -> dict[str, dict]:
    """Measures headed "Opatření X.Y.Z <title>" in the pillar chapters (PDF pages first..last).

    The title is the rest of the heading line; a title wrapped onto a second line is cut.
    """
    found: dict[str, dict] = {}
    for page, text in pages:
        if first <= page <= last:
            for m in MEASURE.finditer(text):
                title = " ".join(m.group(2).split())
                new = {"code": m.group(1), "pdf_page": page, "title": title, "headings": 0}
                entry = found.setdefault(m.group(1), new)
                entry["headings"] += 1
                entry.setdefault("occurrences", []).append({"pdf_page": page, "title": title})
    return dict(sorted(found.items()))


def label_matches(title: str, label: str) -> bool:
    """True if some ending of the action-plan label (two words or more) starts the measure
    title of the strategy. The label joins priority and measure names, the title runs into
    the measure description, so neither can be compared whole."""
    t, words = normalize(title), normalize(label).split()
    return any(t.startswith(" ".join(words[k:])) for k in range(len(words) - 1))


def traceability(measures: dict, ap_rows: list[dict], logic: dict) -> str:
    """CSV: each strategy measure, its intervention logic (hand-written, logic) and the
    action-plan rows that cite its code."""
    if set(logic) != set(measures):
        raise ValueError(f"intervention logic and measures differ: {set(logic) ^ set(measures)}")
    by_code: dict[str, list[dict]] = defaultdict(list)
    for r in ap_rows:
        by_code[r["code"]].append(r)
    buf = io.StringIO()
    fields = ["code", "pdf_page", "title", "in_strategy", "headings", "chain", "logic",
              "logic_ref", "action_plan_label", "label_match",
              "activities", "priority_a", "priority_b", "priority_c", "max_points"]  # fmt: skip
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    for code in sorted(set(measures) | set(by_code)):
        acts = by_code.get(code, [])
        m = measures.get(code, {})
        labels = sorted({r["priority_and_measure_label"] for r in acts})
        match = ""
        if m and acts:
            hits = [label_matches(m["title"], x) for x in labels]
            match = "all" if all(hits) else "some" if any(hits) else "none"
        w.writerow(
            {
                "code": code,
                "pdf_page": m.get("pdf_page", ""),
                "title": m.get("title", ""),
                "in_strategy": str(code in measures).lower(),
                "headings": m.get("headings", 0),
                "chain": logic.get(code, {}).get("chain", ""),
                "logic": logic.get(code, {}).get("assessment", ""),
                "logic_ref": logic.get(code, {}).get("ref", ""),
                "action_plan_label": " | ".join(labels),
                "label_match": match,
                "activities": len(acts),
                "priority_a": sum(r["priority"] == "A" for r in acts),
                "priority_b": sum(r["priority"] == "B" for r in acts),
                "priority_c": sum(r["priority"] == "C" for r in acts),
                "max_points": max((r["points"] for r in acts), default=""),
            }
        )
    return buf.getvalue()


def intervention_rows(measures: dict, logic: dict, ap_rows: list[dict]) -> list[dict]:
    references = Counter(row["code"] for row in ap_rows)
    rows = []
    for code, measure in measures.items():
        review = logic[code]
        for index, occurrence in enumerate(measure["occurrences"], 1):
            ambiguity = measure["headings"] > 1
            component = review.get("occurrences", {}).get(index, {})
            if ambiguity and not component:
                raise ValueError(f"{code}: repeated code requires separate chain review")
            rows.append(
                {
                    "id": f"{code}#{index}" if ambiguity else code,
                    "code": code,
                    "pdf_page": occurrence["pdf_page"],
                    "intervention_text": occurrence["title"],
                    "expected_outcome": component.get("outcome", review["outcome"]),
                    "mechanism_type": component.get("chain", review["chain"]),
                    "assessment": component.get("assessment", review["assessment"]),
                    "counterevidence_and_conditions": component.get("note", review["note"]),
                    "evidence_ref": review.get("ref", ""),
                    "activity_count_assigned": None if ambiguity else references[code],
                    "activity_count_shared_code": references[code] if ambiguity else None,
                    "activity_link_status": "ambiguous shared code" if ambiguity else "by code",
                    "implementation_confirmed": False,
                    "human_approval": "pending",
                }
            )
    return rows


def rows_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: str(v).lower() if isinstance(v, bool) else v for k, v in r.items()})
    return buf.getvalue()


def evaluate(check: dict, values: dict) -> bool | None:
    v = values[check["value"]]["value"]
    rel = check["relation"]
    if rel == "none":
        return None
    if rel == "equal":
        return float(v) == float(check["claimed"])
    if rel == "approx":
        c = float(check["claimed"])
        return abs(float(v) - c) <= check["tol"] * abs(c)
    if rel in {"range", "contains"}:
        return check["lo"] <= float(v) <= check["hi"]
    if rel == "below_value":
        return float(values[check["other"]]["value"]) >= float(v)
    raise ValueError(f"Unknown relation {rel}")


PLACEHOLDER = re.compile(r"\{([A-Z0-9][A-Z0-9-]*[A-Z0-9])(\|abs)?(?::(\d))?\}")


def fill(text: str, values: dict) -> str:
    """Replace ``{ID}``, ``{ID|abs}`` and ``{ID:N}`` with formatted evidence values."""

    def repl(m):
        v = values[m.group(1)]["value"]
        if m.group(2) and not isinstance(v, str):
            v = abs(v)
        return fmt(v, int(m.group(3)) if m.group(3) else None)

    return PLACEHOLDER.sub(repl, text or "")


def resolve_claims(config, claims, values, rows, pages):
    page_norm = {p: normalize(t) for p, t in pages}
    out = []
    for c in claims:
        quote_ok = normalize(c["quote"]) in page_norm.get(c["page"], "")
        checks = []
        for check in c.get("checks", []):
            checks.append(
                {
                    **check,
                    "evidence_value": values[check["value"]]["value"],
                    "holds": evaluate(check, values),
                }
            )
        used = sorted(
            {ch["value"] for ch in c.get("checks", [])}
            | {
                m.group(1)
                for field in ("explanation", "counterevidence", "reassessment")
                for m in PLACEHOLDER.finditer(c.get(field, "") or "")
            }
        )
        units_linked = [r["id"] for r in rows if c["id"] in r["claims"]]
        verify = [
            f"Plán: {config['target']['url']}, PDF s. {c['page']} "
            f"(tištěná s. {c['page'] - config['target']['page_offset']})."
        ]
        for key in used:
            ins = ", ".join(sorted(values[key]["inputs"]))
            verify.append(f"{key}: {values[key]['label']} ({values[key]['period']}) – {ins}")
        if command := config.get("verification_command"):
            verify.append(command)
        out.append(
            {
                "id": c["id"],
                "legacy": c.get("legacy", []),
                "document": config["target"]["id"],
                "document_sha256": config["target"]["sha256"],
                "pdf_page": c["page"],
                "printed_page": c["page"] - config["target"]["page_offset"],
                "quote": c["quote"],
                "quote_verified": quote_ok,
                "part": c.get("part", ""),
                "type": c["type"],
                "topic": c["topic"],
                "geography": c["geography"],
                "period": c["period"],
                "cited_source": c["cited_source"],
                "verdict_at_preparation": c["verdict_at_preparation"],
                "verdict_current": c.get("verdict_current", c["verdict_at_preparation"]),
                "explanation": fill(c["explanation"], values),
                "counterevidence": fill(c.get("counterevidence", ""), values),
                "uncertainty": fill(c.get("uncertainty", ""), values),
                "subsequent": fill(c.get("subsequent", ""), values),
                "reassessment": fill(c.get("reassessment", ""), values),
                "checks": checks,
                "evidence_values": used,
                "units": units_linked,
                "source_context": [r["text"] for r in rows if r["id"] in units_linked],
                "verification": verify,
                "human_review": "pending",
            }
        )
    return out


ALTERNATIVES = [
    "společný starší zdroj (například dokument města nebo územně analytické podklady)",
    "stejná statistická tabulka zpracovaná nezávisle",
    "šablona nebo metodika předepisující strukturu textu",
    "převzetí se souhlasem nebo v rámci zakázky, které se z textu nepozná",
]


def similarity(config, pages, raw, verified=None):
    verified = verified or {}
    target_id = config["target"]["id"]
    tgt_units = []
    for page, text in pages:
        tgt_units.extend(units(text, page))
    tgt_rows = candidates(target_id, tgt_units)
    target = ts.prepare(target_id, [(r["id"], u) for r, u in zip(tgt_rows, tgt_units, strict=True)])
    corpus = {}
    meta = {}
    missing = []
    for doc in config["corpus"]:
        path = store_path(raw, doc["sha256"])
        if not path.exists():
            missing.append(doc["id"])
            continue
        doc_units = []
        for page, text in document_units(path):
            doc_units.extend(units(text, page))
        rows = candidates(doc["id"], doc_units)
        corpus[doc["id"]] = ts.prepare(
            doc["id"], [(r["id"], u) for r, u in zip(rows, doc_units, strict=True)]
        )
        meta[doc["id"]] = doc
    s = config["similarity"]
    result = ts.compare(
        target,
        corpus,
        boilerplate_docs=s["boilerplate_docs"],
        near_threshold=s["near_threshold"],
        lexical_threshold=s["lexical_threshold"],
        min_tokens=s["min_tokens"],
    )
    errors = ts.known_errors({target_id: target, **corpus}, config["known_errors"])
    by_uid = {p.uid: p for p in target}

    groups = []
    for p in result["passage"]:
        material = (
            p["containment"] >= s["material_containment"]
            and p["shared_7grams"] >= s["material_min_grams"]
            and p["boilerplate_share"] <= s["material_max_boilerplate"]
        )
        if not material:
            continue
        doc = meta[p["source_document"]]
        src_units = corpus[p["source_document"]]
        grams = set().union(*(by_uid[u].grams7 for u in p["target_units"]))
        src_hit = [q for q in src_units if q.grams7 & grams]
        tgt_text = " ".join(by_uid[u].unit.text for u in p["target_units"])
        src_text = " ".join(q.unit.text for q in src_hit)
        checked = verified.get(p["id"], {})
        visual_page = checked.get("source_pdf_page")
        aligned_sources = [q for q in src_hit if visual_page is None or q.unit.page == visual_page]
        # Align the joined passages, not unit pairs: text units can split a shared passage,
        # and a short shared citation would then outrank the shared sentences (S46 FR-007).
        aligned_left, aligned_right, aligned_length = ts.aligned_excerpt(
            tgt_text, " ".join(q.unit.text for q in aligned_sources)
        )
        left_page = next(
            (
                by_uid[u].unit.page
                for u in p["target_units"]
                if aligned_left and aligned_left[:40] in by_uid[u].unit.text
            ),
            by_uid[p["target_units"][0]].unit.page,
        )
        right_page = next(
            (
                q.unit.page
                for q in aligned_sources
                if aligned_right and aligned_right[:40] in q.unit.text
            ),
            visual_page,
        )
        target_cites = ts.citations(tgt_text)
        source_cites = ts.citations(src_text)
        shared_numbers = sorted(ts.distinctive_numbers(tgt_text) & ts.distinctive_numbers(src_text))
        err = sorted(
            {e["error"] for e in errors if e["unit"] in p["target_units"]}
            & {e["error"] for e in errors if e["document"] == doc["id"]}
        )
        groups.append(
            {
                "id": p["id"],
                "source_document": doc["id"],
                "source_title": doc["title"],
                "source_date": str(doc["date"]),
                "source_url": doc["url"],
                "source_reuse": doc["reuse"],
                "target_pages": p["target_pages"],
                "source_pages": sorted({q.unit.page for q in src_hit}),
                "method": "passage (7-gramy stemů) + near-duplicate",
                "containment": p["containment"],
                "shared_7grams": p["shared_7grams"],
                "boilerplate_share": p["boilerplate_share"],
                "target_text": tgt_text,
                "source_text": src_text,
                "aligned_excerpt": {
                    "target": aligned_left,
                    "source": aligned_right,
                    "matching_stems": aligned_length,
                    "target_page": left_page,
                    "source_page": right_page,
                },
                "independent_review": checked,
                "target_citations": target_cites,
                "source_citations": source_cites,
                "shared_numbers": shared_numbers,
                "shared_unusual_values": err,
                "chronology": (
                    f"Zdroj ({doc['date']}) je datován dříve než plán "
                    f"({config['target']['date']}); pořadí vydání neurčuje směr převzetí."
                ),
                "alternative_explanations": ALTERNATIVES,
                "human_review": "pending",
            }
        )
    counts = {k: len(v) for k, v in result.items()}
    lexical_by_doc = Counter(r["source_document"] for r in result["lexical"])
    return {
        "target": target_id,
        "corpus": [
            {
                k: d[k]
                for k in (
                    "id",
                    "title",
                    "kind",
                    "authorship",
                    "date",
                    "url",
                    "sha256",
                    "relation",
                    "reuse",
                )
            }
            | {"available": d["id"] in corpus}
            for d in config["corpus"]
        ],
        "missing": missing,
        "gaps": config["corpus_gaps"],
        "parameters": s,
        "counts": counts,
        "lexical_candidates_by_document": dict(sorted(lexical_by_doc.items())),
        "known_errors": errors,
        "material_matches": groups,
        "exact": result["exact"],
        "near_duplicate": result["near_duplicate"],
        "lexical": result["lexical"],
        "numbers": result["numbers"],
        "passages": result["passage"],
    }


def candidates_csv(rows) -> str:
    buf = io.StringIO()
    fields = [
        "id",
        "pdf_page",
        "section",
        "kind",
        "flags",
        "empirical",
        "disposition",
        "reason",
        "claims",
        "materiality",
        "triage",
        "triage_ref",
        "triage_note",
        "text",
    ]
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow(
            {
                **{k: r[k] for k in fields if k in r},
                "flags": ";".join(r["flags"]),
                "claims": ";".join(r["claims"]),
                "empirical": str(r["empirical"]).lower(),
            }
        )
    return buf.getvalue()


def summary(config, rows, claims, sim) -> dict:
    disp = Counter(r["disposition"] for r in rows)
    emp = Counter(r["disposition"] for r in rows if r["empirical"])
    out_reason = Counter(
        r["reason"] for r in rows if r["disposition"] == "out_of_scope" and r["empirical"]
    )
    if sum(disp.values()) != len(rows) or sum(emp.values()) != sum(r["empirical"] for r in rows):
        raise ValueError("Coverage dispositions do not reconcile")
    return {
        "target": config["target"]["id"],
        "triage_pending": sum(r.get("triage") == "not_checked" for r in rows),
        "triage_duplicates": sum(r.get("triage") == "duplicate" for r in rows),
        "material_unchecked_triage": sum(
            r.get("triage") == "not_checked" and r.get("materiality") in {"H", "M"} for r in rows
        ),
        "units_linked_to_detailed_claims": disp["assessed"],
        "units": len(rows),
        "empirical_units": sum(1 for r in rows if r["empirical"]),
        "dispositions": dict(sorted(disp.items())),
        "empirical_dispositions": dict(sorted(emp.items())),
        "empirical_out_of_scope_by_reason": dict(sorted(out_reason.items())),
        "triage_by_assessment": dict(
            sorted(Counter(r["triage"] for r in rows if r["disposition"] == "triaged").items())
        ),
        "triage_by_materiality": dict(
            sorted(Counter(r["materiality"] for r in rows if r["disposition"] == "triaged").items())
        ),
        "claims": len(claims),
        "quotes_verified": sum(c["quote_verified"] for c in claims),
        "verdicts_at_preparation": dict(
            sorted(Counter(c["verdict_at_preparation"] for c in claims).items())
        ),
        "verdicts_current": dict(sorted(Counter(c["verdict_current"] for c in claims).items())),
        "similarity_counts": sim["counts"],
        "material_matches": len(sim["material_matches"]),
        "corpus_available": sum(1 for d in sim["corpus"] if d["available"]),
        "corpus_total": len(sim["corpus"]),
    }

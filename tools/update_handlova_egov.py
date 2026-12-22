"""Private, non-destructive comparison of versioned eGov exports."""
import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
from collections import Counter
from datetime import date
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree

from import_handlova_egov import SOURCE, import_export

RSS_LANDING = "https://zmluvy.egov.sk/egov/rss/place:337"
FEEDS = ("vsetky", "zmluvy", "faktury", "objednavky")
RSS_URL = RSS_LANDING + "/type:vsetky"
ATOM = "{http://www.w3.org/2005/Atom}"
LIMIT = 2_000_000
DETAIL = re.compile(r"https?://zmluvy\.egov\.sk/egov/detail/id:(\d+)", re.I)


def file_hash(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_documents(path):
    """Only opened on fresh databases produced by the phase 1 importer."""
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        return {
            source_id: (kind, json.loads(raw))
            for source_id, kind, raw in db.execute(
                "SELECT source_id, document_type, raw_json FROM documents"
            )
        }


def compare(old, new):
    added, missing = sorted(new.keys() - old.keys()), sorted(old.keys() - new.keys())
    changed = []
    fields = Counter()
    for key in sorted(old.keys() & new.keys()):
        old_type, old_raw = old[key]
        new_type, new_raw = new[key]
        differences = [
            field for field in sorted(old_raw.keys() | new_raw.keys())
            if old_raw.get(field) != new_raw.get(field)
        ]
        if old_type != new_type:
            differences.append("document_type")
        if differences:
            changed.append({"source_id": key, "changed_fields": differences})
            fields.update(differences)
    summary = {
        "added": len(added),
        "changed": len(changed),
        "missing_from_export": len(missing),
        "unchanged": len(old.keys() & new.keys()) - len(changed),
        "changed_field_counts": dict(sorted(fields.items())),
    }
    details = {"added": added, "changed": changed, "missing_from_export": missing}
    return summary, details


def decision(old_report, new_report, delta):
    reasons = []
    old_date = date.fromisoformat(old_report["export_date"])
    new_date = date.fromisoformat(new_report["export_date"])
    if new_date < old_date:
        reasons.append("older_export")
    if new_report["coverage"] != "count_matched":
        reasons.append("candidate_count_unverified")
    if delta["missing_from_export"]:
        reasons.append("missing_ids_require_review")
    if new_date == old_date and any(
        delta[key] for key in ("added", "changed", "missing_from_export")
    ):
        reasons.append("same_day_change_requires_order_verification")
    if reasons:
        return "review_required", reasons
    if not any(delta[k] for k in ("added", "changed", "missing_from_export")):
        return "no_document_changes", []
    return "candidate_for_private_use", []


def write_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )


def compare_exports(reference, candidate, output, reference_count=None, candidate_count=None):
    """Import both inputs into a private, immutable comparison bundle.

    Never deletes/overwrites the prior export or returns a deletion verdict.
    Count match is necessary, not sufficient, for accepting a candidate.
    """
    reference, candidate, output = map(Path, (reference, candidate, output))
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Restrict the staged and final bundle to the owner, including its raw sources.
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "bundle"
        stage.mkdir(mode=0o700)
        for source, name in ((reference, "reference"), (candidate, "candidate")):
            shutil.copyfile(source, stage / f"{name}.zip")
        old_report = import_export(
            stage / "reference.zip", stage / "reference.sqlite", reference_count
        )
        new_report = import_export(
            stage / "candidate.zip", stage / "candidate.sqlite", candidate_count
        )
        old = read_documents(stage / "reference.sqlite")
        new = read_documents(stage / "candidate.sqlite")
        counts, details = compare(old, new)
        status, reasons = decision(old_report, new_report, counts)
        summary = {
            "contract_version": "1.0.0",
            "source": SOURCE,
            "reference": old_report,
            "candidate": new_report,
            "delta": counts,
            "status": status,
            "reasons": reasons,
            "automatic_replacement": False,
            "distribution": "private_snapshot_only",
        }
        write_json(stage / "audit.json", summary)
        write_json(stage / "private_delta.json", details)
        inventory = {p.name: file_hash(p) for p in sorted(stage.iterdir())}
        write_json(stage / "sha256.json", inventory)
        for p in stage.iterdir():
            p.chmod(0o600)
        # Exclusive destination claim. No old snapshot is ever overwritten.
        output.mkdir(mode=0o700)
        try:
            for p in stage.iterdir():
                os.replace(p, output / p.name)
            (output / "READY").touch(mode=0o600, exist_ok=False)
        except BaseException:
            shutil.rmtree(output)
            raise
    return summary


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, "Redirect requires review", headers, fp)


def parse_rss(data, feed="vsetky"):
    """Read verified eGov RSS 2.0 shape, fail closed on wrong source or invalid items."""
    if feed not in FEEDS or len(data) > LIMIT:
        raise ValueError("Unacceptable RSS feed or size")
    decoded = data.decode("utf-8-sig")
    if re.search(r"<!\s*(DOCTYPE|ENTITY)", decoded, re.I):
        raise ValueError("Unacceptable RSS declaration")
    root = ElementTree.fromstring(decoded)
    channel = root.find("channel")
    if root.tag != "rss" or root.get("version") != "2.0" or channel is None:
        raise ValueError("Expected RSS 2.0 channel")
    source = RSS_LANDING + "/type:" + feed
    self_links = [
        link.get("href") for link in channel.findall(ATOM + "link")
        if link.get("rel") == "self"
    ]
    if channel.findtext("link") != SOURCE or self_links != [source]:
        raise ValueError("Unexpected RSS channel identity")
    items = channel.findall("item")
    if not items:
        raise ValueError("Empty feed requires verification")
    ids = set()
    dates = []
    for item in items:
        link = (item.findtext("link") or "").strip()
        match = DETAIL.fullmatch(link)
        if not match or match[1] in ids or item.findtext("guid") != link:
            raise ValueError("Invalid or duplicate RSS item identity")
        published = parsedate_to_datetime(item.findtext("pubDate") or "")
        if published.tzinfo is None:
            raise ValueError("RSS publication date lacks timezone")
        ids.add(match[1])
        dates.append(published)
    return {
        "items": len(items),
        "recognized_unique_ids": len(ids),
        "recognized_ids_sha256": hashlib.sha256(
            "\n".join(sorted(ids)).encode("ascii")
        ).hexdigest(),
        "first_publication": min(dates).isoformat(),
        "last_publication": max(dates).isoformat(),
        "unrecognized_or_duplicate_items": 0,
        "signal_only": True,
        "live_format_verified": True,
    }


def probe_rss(feed="vsetky"):
    if feed not in FEEDS:
        raise ValueError("Unknown RSS feed")
    source = RSS_LANDING + "/type:" + feed
    try:
        request = Request(source, headers={
            "User-Agent": "MunicipalDevelopmentFramework/0.2 (RSS availability check)",
            "Accept": "application/rss+xml, application/xml, text/xml",
        })
        with build_opener(NoRedirect()).open(request, timeout=15) as result:
            if result.status != 200:
                return {"source": source, "status": "unverified",
                        "reason": "unexpected_http_status", "http_status": result.status}
            content_type = result.headers.get_content_type()
            if content_type not in {"application/rss+xml", "application/xml", "text/xml"}:
                return {"source": source, "status": "unverified",
                        "reason": "unexpected_content_type", "http_status": result.status}
            data = result.read(LIMIT + 1)
        return {"source": source, "status": "observed", "http_status": 200,
                **parse_rss(data, feed)}
    except HTTPError as exc:
        return {"source": source, "status": "unavailable", "http_status": exc.code}
    except (URLError, TimeoutError, OSError):
        return {"source": source, "status": "unavailable", "reason": "transport_error"}
    except (ValueError, ElementTree.ParseError):
        return {"source": source, "status": "unverified", "reason": "unexpected_format"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    update = commands.add_parser("compare")
    update.add_argument("reference", type=Path)
    update.add_argument("candidate", type=Path)
    update.add_argument("output", type=Path)
    update.add_argument("--reference-count", type=int)
    update.add_argument("--candidate-count", type=int)
    rss = commands.add_parser("rss")
    rss.add_argument("--feed", choices=(*FEEDS, "all"), default="vsetky")
    args = parser.parse_args()
    if args.command == "rss":
        feeds = FEEDS if args.feed == "all" else (args.feed,)
        results = {feed: probe_rss(feed) for feed in feeds}
        result = results[args.feed] if args.feed != "all" else {
            "feeds": results,
            "status": "observed" if all(
                value["status"] == "observed" for value in results.values()
            ) else "partial",
            "signal_only": True,
        }
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0 if result["status"] == "observed" else 2
    result = compare_exports(
        args.reference, args.candidate, args.output, args.reference_count, args.candidate_count
    )
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result["status"] != "review_required" else 2


if __name__ == "__main__":
    raise SystemExit(main())

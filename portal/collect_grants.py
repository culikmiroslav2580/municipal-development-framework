"""Daily public-link discovery; never infers eligibility, deadlines or open status."""
import argparse
import gzip
import hashlib
import json
import re
import unicodedata
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grant_itms import pages, extract, replay
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
LIMIT = 4_000_000


def normalize(value):
    return "".join(c for c in unicodedata.normalize("NFKD", value.lower())
                   if not unicodedata.combining(c))


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.href = None
        self.parts = []
        self.ignored = []

    def handle_starttag(self, tag, attrs):
        if tag in {"nav", "footer", "script", "style", "header"}:
            self.ignored.append(tag)
        if tag == "a" and not self.ignored:
            self.href = dict(attrs).get("href")
            self.parts = []

    def handle_data(self, data):
        if self.href and not self.ignored:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if self.ignored and tag == self.ignored[-1]:
            self.ignored.pop()
        if tag == "a" and self.href:
            title = " ".join(" ".join(self.parts).split())
            self.links.append((self.href, title))
            self.href = None


def canonical(url, source):
    p = urlsplit(urljoin(source["url"], url))
    if (p.scheme != "https" or p.hostname not in source["hosts"]
            or p.username or p.password or p.port not in (None, 443)):
        return None
    query = urlencode(sorted((k, v) for k, v in parse_qsl(p.query)
                             if not k.startswith("utm_") and k not in {"fbclid", "gclid"}))
    return urlunsplit(("https", p.hostname, p.path.rstrip("/") + "/" if "." not in p.path.rsplit("/", 1)[-1] else p.path, query, ""))


def discover(raw, source, topics):
    parser = Links()
    parser.feed(raw)
    found = {}
    general = {"vyzvy", "vyzva", "dotacie", "aktualne vyzvy a specifikacie",
               "harmonogram planovanych vyziev", "program slovensko", "viac", "detail", "archiv"}
    for href, title in parser.links:
        try:
            url = canonical(href, source)
        except ValueError:
            continue
        key = normalize(title)
        if not url or url == canonical(source["url"], source) or key in general or len(title) < 8:
            continue
        if source.get("path_pattern") and not re.search(source["path_pattern"], url):
            continue
        categories = [name for name, stems in topics.items() if any(stem in key for stem in stems)]
        signal = re.search(r"vyzv|dotac|podpor|harmonogram|grant|financov|prispev", key)
        if not signal and not categories:
            continue
        if source["kind"] == "schedule" and not re.search(r"harmonogram.*20[0-9]{2}", key):
            continue
        if re.search(r"hodnotitel|cookies|vyhladav|kontakt|ochrana osob|funkciu riaditel", key):
            continue
        row = {"url": url, "title": title[:350], "topics": categories}
        if url not in found or len(row["title"]) > len(found[url]["title"]):
            found[url] = row
    return sorted(found.values(), key=lambda row: row["url"])


def fetch(source):
    request = Request(source["url"], headers={"User-Agent": "MunicipalDevelopmentFramework/1.0 public grant monitoring"})
    with urlopen(request, timeout=25) as response:
        if not canonical(response.geturl(), source):
            raise ValueError("Unexpected final URL")
        if response.headers.get_content_type() != "text/html":
            raise ValueError("Expected HTML")
        raw = response.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("Response exceeds limit")
        return raw.decode(response.headers.get_content_charset() or "utf-8", errors="replace")


def update(registry, old, date, loader=fetch, api_pages=pages, archive=None):
    states = {row["id"]: row for row in old.get("sources", [])}
    leads = {(row["source"], row["url"]): dict(row) for row in old.get("leads", [])}
    results = []
    calls = old.get("calls", [])
    history = list(old.get("history", []))
    for src in registry["sources"]:
        previous = states.get(src["id"], {})
        state = {"id": src["id"], "last_success": previous.get("last_success"),
                 "fingerprint": previous.get("fingerprint"), "count": previous.get("count", 0)}
        try:
            if src.get("adapter") == "itms":
                found = sorted((extract(row, date) for row in api_pages(archive=archive)),
                               key=lambda row: row["api_id"])
                if not found:
                    raise ValueError("Empty ITMS catalogue")
            else:
                raw = loader(src)
                if archive:
                    Path(archive).mkdir(parents=True, exist_ok=True)
                    (Path(archive) / (src["id"] + ".html.gz")).write_bytes(
                        gzip.compress(raw.encode(), mtime=0))
                found = discover(raw, src, registry["topics"])
            if not found:
                raise ValueError("No matching links; source layout or availability needs review")
            fingerprint = hashlib.sha256(json.dumps(found, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
            state.update(status=("baseline" if not state["fingerprint"] else
                                 "unchanged" if state["fingerprint"] == fingerprint else "changed"),
                         last_success=date, fingerprint=fingerprint, count=len(found))
            if src.get("adapter") == "itms":
                calls = found
                if previous.get("status") == "error" or state["status"] != "unchanged":
                    history.append(dict(source=src["id"], on=date, status=state["status"],
                                        fingerprint=fingerprint))
                results.append(state)
                continue
            for row in leads.values():
                if row["source"] == src["id"]:
                    row["present"] = False
            for row in found:
                key = (src["id"], row["url"])
                prior = leads.get(key, {})
                leads[key] = dict(row, source=src["id"], first_seen=prior.get("first_seen", date),
                                  last_seen=date, present=True,
                                  changed_on=date if prior and (prior["title"] != row["title"] or prior["topics"] != row["topics"]) else prior.get("changed_on"))
        except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
            state.update(status="error", error=f"{type(exc).__name__}: {exc}"[:240])
        if state["status"] != "unchanged" or previous.get("status") == "error":
            history.append(dict(source=src["id"], on=date, status=state["status"]))
        results.append(state)
    return {"schema_version": 2, "calls": calls, "history": history, "checked_on": date, "sources": results,
            "leads": sorted(leads.values(), key=lambda row: (row["source"], row["url"]))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=BASE / "data/grant-sources.json")
    parser.add_argument("--snapshot", type=Path, default=BASE / "data/grant-snapshot.json")
    parser.add_argument("--archive", type=Path)
    check = parser.add_mutually_exclusive_group()
    check.add_argument("--probe-itms", action="store_true",
                       help="Check all ITMS pages without writing the snapshot")
    check.add_argument("--replay-itms", type=Path, metavar="ARCHIVE",
                       help="Validate a complete raw ITMS archive offline")
    parser.add_argument("--as-of", type=date.fromisoformat,
                        help="Original collection date for archive replay")
    parser.add_argument("--require-all", action="store_true",
                        help="Do not write a snapshot unless all sources succeed")
    args = parser.parse_args()
    if args.as_of and not args.replay_itms:
        parser.error("--as-of requires --replay-itms")
    if args.replay_itms:
        if not args.as_of or args.as_of > datetime.now(timezone.utc).date():
            parser.error("--replay-itms requires a non-future original --as-of date")
        try:
            result = replay(args.replay_itms, args.as_of.isoformat())
        except (OSError, EOFError, ValueError, KeyError, TypeError) as exc:
            print(f"ITMS replay failed: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(result, sort_keys=True))
        return 0
    if args.probe_itms:
        try:
            count = sum(1 for _ in pages(archive=args.archive))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f"ITMS probe failed: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        print(f"ITMS probe: {count} unique records")
        return int(count == 0)
    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    old = json.loads(args.snapshot.read_text(encoding="utf-8")) if args.snapshot.exists() else {}
    result = update(registry, old, datetime.now(timezone.utc).date().isoformat(), archive=args.archive)
    failed = any(s["status"] == "error" for s in result["sources"])
    if args.require_all and failed:
        print("Snapshot left unchanged: one or more sources failed", file=sys.stderr)
    else:
        tmp = args.snapshot.with_suffix(".tmp")
        tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(args.snapshot)
    print(f"{len(result['leads'])} links; {sum(s['status'] != 'error' for s in result['sources'])}/{len(result['sources'])} sources successful")
    for state in result["sources"]:
        print(f'{state["id"]}: {state["status"]}; {state["count"]} records; '
              f'last success {state["last_success"] or "none"}'
              + (f'; {state["error"]}' if state.get("error") else ""))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())

"""Collect official source fingerprints; changes are leads, not verified legal events."""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from urllib.request import Request, urlopen
from urllib.parse import urljoin, urlsplit

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
from legislative_relevance import POLICY_VERSION, canonical_url, triage
import gazette_scan
REGISTRY = BASE / "data/legislative-sources.json"
OUTPUT = BASE / "data/legislative-snapshot.json"
MAX_BYTES = 5_000_000


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0
        self.links = []
        self.anchor = None

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav", "header", "footer"):
            self.skip += 1
        if tag == "a" and not self.skip:
            self.anchor = (dict(attrs).get("href"), [])

    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "header", "footer") and self.skip:
            self.skip -= 1
        if tag == "a" and self.anchor:
            self.links.append(self.anchor)
            self.anchor = None

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)
            if self.anchor:
                self.anchor[1].append(data)


def classify(title, topics):
    # Match the beginning of a word, not arbitrary substrings (e.g. návod).
    return [topic["name"] for topic in topics
            if (any(re.search(r"(?<!\w)" + re.escape(word.casefold()), title.casefold())
                    for word in topic["keywords"]) or
                any(re.search(r"(?<![\d/])" + re.escape(law).replace("/", r"\s*/\s*") +
                              r"(?![\d/])", title) for law in topic.get("law_ids", [])))]


def parse_feed(raw, source, topics):
    """RSS/Atom discovery only. Reject empty, malformed and off-domain feeds."""
    if re.search(br"<!\s*(?:DOCTYPE|ENTITY)", raw, re.I):
        raise ValueError("DTD/entity declarations not accepted")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError("Invalid RSS/Atom document") from exc
    if root.tag == "rss":
        entries = root.findall("./channel/item")
        pairs = [(item.findtext("title"), item.findtext("link")) for item in entries]
    elif root.tag == "{http://www.w3.org/2005/Atom}feed":
        ns = "{http://www.w3.org/2005/Atom}"
        entries = root.findall(ns + "entry")
        pairs = [(item.findtext(ns + "title"),
                  next((a.get("href") for a in item.findall(ns + "link")
                        if a.get("rel", "alternate") == "alternate"), None))
                 for item in entries]
    else:
        raise ValueError("Expected RSS or Atom feed")
    records = {}
    for title, href in pairs:
        title = re.sub(r"\s+", " ", title or "").strip()
        url = canonical_url(urljoin(source["url"], href or "")) if href else None
        if not title or not url or urlsplit(url).hostname not in source["hosts"]:
            continue
        records[url] = title
    if not records:
        raise ValueError("No usable official feed entries; coverage unknown")
    leads = []
    for url, title in sorted(records.items()):
        categories = classify(title, topics)
        if categories:
            leads.append(dict(title=title[:350], url=url, categories=categories,
                              status="neoverený odkaz", deadline=None))
    fingerprint = hashlib.sha256(json.dumps(records, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    return fingerprint, leads


def collect(source, topics):
    request = Request(source["url"], headers={"User-Agent": "MDF-Handlova/1.0 (public source monitoring)"})
    with urlopen(request, timeout=25) as response:
        if source.get("hosts") and urlsplit(response.geturl()).hostname not in source["hosts"]:
            raise ValueError("Unexpected final source domain")
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("Source exceeds size limit")
        if source.get("format") == "feed":
            return parse_feed(raw, source, topics)
        if response.headers.get_content_type() != "text/html":
            raise ValueError("Expected HTML source")
        charset = response.headers.get_content_charset() or "utf-8"
        page = Page()
        page.feed(raw.decode(charset, errors="replace"))
        normalized = re.sub(r"\s+", " ", " ".join(page.parts)).strip()
        if "povoľte JavaScript" in normalized and len(normalized) < 1500:
            raise ValueError("JavaScript shell; no usable HTML content")
        if not normalized:
            raise ValueError("No readable content")
        leads = {}
        usable = 0
        for href, parts in page.links:
            title = re.sub(r"\s+", " ", " ".join(parts)).strip()
            if not href or len(title) < 12:
                continue
            url = urljoin(response.geturl(), href)
            if not canonical_url(url):
                continue
            # Targeted registers must actually contain detail links, not just
            # a search form, nav, cookie wall or generic HTTP 200 response.
            if source.get("detail_pattern"):
                if urlsplit(url).hostname not in source["hosts"] or not re.search(source["detail_pattern"], url, re.I):
                    continue
                usable += 1
            categories = classify(title, topics)
            if categories:
                leads[url] = dict(title=title[:350], url=url, categories=categories,
                                  status="neoverený odkaz", deadline=None)
        if source.get("detail_pattern") and not usable:
            raise ValueError("No usable legislative detail links; coverage unknown")
        return hashlib.sha256(normalized.encode()).hexdigest(), list(leads.values())


def main():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    old = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    previous = {row["id"]: row for row in old.get("sources", [])}
    now = datetime.now(timezone.utc).isoformat()
    rows = []
    history = old.get("history", [])
    leads = {(item["source"], item["url"]): item for item in old.get("leads", [])}
    # Compare canonical identities across sources, including legacy captures.
    previously_seen = {canonical_url(item["url"]) for item in leads.values()}
    for source in registry["sources"]:
        prior = previous.get(source["id"], {})
        if prior.get("url") != source["url"]:
            prior = {}
        row = dict(id=source["id"], url=source["url"], checked_at=now,
                   fingerprint=prior.get("fingerprint"), last_success=prior.get("last_success"),
                   policy_version=prior.get("policy_version"))
        try:
            scan_error = None
            if source.get("format") == "gazette":
                fingerprint, found, scan_state, scan_error = gazette_scan.scan(
                    source, registry["topics"], classify, prior.get("gazette"), now)
                row["gazette"] = scan_state
            else:
                fingerprint, found = collect(source, registry['topics'])
            new_items = []
            candidates = []
            for item in found:
                key = (source['id'], item['url'])
                if key not in leads:
                    new_items.append(item)
                    identity = canonical_url(item["url"])
                    priority, reason = triage(item, source, now)
                    if identity and identity not in previously_seen and priority != "archive":
                        candidates.append(dict(title=item["title"], url=item["url"], priority=priority, reason=reason, categories=item["categories"],
                                               **{k: item[k] for k in ("act_id", "publication_date", "watched_relations", "watched_mentions") if k in item}))
                        previously_seen.add(identity)
                first = leads.get(key, {}).get('first_seen', now)
                leads[key] = dict(item, source=source['id'], first_seen=first, last_seen=now)
            changed = row["fingerprint"] != fingerprint
            state = "baseline" if not row["fingerprint"] else ("changed" if changed else "unchanged")
            row.update(fingerprint=fingerprint, policy_version=POLICY_VERSION)
            if not scan_error:
                row.update(last_success=now, status=state)
            else:
                row.update(status="error", error=scan_error)
            if changed and not scan_error:
                history.append(dict(id=source["id"], at=now, status=state, fingerprint=fingerprint))
            # First successful collection is an inventory, not a notification.
            if state != "baseline" and new_items:
                history.append(dict(id=source["id"], at=now, status="new_leads",
                                    count=len(new_items),
                                    categories=sorted({category for item in new_items
                                                       for category in item["categories"]})))
            if state != "baseline" and candidates and source.get("scope"):
                history.append(dict(id=source["id"], at=now, status="new_candidates",
                                    policy_version=POLICY_VERSION, items=candidates))
            if (source.get("scope") == "targeted" and state == "changed"
                    and prior.get("policy_version") == POLICY_VERSION):
                history.append(dict(id=source["id"], at=now, status="targeted_changed",
                                    policy_version=POLICY_VERSION))
            if scan_error and prior.get("status") != "error":
                history.append(dict(id=source["id"], at=now, status="error"))
            if not scan_error and prior.get("status") == "error":
                history.append(dict(id=source["id"], at=now, status="recovered"))
        except (OSError, ValueError, UnicodeError) as exc:
            row.update(status="error", error=str(exc)[:300])
            if prior.get("status") != "error":
                history.append(dict(id=source["id"], at=now, status="error"))
        rows.append(row)
    result = dict(schema_version=1, checked_at=now, sources=rows, history=history, leads=list(leads.values()))
    temporary = OUTPUT.with_suffix(".tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(OUTPUT)
    print(json.dumps({row["id"]: row["status"] for row in rows}))
    return 0 if any(row["status"] != "error" for row in rows) else 1


def probe(source_ids):
    """Read-only diagnostic: never updates the published snapshot or history."""
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    by_id = {source["id"]: source for source in registry["sources"]}
    unknown = set(source_ids) - by_id.keys()
    if unknown:
        raise ValueError("Unknown source IDs: " + ", ".join(sorted(unknown)))
    failure = False
    for ident in source_ids:
        try:
            source = by_id[ident]
            if source.get("format") == "gazette":
                fingerprint, leads, state, error = gazette_scan.scan(
                    source, registry["topics"], classify, None, datetime.now(timezone.utc).isoformat())
                failure |= bool(error)
                print(json.dumps(dict(id=ident, status="error" if error else "success",
                                      error=error, gazette=state, thematic_leads=len(leads),
                                      documents=[{k: row[k] for k in ("act_id", "publication_date", "watched_relations", "watched_mentions", "effective_versions")} for row in leads]),
                                 ensure_ascii=False))
            else:
                fingerprint, leads = collect(source, registry["topics"])
                print(json.dumps(dict(id=ident, status="success", fingerprint=fingerprint,
                                      thematic_leads=len(leads)), ensure_ascii=False))
        except (OSError, ValueError, UnicodeError) as exc:
            failure = True
            print(json.dumps(dict(id=ident, status="error", error=str(exc)[:300]), ensure_ascii=False))
    return int(failure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", nargs="+", metavar="SOURCE_ID", help="Read-only live diagnostic")
    args = parser.parse_args()
    raise SystemExit(probe(args.probe) if args.probe else main())

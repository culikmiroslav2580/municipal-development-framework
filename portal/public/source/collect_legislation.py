"""Collect official source fingerprints; changes are leads, not verified legal events."""
import hashlib
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urljoin, urlsplit

BASE = Path(__file__).resolve().parent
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
        if tag in ("script", "style"):
            self.skip += 1
        if tag == "a":
            self.anchor = (dict(attrs).get("href"), [])

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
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
            if any(re.search(r"(?<!\w)" + re.escape(word.casefold()), title.casefold())
                   for word in topic["keywords"])]


def collect(source, topics):
    request = Request(source["url"], headers={"User-Agent": "MDF-Handlova/1.0 (public source monitoring)"})
    with urlopen(request, timeout=25) as response:
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("Source exceeds size limit")
        charset = response.headers.get_content_charset() or "utf-8"
        page = Page()
        page.feed(raw.decode(charset, errors="replace"))
        normalized = re.sub(r"\s+", " ", " ".join(page.parts)).strip()
        if not normalized:
            raise ValueError("No readable content")
        leads = {}
        for href, parts in page.links:
            title = re.sub(r"\s+", " ", " ".join(parts)).strip()
            if not href or len(title) < 12:
                continue
            url = urljoin(response.geturl(), href)
            if urlsplit(url).scheme != "https" or urlsplit(url).username:
                continue
            categories = classify(title, topics)
            if categories:
                leads[url] = dict(title=title[:350], url=url, categories=categories,
                                  status="neoverený odkaz", deadline=None)
        return hashlib.sha256(normalized.encode()).hexdigest(), list(leads.values())


def main():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    old = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    previous = {row["id"]: row for row in old.get("sources", [])}
    now = datetime.now(timezone.utc).isoformat()
    rows = []
    history = old.get("history", [])
    leads = {(item["source"], item["url"]): item for item in old.get("leads", [])}
    for source in registry["sources"]:
        prior = previous.get(source["id"], {})
        if prior.get("url") != source["url"]:
            prior = {}
        row = dict(id=source["id"], url=source["url"], checked_at=now,
                   fingerprint=prior.get("fingerprint"), last_success=prior.get("last_success"))
        try:
            fingerprint, found = collect(source, registry['topics'])
            new_items = []
            for item in found:
                key = (source['id'], item['url'])
                if key not in leads:
                    new_items.append(item)
                first = leads.get(key, {}).get('first_seen', now)
                leads[key] = dict(item, source=source['id'], first_seen=first, last_seen=now)
            changed = row["fingerprint"] != fingerprint
            state = "baseline" if not row["fingerprint"] else ("changed" if changed else "unchanged")
            row.update(fingerprint=fingerprint, last_success=now, status=state)
            if changed:
                history.append(dict(id=source["id"], at=now, status=state, fingerprint=fingerprint))
            # First successful collection is an inventory, not a notification.
            if state != "baseline" and new_items:
                history.append(dict(id=source["id"], at=now, status="new_leads",
                                    count=len(new_items),
                                    categories=sorted({category for item in new_items
                                                       for category in item["categories"]})))
            if prior.get("status") == "error":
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


if __name__ == "__main__":
    raise SystemExit(main())

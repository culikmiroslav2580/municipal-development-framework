"""Collect official source fingerprints; changes are leads, not verified legal events."""
import hashlib
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
REGISTRY = BASE / "data/legislative-sources.json"
OUTPUT = BASE / "data/legislative-snapshot.json"
MAX_BYTES = 5_000_000


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def collect(source):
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
        return hashlib.sha256(normalized.encode()).hexdigest()


def main():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    old = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    previous = {row["id"]: row for row in old.get("sources", [])}
    now = datetime.now(timezone.utc).isoformat()
    rows = []
    history = old.get("history", [])
    for source in registry["sources"]:
        prior = previous.get(source["id"], {})
        row = dict(id=source["id"], url=source["url"], checked_at=now,
                   fingerprint=prior.get("fingerprint"), last_success=prior.get("last_success"))
        try:
            fingerprint = collect(source)
            changed = row["fingerprint"] != fingerprint
            state = "baseline" if not row["fingerprint"] else ("changed" if changed else "unchanged")
            row.update(fingerprint=fingerprint, last_success=now, status=state)
            if changed:
                history.append(dict(id=source["id"], at=now, status=state, fingerprint=fingerprint))
        except (OSError, ValueError, UnicodeError) as exc:
            row.update(status="error", error=str(exc)[:300])
        rows.append(row)
    result = dict(schema_version=1, checked_at=now, sources=rows, history=history)
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({row["id"]: row["status"] for row in rows}))
    return 0 if any(row["status"] != "error" for row in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())

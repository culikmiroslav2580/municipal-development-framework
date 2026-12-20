"""Refresh audited monthly ÚPSVaR extracts, retaining the last complete year-to-date set."""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
try:
    from municipal_framework.sk.labour import workbook_month
except ModuleNotFoundError as exc:
    if exc.name != "municipal_framework":
        raise
    # Standalone local replay without an installed distribution. Do not
    # shadow installed package metadata during CI or an installed CLI run.
    sys.path.insert(0, str(ROOT / "src"))
    try:
        from municipal_framework.sk.labour import workbook_month
    finally:
        sys.path.remove(str(ROOT / "src"))

INDEX = "https://www.upsvr.gov.sk/statistiky/mesacne-statistiky-miest-a-obci.html?page_id=1009850"
HOST = "www.upsvr.gov.sk"
YEAR_PATH = re.compile(r"/statistiky/mesacne-statistiky-miest-a-obci/(20\d{2})\.html")
BOOK_PATH = re.compile(r"/buxus/docs/statistic/mesta_a_oibce_-_mesacne/(20\d{2})/UoZobce_MS_(\d{2})(0[1-9]|1[0-2])\.xlsx")
SNAPSHOT = BASE / "data/labour-snapshot.json"
MANIFEST = ROOT / "src/municipal_framework/assets/sk-labour-2025.json"


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)


def select_links(body, base, pattern):
    parser = Links()
    parser.feed(body.decode("utf-8"))
    results = {}
    for href in parser.links:
        url = urljoin(base, href)
        parts = urlsplit(url)
        match = pattern.fullmatch(parts.path)
        if parts.scheme != "https" or parts.netloc != HOST or not match:
            continue
        groups = match.groups()
        if len(groups) == 1:
            key = groups[0]
        else:
            year, short, month = groups
            if year[-2:] != short:
                raise ValueError("Workbook filename year mismatch")
            key = f"{year}-{month}"
        if key in results and results[key] != url:
            raise ValueError(f"Ambiguous source for {key}")
        results[key] = url
    return results


def fetch(url, max_bytes=8_000_000):
    with urlopen(Request(url, headers={"User-Agent": "MunicipalDevelopmentFramework/1.0"}), timeout=45) as response:
        parts = urlsplit(response.geturl())
        if parts.scheme != "https" or parts.netloc != HOST:
            raise ValueError("Unexpected source redirect")
        raw = response.read(max_bytes + 1)
    if len(raw) > max_bytes or not raw:
        raise ValueError("Unexpected source size")
    return raw


def refresh(previous, as_of, names, get=fetch, parser=workbook_month):
    # All published months must validate before they replace the existing set.
    year = int(as_of[:4])
    existing = {r["month"]: r for r in previous.get("observations", [])}
    candidate = dict(existing)
    try:
        years = select_links(get(INDEX), INDEX, YEAR_PATH)
        if str(year) not in years:
            raise ValueError("Current year is not listed")
        targets = {year}
        if year > 2026 and f"{year-1}-12" not in existing:
            targets.add(year-1)
        for target in sorted(targets):
            if str(target) not in years:
                raise ValueError(f"Year {target} missing")
            url = years[str(target)]
            links = {k: v for k, v in select_links(get(url), url, BOOK_PATH).items()
                     if k.startswith(f"{target}-")}
            if not links:
                raise ValueError(f"No workbooks for {target}")
            latest = max(links)
            expected = {f"{target}-{m:02}" for m in range(1, int(latest[-2:])+1)}
            published_through = as_of[:7]
            if set(links) != expected or latest > published_through:
                raise ValueError(f"Missing, duplicate or future month in {target}")
            if any(k.startswith(f"{target}-") and k not in links for k in existing):
                raise ValueError(f"Previously published month missing in {target}")
            for month, link in sorted(links.items()):
                raw = get(link)
                digest = hashlib.sha256(raw).hexdigest()
                old = existing.get(month)
                if old and old["sha256"] == digest:
                    candidate[month] = {**old, "url": link}
                    continue
                values = parser(raw, month, names)
                candidate[month] = dict(month=month, url=link, sha256=digest, values=values)
        return dict(schema_version=1, checked_on=as_of, last_success=as_of,
                    status="success", error=None, observations=[candidate[k] for k in sorted(candidate)])
    except Exception as exc:
        return dict(schema_version=1, checked_on=as_of, last_success=previous.get("last_success"),
                    status="error", error=f"{type(exc).__name__}: {exc}"[:300],
                    observations=[existing[k] for k in sorted(existing)])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=SNAPSHOT)
    cli.add_argument("--local-index", type=Path, help="Replay explicitly saved index and workbooks")
    cli.add_argument("--local-year", type=Path)
    cli.add_argument("--local-workbooks", type=Path)
    args = cli.parse_args()
    previous = json.loads(args.out.read_text()) if args.out.exists() else {}
    names = json.loads(MANIFEST.read_text())["municipalities"]
    as_of = datetime.now(timezone.utc).date().isoformat()
    get = fetch
    if args.local_index:
        if not (args.local_year and args.local_workbooks):
            cli.error("local replay requires both --local-year and --local-workbooks")

        def get(url):
            if url == INDEX:
                return args.local_index.read_bytes()
            if YEAR_PATH.fullmatch(urlsplit(url).path):
                return args.local_year.read_bytes()
            return (args.local_workbooks / Path(urlsplit(url).path).name).read_bytes()

    snapshot = refresh(previous, as_of, names, get)
    temporary = args.out.with_suffix(".tmp")
    temporary.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    temporary.replace(args.out)
    print(snapshot["status"], len(snapshot["observations"]), snapshot["error"] or "")
    return int(snapshot["status"] != "success")


if __name__ == "__main__":
    raise SystemExit(main())

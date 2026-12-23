"""Audit the official MHD index and pinned timetable PDFs; never replace data."""
import argparse
import hashlib
import json
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.request import Request, build_opener
from zoneinfo import ZoneInfo

if __package__:
    from .banik_city import load_mhd
    from .banik_notices import NoRedirect
else:
    from banik_city import load_mhd
    from banik_notices import NoRedirect

INDEX = "https://www.handlova.sk/18546/mestska-hromadna-doprava"
MAX_BYTES = 2_000_000


def allowed(url):
    p = urlparse(url)
    return (p.scheme == "https" and p.netloc == "www.handlova.sk"
            and not p.query and not p.fragment
            and p.path.startswith("/data/page/handlova.sk/18546/")
            and p.path.lower().endswith(".pdf") and ".." not in p.path)


class IndexParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.documents = set()

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                url = urljoin(INDEX, href)
                if allowed(url):
                    self.documents.add(url)


def download(url):
    if url != INDEX and not allowed(url):
        raise ValueError("Unapproved MHD URL")
    request = Request(url, headers={"User-Agent": "Handlova2040-Banik/2A"})
    with build_opener(NoRedirect()).open(request, timeout=12) as response:
        payload = response.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise ValueError("Source exceeds size budget")
    return payload


def audit(day, get=download):
    data = load_mhd()
    pinned = {s["url"]: s["sha256"] for s in data["sources"].values()}
    result = {"date": day.isoformat(), "index": INDEX, "valid_until": data["valid_until"],
              "expired": day.isoformat() > data["valid_until"], "documents": [],
              "unreviewed_candidates": [], "index_error": False}
    try:
        index = IndexParser()
        index.feed(get(INDEX).decode("utf-8"))
        result["unreviewed_candidates"] = sorted(index.documents - pinned.keys())
        result["missing_pinned_links"] = sorted(pinned.keys() - index.documents)
    except (OSError, ValueError):
        result["index_error"] = True
    for url, expected in pinned.items():
        try:
            payload = get(url)
            if not payload.startswith(b"%PDF-"):
                raise ValueError("Not a PDF")
            actual = hashlib.sha256(payload).hexdigest()
            status = "unchanged" if actual == expected else "changed_review_required"
        except (OSError, ValueError):
            actual, status = None, "unavailable"
        result["documents"].append({"url": url, "sha256": actual, "status": status})
    result["review_required"] = (result["expired"] or result["index_error"]
                                 or bool(result["unreviewed_candidates"])
                                 or bool(result.get("missing_pinned_links"))
                                 or any(d["status"] != "unchanged" for d in result["documents"]))
    return result


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(audit(datetime.now(ZoneInfo("Europe/Bratislava")).date()),
                     ensure_ascii=False, indent=2))

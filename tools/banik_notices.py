"""Read-only, bounded official city RSS; practical public notices only."""
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

URL = "https://www.handlova.sk/rss"
MAX_BYTES = 512_000
PUBLIC_TOPICS = (
    "otvaracie hodin", "uradne hodin", "odstavk", "uzavierk", "vyluk",
    "zvoz", "odvozu", "odvoz odpadu", "cestovne poriadk", "cestovny poriadok",
    "mhd", "dopravne obmedzen", "verejneho osvetlenia",
)
EXCLUDE = ("zasielk", "dorucov", "nezvestn", "osobne udaje")


def normalized(s):
    return ''.join(c for c in unicodedata.normalize("NFKD", s.casefold())
                   if not unicodedata.combining(c))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def parse(payload):
    if len(payload) > MAX_BYTES:
        raise ValueError("Unsafe RSS payload")
    decoded = payload.decode("utf-8-sig")
    if re.search(r"<!\s*(DOCTYPE|ENTITY)", decoded, re.I) or "\x00" in decoded:
        raise ValueError("Unsafe RSS payload")
    root = ET.fromstring(decoded)
    if root.tag != "rss" or root.find("channel") is None:
        raise ValueError("Unexpected RSS format")
    items = root.findall("./channel/item")
    result = {}
    for item in items:
        title = (item.findtext("title") or "").strip()
        n = normalized(title)
        if not any(t in n for t in PUBLIC_TOPICS) or any(t in n for t in EXCLUDE):
            continue
        url = (item.findtext("link") or "").strip()
        parsed = urlparse(url)
        if (parsed.scheme != "https" or parsed.netloc != "www.handlova.sk"
                or not re.fullmatch(r"/novinka/\d+/[a-zA-Z0-9-]+", parsed.path)
                or parsed.query or parsed.fragment or len(title) > 250):
            continue
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
            if published.tzinfo is None:
                continue
        except (ValueError, TypeError, OverflowError):
            continue
        # Never ingest free-text article bodies, names from delivery notices or eGov records.
        result[url] = {"title": title, "url": url, "published_at": published.isoformat()}
    return sorted(result.values(), key=lambda i: datetime.fromisoformat(i["published_at"]),
                  reverse=True)[:10]


def fetch():
    request = Request(URL, headers={"User-Agent": "Handlova2040-Banik/2A"})
    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        payload = response.read(MAX_BYTES + 1)
    return {"source": URL, "checked_at": datetime.now(timezone.utc).isoformat(),
            "items": parse(payload), "scope": "latest_feed_practical_titles_only"}

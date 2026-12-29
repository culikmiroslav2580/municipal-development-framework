"""Conservative title/URL triage, never a legal determination or date parser.

All raw captures remain in the snapshot. Only explicit change/methodology signals
with a municipal or closely related topic are shown in the working queue.
"""
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

POLICY_VERSION = 3
PRIORITIES = {"high": "Prednostne preveriť", "review": "Na preverenie", "archive": "Mimo pracovného prehľadu"}


def fold(value):
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c))


def canonical_url(value):
    try:
        p = urlsplit(value)
        if p.scheme != "https" or not p.hostname or p.username or p.password:
            return None
        query = urlencode(sorted((k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
                                 if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"}))
        return urlunsplit(("https", p.netloc.lower(), p.path.rstrip("/") or "/", query, ""))
    except ValueError:
        return None


def triage(row, source, as_of):
    """Return a reproducible priority and reason; dates are never inferred."""
    title = fold(row.get("title", ""))
    url = canonical_url(row.get("url", ""))
    if not url or source.get("scope") == "context":
        return "archive", "Kontextový zdroj alebo neplatný odkaz"
    hosts = source.get("hosts", [])
    if hosts and urlsplit(url).hostname not in hosts:
        return "archive", "Odkaz mimo povolených domén"
    if source.get("format") == "gazette" and row.get("act_id"):
        if row.get("watched_relations"):
            return "high", "Oficiálny vzťah k sledovanému predpisu; miestny dopad treba preveriť"
        if row.get("categories"):
            return "review", "Vyhlásené znenie v sledovanej oblasti alebo citácia predpisu; dopad neoverený"
        return "archive", "Bez sledovanej témy"
    if re.search(r"karier|volne pracovne|hrobov|vyberov[eho ]+konan|isuf|cestovn\w* nahrad|rozpoct\w* kapitoly|statn\w* premi\w*|stavebn\w* sporen|rozpoct\w* eu|nezamestnanost|statnozamestnaneck|podvodn\w* strank|navod na vyplnenie|playlist|komunike|dovodov\w* sprav|agentur\w* docasneho zamestnavania|kolektivn\w* zmluv\w*.*stavebnictv", title):
        return "archive", "Rutinný, historický alebo nesúvisiaci obsah"
    guidance_year = re.search(r"(?:usmernen\w*|pokyn\w*)\s+(?:c\.\s*)?\d+/(20\d{2})", title)
    if guidance_year and int(guidance_year.group(1)) < int(as_of[:4]) - 1:
        return "archive", "Historický ročník usmernenia; zmena nepreukázaná"
    # Historical operational years, not years embedded in statutory citations.
    stripped = re.sub(r"\b\d{1,5}\s*/\s*(?:19|20)\d{2}\b", "", title)
    years = [int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b", stripped)]
    if years and max(years) < int(as_of[:4]) - 1:
        return "archive", "Staršie obdobie v názve; aktuálnosť nepreukázaná"
    change = re.search(r"\b(?:novel\w*|reform\w*|ucinnost\w*|pripomienk\w*|navrh\w* zakona|ktor\w* sa men\w*|schval\w*|nov\w* (?:pravn\w*|povinnost\w*|pravidl\w*|sadzb\w*)|zmen\w* (?:zakon\w*|pravidl\w*|sadzb\w*|financov\w*)|metodick\w* usmernen\w*|sadzobnik\w*|informac\w* material\w*|usmernen\w*)", title)
    # Official register entries may be titled simply "Zákon o ...".
    # A title and detail link remain a candidate, not a verified status.
    formal = source.get("format") == "feed" or (
        source.get("detail_pattern") and re.search(source["detail_pattern"], url, re.I))
    funding = re.search(r"\bfinancov\w*\b", title) and re.search(
        r"\b(?:zabezpec\w*|podpor\w*|prispe\w*|pomo\w*)", title)
    if not change and not (formal and row.get("categories")) and not funding:
        return "archive", "Chýba konkrétny signál zmeny alebo usmernenia"
    direct = re.search(r"\b(?:obec|obci|obce|obciam|obcou|obciach|mest[ao]|miest|mestam|mestach|samosprav\w*|vzn|uzemn\w* celk\w*|podielov\w* dan\w*|miestn\w* (?:dan\w*|poplatk\w*)|komunaln\w* odpad\w*)\b", title)
    specific = re.search(r"\b(?:socialn\w* sluz(?:b|ieb)\w*|opatrov\w*|odkazan\w*|autorsk\w* odm(?:en|ien)\w*|verejn\w* obstarav\w*|stavebn\w* zakon\w*|skolsk\w* zakon\w*)", title)
    if direct:
        return "high", "Konkrétny signál a výslovná väzba na samosprávu"
    if specific or (source.get("id") in {"finance-municipal", "finance-iuz"} and re.search(r"metodick\w* usmernen\w*", title)):
        return "review", "Konkrétny signál v sledovanej oblasti"
    if row.get("categories") and source.get("scope") == "legislative":
        return "review", "Legislatívny signál v tematickej oblasti; miestny dopad neznámy"
    return "archive", "Väzba na samosprávu nepreukázaná"


def working_queue(registry, snapshot):
    sources = {s["id"]: s for s in registry["sources"]}
    as_of = snapshot.get("checked_at") or registry.get("policy_checked_on", "2026-12-20")
    by_url = {}
    for row in snapshot.get("leads", []):
        src = sources.get(row["source"])
        if not src:
            continue
        priority, reason = triage(row, src, as_of)
        if priority == "archive":
            continue
        key = canonical_url(row["url"])
        enriched = dict(row, priority=priority, reason=reason)
        previous = by_url.get(key)
        rank = lambda r: (r["priority"] == "high", r["last_seen"], r["source"])
        if previous is None or rank(enriched) > rank(previous):
            by_url[key] = enriched
    return sorted(by_url.values(), key=lambda r: (r["priority"] == "high", r["last_seen"], r["url"]), reverse=True)

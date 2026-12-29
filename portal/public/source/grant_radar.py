"""Grant work queue and calendar share one evidence register. Pure, offline build."""
import json
import re
import unicodedata
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
STATUSES = {"open": "Otvorená", "planned": "Pripravovaná", "closed": "Ukončená",
            "lead": "Neoverená"}
MUNICIPAL = {"Obec (obecný úrad), mesto (mestský úrad)", "Obecný úrad"}
LOCAL = {"Trenčiansky kraj", "Prievidza", "Handlová", "Slovensko", "Slovenská republika"}


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c))


def identities(row):
    keys = set()
    for url in [row.get("url"), *row.get("call_aliases", [])]:
        if url:
            parts = urlsplit(url)
            query = sorted((k, v) for k, v in parse_qsl(parts.query) if not k.startswith("utm_"))
            keys.add(("url", parts.hostname, parts.path.rstrip("/"), urlencode(query)))
    if row.get("code"):
        code = row["code"].upper().strip()
        keys.add(("code", "PSK" if code.startswith("PSK-") else row["source"], code))
    if row.get("api_id"):
        keys.add(("itms", row["api_id"]))
    return keys


def register(registry, reviewed, snap):
    today = date.fromisoformat(snap.get("checked_on") or reviewed["checked_on"])
    states = {s["id"]: s for s in snap["sources"]}
    groups, index = {}, {}
    candidates = []
    for call in snap.get("calls", []):
        topics = [name for name, stems in registry["topics"].items()
                  if any(stem in fold(call["title"]) for stem in stems)]
        candidates.append(dict(call, source="program", id=f'itms-{call["api_id"]}', topics=topics))
    for row in [*candidates, *reviewed["entries"]]:
        keys = identities(row)
        related = {index[k] for k in keys if k in index}
        group = min(related) if related else len(index)
        members = groups.setdefault(group, [])
        for other in related - {group}:
            members.extend(groups.pop(other))
        members.append(row)
        for member in members:
            for k in identities(member):
                index[k] = group
    result = []
    for members in groups.values():
        review = next((r for r in members if "relevance" in r), None)
        api = max((r for r in members if "api_id" in r),
                  key=lambda r: r.get("updated") or 0, default={})
        row = dict(review or api)
        state = states.get(row["source"], {})
        reviewed_at = (review or {}).get("checked_on", reviewed["checked_on"])
        stamp = state.get("last_success") if api else reviewed_at
        stale = (state.get("status") == "error" or not stamp
                 or (today-date.fromisoformat(stamp)).days > (2 if api else 30))
        # A previous review is evidence of what was examined, not proof it
        # still matches the current official detail. ITMS reviews need a pin.
        revision = (not review or (review.get("source") != "program" and not api)
                    or (review.get("review_version") is not None
                        and review["review_version"] == api.get("updated")))
        if review and row["source"] == "program" and not api:
            stale = True
        status = api.get("status", row["status"])
        deadline = api.get("deadline", row.get("deadline"))
        if deadline and deadline < today.isoformat():
            status = "closed"
        if stale:
            status = "lead"
        municipal = bool(MUNICIPAL.intersection(api.get("applicants", [])))
        local = bool(LOCAL.intersection(api.get("regions", [])))
        if not review and not (api.get("status") == "open" and municipal and local and row["topics"]
                               and api.get("targeting") in {"DOPYT_21", "IUI_21"}):
            continue
        review_current = bool(review and not stale and revision)
        row.update(status=status if status in STATUSES else "lead", deadline=deadline,
                   municipal=municipal, local=local, reviewed=bool(review), checked=stamp,
                   stale=stale, revision=revision, api=api, reviewed_at=reviewed_at if review else None,
                   review_current=review_current,
                   conditions=bool(review_current and review.get("conditions")))
        row["calendar"] = bool(review_current and row["status"] == "open"
                               and deadline and deadline == review.get("deadline"))
        due = (date.fromisoformat(deadline)-today).days if deadline else None
        row["rank"] = (row["status"] in {"open","planned"}, not stale, municipal, local,
                       row["conditions"], due is not None and 0 <= due <= 60,
                       bool(row["topics"]), bool(review))
        result.append(row)
    return sorted(result, key=lambda r: (tuple(-int(x) for x in r["rank"]),
                                         r["deadline"] or "9999", r["title"]))


def inputs():
    return [json.loads((BASE/"data"/name).read_text()) for name in
            ("grant-sources.json", "grant-reviewed.json", "grant-snapshot.json")]


def link(url, label):
    if not url or urlsplit(url).scheme != "https":
        return escape(label)
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'


def render():
    registry, reviews, snap = inputs()
    rows = register(registry, reviews, snap)
    programme = next((state for state in snap["sources"] if state["id"] == "program"), {})
    last_success = programme.get("last_success")
    unavailable = programme.get("status") == "error" or not last_success
    programme_status = '<p id="grant-itms-health"' + (' class="note warning"' if unavailable else '') + '>'
    programme_status += 'ITMS21+: posledný úspešný zber ' + escape(last_success or "nezistený") + '.'
    if unavailable:
        programme_status += (' Aktuálny zber sa nepodaril; výzvy z poslednej snímky vyžadujú kontrolu. '
                             'Uzávierky ITMS nie sú potvrdené v kalendári.')
    programme_status += '</p>'
    options = lambda pairs: "".join(f'<option value="{escape(k)}">{escape(v)}</option>'
                                    for k, v in pairs)
    out = [f'<section class="card" id="dotacny-radar" data-checked="{snap["checked_on"]}">'
           '<h2>Dotačný radar</h2><p>Pracovný prehľad uvádza preskúmané prípady a otvorené '
           'výzvy ITMS s indíciou pre obec, región a miestnu tému. Právna forma ani kraj '
           'samostatne nepotvrdzujú oprávnenosť konkrétneho projektu.</p>',
           f'<p>Kontrola zberu {snap["checked_on"]} · {len(snap.get("calls", []))} záznamov ITMS '
           f'· {sum(r["reviewed"] for r in rows)} preskúmaných prípadov vrátane harmonogramu.</p>'
           + programme_status,
           '<p data-grant-stale hidden class="note warning">Denná snímka je staršia ako dva dni. '
           'Pred použitím skontrolujte stav na oficiálnom odkaze.</p>',
           '<div class="controls" data-grant-controls hidden><label>Hľadať<input id="grant-query" '
           'type="search" placeholder="Názov alebo oblasť"></label>'
           '<label>Stav<select id="grant-status"><option value="">Všetky'
           '</option>'+options(STATUSES.items())+'</select></label><label>Oblasť<select '
           'id="grant-topic"><option value="">Všetky</option>'
           +options((k,k) for k in registry["topics"])+'</select></label>'
           '<button class="button secondary" type="button" id="grant-reset">'
           'Zrušiť filtre</button></div>',
           f'<p id="grant-count" role="status">{len(rows)} záznamov</p>',
           '<p id="grant-empty" class="note" hidden>Žiadna výzva nezodpovedá vybraným filtrom. '
           'Skúste iný názov alebo zrušte filtre.</p>']
    for r in rows:
        a = r["api"]
        fields = []
        if a:
            if r["stale"]:
                fields.append("Nasledujúce údaje ITMS sú z posledného úspešného zberu, nie aktuálne potvrdenie.")
            fields += ["Obec v zozname právnych foriem: " + ("áno" if r["municipal"] else "neuvedená"),
                       "Územie podľa zoznamu: " + (", ".join(a["regions"]) or "neurčené")]
            for k, label in [("eu_eur","Zdroje EÚ"), ("sr_eur","Zdroje štátneho rozpočtu")]:
                if a.get(k) is not None:
                    fields.append(f'{label}: {a[k]:,.2f} €'.replace(",", " ").replace(".", ","))
        if r["deadline"]:
            fields.append("Evidovaný termín: " + r["deadline"])
        if r.get("allocation_eur") is not None and r["review_current"]:
            fields.append(f'Alokácia celej výzvy: {r["allocation_eur"]:,} €'.replace(",", " "))
        if r.get("cofinance_pct") is not None and r["review_current"]:
            fields.append(f'Spolufinancovanie žiadateľa: {r["cofinance_pct"]} %')
        if r["stale"] or not r["revision"]:
            fields.append("Starší podklad – podmienky vyžadujú novú kontrolu.")
        if r.get("cofinance_terms") and r["review_current"]:
            fields.append("Spolufinancovanie: " + r["cofinance_terms"])
        if r["conditions"]:
            fields.append("Podmienky a prílohy identifikované pri kontrole detailu.")
        note = r.get("relevance", "Automatický výber. Preverte územné obmedzenia, účel a prílohy.")
        if r["reviewed"]:
            # The actual review date is not the latest list collection date.
            note = ("Posúdenie z " + r["reviewed_at"] +
                    (" (vyžaduje novú kontrolu): " if not r["review_current"] else ": ") + note)
        out.append(f'<details class="project-record" data-grant data-status="{r["status"]}" '
                   f'data-topics="{escape("|".join(r["topics"]))}" id="grant-{escape(r["id"])}">'
                   f'<summary>{escape(r["title"])} <span class="badge conditional">'
                   f'{STATUSES[r["status"]]}</span></summary><p>{escape(r.get("code") or "")} · '
                   f'{escape(r["checked"] or "bez overenia")}</p><p>{escape(note)}</p><ul>'
                   + "".join("<li>"+escape(v)+"</li>" for v in fields) + '</ul>'
                   + (f'<p><a href="#project-{escape(r["project_id"])}">Miestny investičný záznam</a> · '
                      + escape(r["project_reason"]) + '</p>' if r.get("project_id") and r["review_current"] else "")
                   + link(r["url"], "Oficiálny zdroj") + (' · '+link(r["evidence_url"], "Dôkaz kontroly")
                   if r.get("evidence_url") else "") + '</details>')
    out.append('<details><summary>Stav zdrojov a auditný archív</summary><ul>')
    for s in snap["sources"]:
        out.append(f'<li>{escape(s["id"])} · {escape(s["status"])} · posledný úspech '
                   f'{escape(s["last_success"] or "nezistený")}</li>')
    out.append('</ul><p>Priorita zohľadňuje stav, čerstvosť, typ žiadateľa, územie, podmienky, '
               'blízkosť termínu a tému. Neoverené a historické HTML odkazy sú v archíve.</p>'
               '<a href="source/data/grant-snapshot.json">Úplná snímka a história zberu</a> · '
               '<a href="source/data/grant-reviewed.json">Dôkazy kontrol</a></details></section>'
               '<script src="assets/grant-radar.js" defer></script>')
    return "".join(out)


def deadlines():
    return [r for r in register(*inputs()) if r["calendar"]]


def calendar_html(template):
    articles = []
    for r in deadlines():
        day = r["deadline"]
        label = date.fromisoformat(day).strftime("%d. %m. %Y")
        if r.get("deadline_time"):
            label += " " + r["deadline_time"]
        articles.append(f'<article class="calendar-event" data-calendar-event data-date="{day}" '
                        f'data-kind="Dotácie" id="event-{escape(r["id"])}"><div class="calendar-date">'
                        f'<time datetime="{day}">{label}</time><span data-calendar-days></span></div>'
                        f'<div><h3>{escape(r["title"])}</h3><p>Uzávierka podania · oprávnenosť '
                        f'projektu vyžaduje kontrolu.</p>{link(r["url"], "Oficiálny zdroj")} · '
                        f'<a href="strategia.html#grant-{escape(r["id"])}">Dotačný radar</a>'
                        '</div></article>')
    result = template.replace("<!-- grant-deadlines -->", "".join(articles))
    return re.sub(r'(id="calendar-count" role="status">|role="status" id="calendar-count">)\d+',
                  lambda m: m[1]+str(result.count(" data-calendar-event ")), result)


def calendar_ics(template):
    def safe(value):
        return value.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace(
            "\r", "").replace("\n", "\\n")

    def folded(line):
        parts, width = [""], 0
        for char in line:
            length = len(char.encode())
            if width + length > 75:
                parts.append(" ")
                width = 1
            parts[-1] += char
            width += length
        return "\r\n".join(parts)

    events = []
    for r in deadlines():
        day = r["deadline"].replace("-", "")
        start = "DTSTART;VALUE=DATE:" + day
        if r.get("deadline_time"):
            local = datetime.fromisoformat(r["deadline"]+"T"+r["deadline_time"])
            start = "DTSTART:"+local.replace(tzinfo=ZoneInfo("Europe/Bratislava")).astimezone(
                timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        ident = r.get("calendar_uid", r["id"]) + "@handlova-2040.vercel.app"
        events.extend(["BEGIN:VEVENT", "UID:"+ident, "DTSTAMP:"+r["checked"].replace("-","")+"T000000Z",
                       start, "SUMMARY:"+safe(r["title"]), "URL:"+r["url"], "BEGIN:VALARM",
                       "TRIGGER:-P7D", "ACTION:DISPLAY", "DESCRIPTION:Uzávierka výzvy",
                       "END:VALARM", "END:VEVENT"])
    lines = template.splitlines()
    return ("\r\n".join(lines[:-1] + [folded(e) for e in events] + ["END:VCALENDAR", ""])).encode()

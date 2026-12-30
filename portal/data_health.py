"""A human-readable freshness view derived from pinned portal inputs, not live API calls."""
from datetime import date, datetime, timezone
from html import escape

SUCCESS = frozenset({"baseline", "changed", "unchanged", "success"})


def format_stamp(value):
    """Never infer a time, timezone or date for absent or malformed evidence."""
    if not isinstance(value, str) or not value:
        return "Nezistené"
    try:
        if len(value) == 10:
            return date.fromisoformat(value).strftime("%d. %m. %Y")
        stamp = datetime.fromisoformat(value)
        if stamp.tzinfo is None:
            return "Nezistené"
        return stamp.astimezone(timezone.utc).strftime("%d. %m. %Y, %H:%M UTC")
    except (ValueError, OverflowError):
        return "Nezistené"


def state(row):
    status = row.get("status")
    last = format_stamp(row.get("last_success")) != "Nezistené"
    if status in SUCCESS and last:
        return "ok"
    if status == "error":
        return "retained" if last else "failed"
    return "unknown"


def counts(registry, snapshot):
    """Count registered sources exactly once; missing/unknown states are not successes."""
    expected = {r["id"] for r in registry.get("sources", [])}
    by_id = {}
    duplicates = set()
    for r in snapshot.get("sources", []):
        key = r.get("id")
        if key in by_id:
            duplicates.add(key)
        by_id[key] = r
    result = {k: 0 for k in ("ok", "retained", "failed", "unknown")}
    for key in expected:
        result[state(by_id.get(key, {})) if key not in duplicates else "unknown"] += 1
    return result


def count_summary(registry, snapshot):
    c = counts(registry, snapshot)
    total = sum(c.values())
    return (f'{c["ok"]} z {total} evidovaných zdrojov s úspešnou kontrolou '
            f'· {c["retained"] + c["failed"]} neúspešných '
            f'· {c["unknown"]} bez potvrdeného stavu')


def label(row):
    return {
        "ok": ("Kontrola úspešná", "observed"),
        "retained": ("Výpadok · starší úspešný zber", "unavailable"),
        "failed": ("Výpadok · bez úspešného zberu", "unavailable"),
        "unknown": ("Stav nepotvrdený", "context"),
    }[state(row)]


def health_card(title, row, fields, explanation, href, link_label):
    status, style = label(row)
    pairs = "".join(f'<dt>{escape(k)}</dt><dd>{escape(v)}</dd>' for k, v in fields)
    return (f'<article class="health-record"><h3>{escape(title)}</h3>'
            f'<p class="health-state {style}">{escape(status)}</p><dl>{pairs}</dl>'
            f'<p>{escape(explanation)}</p><a class="health-link" href="{escape(href)}">'
            f'{escape(link_label)}</a></article>')


def render(evidence, legislative_registry, legislative, grant_registry, grants, labour):
    candidates = [r for r in grants.get("sources", []) if r.get("id") == "program"]
    itms = candidates[0] if len(candidates) == 1 else {}
    law_counts = counts(legislative_registry, legislative)
    # The legislative group reports coverage rather than deriving a single last-success
    # timestamp from heterogeneous sources. A partial fetch is not a full success.
    law_summary = count_summary(legislative_registry, legislative)
    law_total = sum(law_counts.values())
    law_full = bool(law_total and law_counts["ok"] == law_total)
    law_status = ("Všetky evidované kontroly úspešné" if law_full else
                  "Čiastočný zber" if law_counts["ok"] else "Bez potvrdeného úspechu")
    law_style = "observed" if law_full else "unavailable"
    law_block = (
        '<article class="health-record"><h3>Legislatívne zdroje</h3>'
        f'<p class="health-state {law_style}">{escape(law_status)}</p><dl>'
        '<dt>Posledný pokus o zber</dt>'
        f'<dd>{escape(format_stamp(legislative.get("checked_at")))}</dd>'
        f'<dt>Rozsah snímky</dt><dd>{escape(law_summary)}</dd></dl>'
        '<p>Úspešný odtlačok nie je dôkazom úplnosti právnych zmien. Dátumy posledných '
        'úspechov jednotlivých zdrojov sú v radare.</p>'
        '<a class="health-link" href="legislativa.html#radar-monitor">Stav legislatívneho zberu</a>'
        '</article>'
    )
    grant_fields = [("Posledný pokus o zber dotácií", format_stamp(grants.get("checked_on"))),
                    ("Posledný úspešný zber ITMS21+", format_stamp(itms.get("last_success"))),
                    ("Celý dotačný radar", count_summary(grant_registry, grants))]
    if itms.get("status") == "error":
        error = str(itms.get("error") or "").lower()
        cause = ("Časový limit (timeout)" if "timed out" in error or "timeout" in error
                 else "Zber zlyhal; podrobnosť v auditnom archíve" if error else "Nezistené")
        grant_fields.insert(2, ("Dôvod posledného výpadku", cause))
    grant_block = health_card(
        "Program Slovensko – ITMS21+", itms, grant_fields,
        "Výzvy z existujúcej snímky nie sú aktuálne potvrdením oprávnenosti. Pri výpadku "
        "zostáva posledný dostupný podklad, ak existuje.",
        "strategia.html#grant-itms-health", "Stav ITMS21+ a dotačný radar",
    )
    observations = labour.get("observations") or []
    period = observations[-1].get("month") if observations else None
    labour_block = health_card(
        "Trh práce – ÚPSVaR", labour,
        [("Posledné referenčné obdobie", period or "Nezistené"),
         ("Posledný pokus v publikovanej snímke", format_stamp(labour.get("checked_on"))),
         ("Posledná úspešná kontrola", format_stamp(labour.get("last_success")))],
        "Referenčné obdobie je mesiac, za ktorý sú údaje, nie deň ich aktualizácie. "
        "Údaje nie sú v reálnom čase. Neúspešný pracovný zber môže zostať iba v auditnom "
        "artefakte; tu je posledná publikovaná snímka.",
        "praca.html", "Dostupné údaje trhu práce",
    )
    # No timestamp extrapolation: only known observation bounds from the analytical extract.
    history = evidence.get("history") or []
    finance = evidence.get("finance") or []
    stock = evidence.get("stock") or []
    latest_observed = f"1. 1. {history[-1][0]}" if history else "Nezistené"
    finance_year = str(finance[-1][0]) if finance else "Nezistené"
    housing_year = str(stock[-1][0]) if stock else "Nezistené"
    geology_check = format_stamp(evidence.get("geology", {}).get("registry_checked_on"))
    static_block = (
        '<article class="health-record"><h3>Historické a modelové údaje</h3>'
        '<p class="health-state context">Dátovaný analytický výrez</p><dl>'
        f'<dt><a href="demografia.html">Obyvateľstvo – posledný pozorovaný stav</a></dt>'
        f'<dd>{escape(latest_observed)}</dd>'
        f'<dt><a href="financie.html">Financie – posledný uzavretý rok v prehľade</a></dt>'
        f'<dd>{escape(finance_year)}</dd>'
        f'<dt><a href="byvanie.html">Bývanie – posledné sčítanie vo výreze</a></dt>'
        f'<dd>{escape(housing_year)}</dd>'
        f'<dt><a href="uzemie.html#geologicky-register">Kontrola geologického registra</a></dt>'
        f'<dd>{escape(geology_check)}</dd></dl>'
        '<p>Scenáre do roku 2040 nie sú pozorované údaje. Aktuálna disponibilná '
        'stavebná kapacita ostáva neurčená; kontrola geologického registra nie je '
        'posúdenie rizika konkrétneho miesta.</p>'
        '<a class="health-link" href="#zdroje">Register podkladov a dôkazov</a></article>'
    )
    return ('<section id="stav-udajov" class="card data-health" '
            'aria-labelledby="data-health-title">'
            '<h2 id="data-health-title">Kedy boli údaje aktualizované?</h2>'
            '<p>Dátumy vychádzajú zo zverejnených snímok portálu, nie zo živej kontroly. '
            'Oddelene uvádzame čas pokusu, posledný úspech a obdobie pozorovania. '
            'Úspešný zber neznamená úplné ani nezávislé odborné overenie.</p>'
            '<div class="health-grid">' + grant_block + law_block + labour_block + static_block
            + '</div></section>')

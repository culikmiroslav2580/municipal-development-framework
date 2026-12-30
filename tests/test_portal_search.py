"""Search indexes only the exact public work queues, with safe local deep links."""
from html.parser import HTMLParser
from urllib.parse import urlsplit

import pytest
from test_handlova_portal import PORTAL, module


@pytest.fixture(scope="module")
def catalogue():
    import json

    builder = module("search_test_builder", PORTAL / "build.py")
    index = builder.search_index
    pages = {f"{key}.html": builder.page(key) for key in builder.PAGES}
    registry, _ = builder.radar_data()
    projects = json.loads((PORTAL / "data/investment-monitor.json").read_text())
    grants = builder.grants.register(*builder.grants.inputs())
    rows = index.build_index(pages, projects, builder.PROJECT_SIGNALS,
                             registry["review_cases"], grants, builder.grants.STATUSES)
    return builder, index, pages, rows, projects, grants, registry


def test_catalogue_is_public_deterministic_and_exact(catalogue):
    builder, index, pages, rows, projects, grants, registry = catalogue
    again = index.build_index(pages, projects, builder.PROJECT_SIGNALS,
                              registry["review_cases"], grants, builder.grants.STATUSES)
    assert rows == again
    assert len({r["href"] for r in rows}) == len(rows)
    assert {r["category"] for r in rows} == set(index.CATEGORIES)
    assert {r["href"] for r in rows if "#grant-" in r["href"]
            and r["href"] != "strategia.html#grant-itms-health"} == {
        f'strategia.html#grant-{r["id"]}' for r in grants
    }
    assert {r["href"] for r in rows if "#project-" in r["href"]} == {
        f'strategia.html#project-{r["id"]}' for r in projects["projects"]
    }
    assert {r["href"] for r in rows if "#radar-case-" in r["href"]} == {
        f'legislativa.html#radar-case-{r["id"]}' for r in registry["review_cases"]
    }
    radical = index.RadarIndex()
    radical.feed(pages["legislativa.html"])
    indexed_signals = [r for r in rows if "#radar-lead-" in r["href"]]
    assert indexed_signals == radical.rows
    assert len(indexed_signals) == len([r for r in builder.working_queue(*builder.radar_data())
                                       if r["priority"] == "high"])
    assert all("Neoverený odkaz" in r["status"] for r in indexed_signals)
    calendar = index.CalendarIndex()
    calendar.feed(pages["legislativa.html"])
    assert [r for r in rows if "#event-" in r["href"]] == calendar.rows
    assert len(calendar.rows) == pages["legislativa.html"].count(" data-calendar-event ")
    assert all(urlsplit(r["href"]).path in pages for r in rows)
    assert all("source/" not in r["href"] for r in rows)
    assert len(rows) == len(index.TOPICS) + len(projects["projects"]) + len(grants) + len(
        registry["review_cases"]) + len(calendar.rows) + len(indexed_signals)


def test_statuses_do_not_promote_stale_or_unreviewed_grants(catalogue):
    builder, _, _, rows, _, grants, _ = catalogue
    by_href = {r["href"]: r for r in rows}
    for r in grants:
        search = by_href[f'strategia.html#grant-{r["id"]}']
        assert "Stav v snímke: " + builder.grants.STATUSES[r["status"]] in search["status"]
        assert ("Starší podklad" in search["status"]) == r["stale"]
        assert ("Podmienky na preverenie" in search["status"]) == (not r["review_current"])
        assert "nepotvrdzuje oprávnenosť" in search["description"]
        assert (r["checked"] or "nezistený") in search["stamp"]
    assert all("nie potvrdená miestna povinnosť" in r["description"] for r in rows
               if "#radar-case-" in r["href"])
    assert all("splnenie portál nesleduje" in r["description"] for r in rows
               if "#event-" in r["href"])


@pytest.mark.parametrize("url", ["https://example.com/", "//example.com/", "javascript:alert(1)",
                                 "financie.html#absent", "source/data/grant-snapshot.json",
                                 "financie.html?q=x"])
def test_validation_rejects_nonpublic_or_broken_targets(catalogue, url):
    _, index, pages, rows, *_ = catalogue
    with pytest.raises(ValueError, match="Invalid or duplicate search result"):
        index.validate_index([*rows, dict(rows[0], href=url)], pages)


def test_duplicate_rejected(catalogue):
    _, index, pages, rows, *_ = catalogue
    with pytest.raises(ValueError, match="duplicate"):
        index.validate_index([*rows, rows[0]], pages)


def test_render_escapes_titles_metadata_and_keywords(catalogue):
    _, index, _, rows, *_ = catalogue
    malicious = '"/><img src=x onerror=alert(1)> & <script>alert(1)</script>'
    rendered = index.render([dict(rows[0], title=malicious, keywords=malicious,
                                  description=malicious, status=malicious)])

    class Scan(HTMLParser):
        def __init__(self):
            super().__init__()
            self.tags = []
            self.data = []
            self.keywords = None

        def handle_starttag(self, tag, attrs):
            self.tags.append(tag)
            if "data-keywords" in dict(attrs):
                self.keywords = dict(attrs)["data-keywords"]

        def handle_data(self, data):
            self.data.append(data)

    scan = Scan()
    scan.feed(rendered)
    assert "img" not in scan.tags
    assert scan.tags.count("script") == 1  # only the known local script
    assert scan.keywords == malicious
    assert malicious in scan.data


def test_static_fallback_and_source_code_published(catalogue):
    builder, _, _, rows, *_ = catalogue
    page = builder.page("vyhladavanie")
    assert page.count("data-search-result") == len(rows)
    assert '<form id="portal-search" hidden' in page
    assert '<noscript>' in page
    assert 'src="assets/portal-search.js"' in page
    for name in ("search_index.py", "data_health.py", "assets/portal-search.js"):
        assert (PORTAL / "public/source" / name).read_bytes() == (PORTAL / name).read_bytes()

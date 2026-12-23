"""Regression checks for the evidence-driven static publication."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORTAL = ROOT / "portal"


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def test_pinned_extract_reproduces():
    extractor = module("portal_extract", ROOT / "tools/prepare_handlova_portal_data.py")
    pins = json.loads((PORTAL / "data/report-pins.json").read_text())
    actual = json.loads(json.dumps(extractor.derive(pins)))
    assert actual == json.loads((PORTAL / "data/evidence.json").read_text())


def test_complete_deterministic_build(tmp_path):
    builder = module("portal_build", PORTAL / "build.py")
    builder.build(tmp_path)
    expected = PORTAL / "public"
    files = {p.relative_to(tmp_path) for p in tmp_path.rglob("*") if p.is_file()}
    assert files == {p.relative_to(expected) for p in expected.rglob("*") if p.is_file()}
    for file in files:
        assert (expected / file).read_bytes() == (tmp_path / file).read_bytes()


def test_evidence_no_fabricated_missing_values():
    d = json.loads((PORTAL / "data/evidence.json").read_text())
    for key in ["capacity_available", "geology_counts", "verified_geology_coverage",
                "annual_construction", "age_projection", "legal_debt_assessment"]:
        assert d[key] is None
    assert d["projection"][-1] == [2040, 13467, 13285, 12837]
    assert d["labour"][-1] == [12, 727, 617, 428]
    checks = d["finance_checks"]
    assert checks["approved_reported_cents"] - checks["approved_sum_cents"] == -1461900
    assert checks["published_pct_tenths"] - checks["calculated_pct_tenths"] == 6
    assert d["draft"]["missing_block"] == "9-1-66"
    assert d["geology"]["spatial_layers_available"] == 0


def test_release_record_and_boundary():
    release = json.loads((PORTAL / "release.json").read_text())
    boundary = json.loads((PORTAL / "data/boundary.json").read_text())
    assert release["deployment_approval"] == "deployment_requested_by_user_2026-12-19"
    assert release["deployment"] == "production"
    assert release["production_url"] == "https://handlova-2040.vercel.app/"
    assert release["data_status"] == "PARTIAL"
    assert boundary["code"] == "513997"
    assert boundary["licence"] == "CC BY 4.0"
    assert boundary["path"].startswith("M") and boundary["path"].endswith("Z")
    assert boundary["simplification_m"] == 25


def test_html_structure_and_local_links():
    from html.parser import HTMLParser
    from urllib.parse import urlsplit

    class Scan(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids = []
            self.links = []
            self.tags = []

        def handle_starttag(self, tag, attrs):
            self.tags.append(tag)
            attrs = dict(attrs)
            if "id" in attrs:
                self.ids.append(attrs["id"])
            self.links.extend(attrs[k] for k in ("href", "src") if k in attrs)

    public = PORTAL / "public"
    pages = list(public.glob("*.html"))
    assert {p.stem for p in pages} == {"index", "analytika", "demografia", "financie", "byvanie", "uzemie", "praca", "legislativa", "kalkulacky", "strategia", "metodika", "banik"}
    for page in pages:
        scan = Scan()
        scan.feed(page.read_text())
        assert len(scan.ids) == len(set(scan.ids)), page
        assert scan.tags.count("h1") == 1
        if page.stem not in ("metodika", "analytika", "banik"):
            assert "table" in scan.tags
        for link in scan.links:
            parsed = urlsplit(link)
            if not parsed.scheme and parsed.path:
                assert (public / parsed.path).is_file(), link
            if not parsed.scheme and not parsed.path and parsed.fragment:
                assert parsed.fragment in scan.ids, link


def test_redesign_navigation_and_legacy_urls():
    builder = module("portal_ui", PORTAL / "build.py")
    assert len(builder.SECTIONS) == 5
    for key in builder.PAGES:
        html = builder.page(key)
        assert html.count("data-primary") == 5
        assert html.count('aria-current="page"') == 1
        assert html.count('class="nav-active"') == 1
    assert 'href="kalkulacky.html#soza-impact"' in builder.page("legislativa")
    assert 'id="soza-impact"' in builder.page("kalkulacky")
    assert 'href="kalkulacky.html#ppo-impact"' in builder.page("legislativa")
    assert 'id="ppo-impact"' in builder.page("kalkulacky")
    assert 'id="radar-rss"' in builder.page("legislativa")
    assert 'id="zdroje"' in builder.page("metodika")
    assert 'id="overview-chart"' in builder.page("index")
    assert 'id="finance-chart"' in builder.page("index")
    assert 'href="banik.html"' in builder.page("index")

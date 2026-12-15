"""Exercise local publication with pinned synthetic outputs, without fetching public data."""

import csv
import hashlib
import json
from html.parser import HTMLParser

import pytest

from municipal_framework.cli import main
from municipal_framework.profile import sha256
from municipal_framework.publication_demography import publish_demography


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def run(tmp_path):
    root = tmp_path / "run"
    code = "111111"
    municipality = {"name": "Zkušební obec", "code": code, "district": "Okres"}
    identity = {"request": {"municipality": municipality}}
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    result = root / "results" / fingerprint
    result.mkdir(parents=True)
    write_csv(result / "annual.csv", [
        {"municipality_code": code, "year": 2024, "population": 100, "births": 4,
         "net_migration": -2, "average_age": 44.1293},
        {"municipality_code": code, "year": 2025, "population": 95, "births": 0,
         "net_migration": -1, "average_age": None},
    ])
    write_json(result / "evidence.json", {
        "municipality": municipality,
        "findings": [], "publication_approval": "pending",
    })
    write_json(result / "validation.json", {
        "status": "complete_with_projection_limitations",
        "annual_coverage": {"average_age": {"unavailable_years": [2025]}},
        "projection_limitations": ["jump_off/recent/deaths"],
    })
    write_json(result / "sources.json", {"verified_objects": {}, "unavailable": {}})
    write_json(result / "run_identity.json", identity)
    (result / "report.md").write_text(
        "# Vývoj\n\nStatistické reziduum [BAL-STATISTICAL_RESIDUAL].\n\n"
        "- Skok pro úmrtí: **18 %**.\n- [Evidence](evidence.json).\n",
        encoding="utf-8",
    )
    write_csv(result / "projection.csv", [
        {"municipality_code": code, "scenario": name, "reference_date": "2026-12-31",
         "closing_population": pop, "births": 2, "deaths": 4, "arrivals": 1,
         "departures": 1, "net_migration": 0}
        for name, pop in [("recent", 93), ("zero", 90), ("long", 91)]
    ])
    write_csv(result / "opening_stock.csv", [
        {"sex": sex, "age": age, "population": 1}
        for sex in ("female", "male") for age in range(101)
    ])
    write_csv(result / "backtest.csv", [
        {"metric": "population", "horizon": 3, "scenario": "recent", "absolute_error": 212},
        {"metric": "population", "horizon": 3, "scenario": "persistence", "absolute_error": 165},
    ])
    (result / "annual_panel.parquet").write_bytes(b"not for distribution")
    checkpoint = {"state": "complete_with_projection_limitations", "fingerprint": fingerprint,
                  "result_directory": f"results/{fingerprint}"}

    def seal():
        checkpoint["files"] = {p.name: sha256(p) for p in sorted(result.iterdir())}
        write_json(root / "checkpoint.json", checkpoint)

    seal()
    return root, result, checkpoint, seal


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        self.links.extend(value for key, value in attrs if key in {"href", "src"})


def test_site_is_reproducible_complete_and_not_authorized(run, tmp_path):
    root, result, checkpoint, _ = run
    interpretation = tmp_path / "comment.md"
    interpretation.write_text("# Komentář\n\n**Oddělený komentář agenta.**", encoding="utf-8")
    first, second = tmp_path / "one", tmp_path / "two"
    manifest = publish_demography(root, first, interpretation, ["Test agent"])
    assert manifest == publish_demography(root, second, interpretation, ["Test agent"])
    assert manifest["status"] == "review_candidate"
    assert manifest["publisher_authorized"] is False
    assert manifest["analysis_fingerprint"] == checkpoint["fingerprint"]
    assert manifest["interpretation_sha256"] == sha256(interpretation)
    for name, meta in manifest["files"].items():
        assert sha256(first / name) == sha256(second / name) == meta["sha256"]
    assert sha256(first / "annual.csv") == sha256(result / "annual.csv")
    assert not (first / "annual_panel.parquet").exists()
    assert (first / "LICENSES/AGPL-3.0-only.txt").is_file()
    assert (first / "software-source/lvd.js").read_bytes() == (
        first / "assets/lvd.js"
    ).read_bytes()
    for filename in ("index.html", "tisk.html", "zdroje-metodika-a-omezeni.html"):
        parser = Links()
        parser.feed((first / filename).read_text(encoding="utf-8"))
        for link in parser.links:
            if not link.startswith(("#", "https://", "http://")):
                assert (first / link).exists(), link
    for name in ("index.html", "tisk.html"):
        text = (first / name).read_text(encoding="utf-8")
        assert "Statistické reziduum" in text
        assert "18 %" in text
        assert "Rekonstruovaná výchozí věková struktura" in text
        assert "Oddělený komentář agenta." in text
    print_page = (first / "tisk.html").read_text(encoding="utf-8")
    assert '<script' not in print_page
    assert "Konstantní populace" in print_page
    assert "165,0" in print_page
    assert "212,0" in print_page
    data = json.loads((first / "assets/data/historie.json").read_text())
    assert data["indicators"]["births"]["variants"]["abs"]["values"]["111111"] == [4, 0]
    assert data["indicators"]["average_age"]["variants"]["abs"]["values"]["111111"] == [
        44.13, None,
    ]
    assert checkpoint["files"] == {p.name: sha256(p) for p in sorted(result.iterdir())}


def test_history_only_and_cli(run, tmp_path, capsys):
    root, result, checkpoint, seal = run
    for name in ("projection.csv", "opening_stock.csv", "backtest.csv"):
        (result / name).unlink()
    checkpoint["state"] = "history_only_projection_unavailable"
    write_json(result / "validation.json", {"status": checkpoint["state"],
               "projection_error": "unavailable"})
    seal()
    out = tmp_path / "site"
    assert main(["publish-demography", str(root), "--out", str(out)]) == 0
    assert json.loads(capsys.readouterr().out)["publisher_authorized"] is False
    assert not (out / "assets/data/scenare.json").exists()
    assert not (out / "projection.csv").exists()
    assert "Historická data zůstávají dostupná" in (out / "index.html").read_text()


def test_tampered_checkpoint_and_nonempty_output_are_rejected(run, tmp_path):
    root, result, _, _ = run
    out = tmp_path / "site"
    out.mkdir()
    (out / "keep.txt").write_text("keep")
    with pytest.raises(ValueError, match="empty publication"):
        publish_demography(root, out)
    with pytest.raises(ValueError, match="outside the run"):
        publish_demography(root, root / "site")
    (result / "annual.csv").write_text("tampered")
    with pytest.raises(ValueError, match="hash differs"):
        publish_demography(root, tmp_path / "other")
    assert not (tmp_path / "other").exists()
    assert (out / "keep.txt").read_text() == "keep"


def test_untrusted_interpretation_cannot_inject_active_markup(run, tmp_path):
    root, _, _, _ = run
    text = tmp_path / "interpretation.md"
    text.write_text('<script>alert(1)</script> [bad](javascript:alert(1)) '
                    '[quote](https://example.test/"onmouseover="alert)', encoding="utf-8")
    out = tmp_path / "site"
    with pytest.raises(ValueError, match="--ai-tool"):
        publish_demography(root, out, text)
    publish_demography(root, out, text, ["Agent"])
    rendered = (out / "index.html").read_text(encoding="utf-8")
    assert '<script>alert(1)</script>' not in rendered
    assert 'href="javascript:' not in rendered
    assert '&quot;onmouseover=&quot;' in rendered


def test_checkpoint_cannot_escape_run(run, tmp_path):
    root, _, checkpoint, _ = run
    checkpoint["result_directory"] = "../outside"
    write_json(root / "checkpoint.json", checkpoint)
    with pytest.raises(ValueError, match="completed autonomous"):
        publish_demography(root, tmp_path / "site")

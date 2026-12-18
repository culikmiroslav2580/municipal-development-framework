"""Synthetic scenarios only."""

import pytest

from municipal_framework.sk.projection import calculate, step, validate

CONFIG = dict(start=2020, cutoff=2021, opening=2023, changes=["max", "median", "min"])
STOCKS = {2020: 120, 2021: 110, 2022: 105, 2023: 102}


def test_calendar_and_components():
    result = calculate(
        STOCKS, CONFIG, 2025, dict(births=1, deaths=3, in_migration=3, out_migration=4)
    )
    assert [r["persons"] for r in result["annual"]] == [102, 99, 96, 102, 97, 92, 102, 92, 82]
    assert [r["closing"] for r in result["components"]] == [99, 96, 100, 98]
    assert result["components"][-1]["out_migration"] == 3
    assert result["components"][-1]["period"] == ["2024-01-01", "2025-01-01"]
    assert step(100, 2, 7, 5, 4, -1) == 95
    assert not calculate(STOCKS, CONFIG, 2024)["components"]


def test_holdout_isolation_and_errors():
    a = calculate(STOCKS, CONFIG, 2024)["validation"]
    b = calculate(STOCKS | {2022: 112, 2023: 113}, CONFIG, 2024)["validation"]
    assert [r["estimate"] for r in a["errors"]] == [r["estimate"] for r in b["errors"]]
    assert [r["signed"] for r in a["errors"][:2]] == [-5, -12]
    assert a["scores"]["linear"]["mae"] == 8.5
    assert validate([0, 1], [0], 2020)["errors"][0]["relative"] is None
    assert validate([0, 1], [0], 2020)["scores"]["relative"] == "unavailable"


def test_invalid_projection():
    with pytest.raises(ValueError):
        calculate(STOCKS, CONFIG, 2040)
    with pytest.raises(ValueError):
        step(3, 0, 9, 0, 0)
    with pytest.raises(ValueError):
        calculate(STOCKS, CONFIG, 2023)


def test_offline_import_projection(tmp_path, monkeypatch):
    import json
    import socket
    from copy import deepcopy

    from test_sk_demography import make_fixture

    from municipal_framework.cli import main
    from municipal_framework.sk import demography as d
    from municipal_framework.sk import projection_input, sources
    from municipal_framework.sk.demography_cli import json_payload

    def forbidden(*args):
        pytest.fail("network")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    m, snapshot, tpin, objects = make_fixture(tmp_path)
    m["requested"] = {"from_year": 2023, "to_year": 2025}
    series = m["series"]["main"]
    series["mapping"]["first_date"] = "2023-01-01"
    series["metric_definitions"][d.AGE] = "synthetic"
    m["series"].update(web=deepcopy(series), census=dict(deepcopy(series), kind="census"))
    template = m["observations"].pop()
    values = [100, 95, 90, 80, 120, 20, 60, 40]
    body = "<table>" + "".join(f"<tr><td>row</td><td>{v}</td></tr>" for v in values) + "</table>"
    raw = body.encode()
    doc = m["documents"]["local"]
    doc["sha256"] = sources.sha(raw)
    (objects / doc["sha256"]).write_bytes(raw)

    def claim(i):
        return dict(
            selector=dict(mode="html_cell", table=1, row=i + 1, column=2, label="row"),
            expected=str(values[i]),
        )

    doc["scope_evidence"] = [claim(0)]
    for s in m["series"].values():
        s["mapping"]["proof"] = [dict(document="local", **claim(0))]
    for key in ["main", "web"]:
        for i in range(4):
            m["observations"].append(
                template | claim(i) | dict(series=key, id=key + str(i), date=f"{2023 + i}-01-01")
            )
    for i, age in enumerate([None, (0, 14), (15, 64), (65, None)]):
        row = template | claim(4 + i) | dict(series="census", id=str(i), date="2023-01-01")
        if age:
            row.update(metric=d.AGE, age=dict(lower=age[0], upper=age[1]))
        m["observations"].append(row)
    m["age_checks"] = [dict(id="profile", total="0", groups=["1", "2", "3"])]
    path = tmp_path / "m"
    path.write_bytes(json_payload(m))
    pin = sources.sha(path.read_bytes())
    common = [
        "--country",
        "SK",
        "--code",
        "00001",
        "--originals",
        str(objects),
        "--manifest",
        str(path),
        "--territory-snapshot",
        str(snapshot),
        "--offline",
        "--synthetic",
    ]
    assert (
        main(
            [
                "import-demography",
                *common,
                "--registry",
                "REGPJ",
                "--territory-sha256",
                tpin,
                "--manifest-sha256",
                pin,
                "--out",
                str(tmp_path / "in"),
            ]
        )
        == 5
    )
    folder = next((tmp_path / "in").iterdir())
    obs = folder / "observations.json"
    side = folder / "checks.json"
    config = dict(
        version="projection-config/1.0.0",
        manifest=pin,
        territory=tpin,
        observations=sources.sha(obs.read_bytes()),
        checks=sources.sha(side.read_bytes()),
        registry="REGPJ",
        code="00001",
        publisher="Synthetic city",
        definition="synthetic",
        reports=["main"],
        web="web",
        census="census",
        start=2023,
        cutoff=2024,
        opening=2026,
        changes=CONFIG["changes"],
        components="off",
        boundary="assume_fixed_unverified",
    )
    cfg = tmp_path / "config"
    cfg.write_bytes(json_payload(config))

    def run(out="a", end="2030"):
        return main(
            [
                "project-demography",
                *common,
                "--input",
                str(folder),
                "--scenario-config",
                str(cfg),
                "--end-year",
                end,
                "--out",
                str(tmp_path / out),
            ]
        )

    assert run() == 5
    cfg.write_text(json.dumps(config))
    assert run("b") == 5
    a = next((tmp_path / "a").iterdir())
    b = next((tmp_path / "b").iterdir())
    assert a.name == b.name
    assert {p.name: p.read_bytes() for p in a.iterdir()} == {
        p.name: p.read_bytes() for p in b.iterdir()
    }
    data = json.loads((a / "projection.json").read_bytes())
    assert data["synthetic"] and data["readiness"]["flows"] == "unavailable"
    assert data["annual"][0]["persons"] == 80 and data["evidence"]["profile"]["denominator"] == 120
    assert run("c", "2031") == 5
    assert next((tmp_path / "c").iterdir()).name != a.name
    (a / "annual.csv").write_bytes(b"bad")
    assert run() == 6
    original = json.loads(obs.read_bytes())
    for change in [
        dict(definition_id="other"),
        dict(source_kind="census"),
        dict(territory={"registry": "other"}),
        dict(quality=["method_break"]),
    ]:
        bad = deepcopy(original)
        bad["observations"][0].update(change)
        with pytest.raises(ValueError):
            projection_input.select(bad, config)
    original["observations"][-1]["age"] = None
    with pytest.raises(ValueError):
        projection_input.select(original, config)
    side.write_bytes(b"[]")
    assert run("invalid") == 6
    config["checks"] = sources.sha(side.read_bytes())
    cfg.write_bytes(json_payload(config))
    assert run("invalid") == 6
    side.unlink()
    assert run("invalid") == 7
    assert not (tmp_path / "invalid").exists()

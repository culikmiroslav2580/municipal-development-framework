"""Offline regression checks for the legislative radar; no live requests."""
import csv
import io
import importlib.util
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

PORTAL = Path(__file__).resolve().parents[1] / "portal"


def load_module(name):
    spec = importlib.util.spec_from_file_location(name, PORTAL / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


collector = load_module("collect_legislation")
builder = load_module("build")


class RadarTests(unittest.TestCase):
    def test_impact_inputs_export_and_worksheet_panel(self):
        registry = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        data = builder.impact_inputs_csv(registry)
        self.assertEqual(data, builder.impact_inputs_csv(registry))
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter=";"))
        self.assertEqual(len(rows), sum(len(c["required_inputs"]) for c in registry["review_cases"]))
        self.assertEqual(len({r["ID podkladu"] for r in rows}), len(rows))
        self.assertTrue(all(r["Hodnota"] == r["Jednotka a obdobie"] == r["Lokálny zdroj/doklad"] == "" for r in rows))
        self.assertTrue(all(r["Stav podkladu"] == "Na overenie" for r in rows))
        page = builder.legislative_radar()
        self.assertIn('href="#radar-inputs"', page)
        self.assertIn('href="legislative-impact-inputs.csv" download', page)
        self.assertIn('kalkulacky.html#soza-impact', page)
        self.assertIn('kalkulacky.html#ppo-impact', page)

    def test_impact_inputs_csv_formula_guard(self):
        registry = {"review_cases": [{"id": "test", "title": "=cmd", "status": "návrh",
                     "owner": " @formula", "checked_on": "2026-12-29",
                     "required_inputs": ["+malicious", 'údaj; s "úvodzovkami"'],
                     "references": [{"url": "https://example.org/a"}]}]}
        data = builder.impact_inputs_csv(registry).decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(data), delimiter=";"))
        self.assertEqual(rows[0]["Prípad"], "'=cmd")
        self.assertEqual(rows[0]["Navrhovaný gestor"], "' @formula")
        self.assertEqual(rows[0]["Potrebný lokálny údaj"], "'+malicious")
        self.assertEqual(rows[1]["Potrebný lokálny údaj"], 'údaj; s "úvodzovkami"')

    def test_classifier_word_start(self):
        topics = json.loads((PORTAL / "data/legislative-sources.json").read_text())["topics"]
        self.assertNotIn("Životné prostredie", collector.classify("Návod na vyplnenie žiadosti", topics))
        self.assertIn("Životné prostredie", collector.classify("Vodné hospodárstvo", topics))
        self.assertIn("Sociálne služby", collector.classify("Nové opatrovateľské služby", topics))
        self.assertIn("Financie", collector.classify("Zákon, ktorým sa mení zákon č. 583 / 2004 Z. z.",topics))
        self.assertNotIn("Financie", collector.classify("Zákon č. 1583/2004 Z. z.",topics))

    def test_source_failure_keeps_history_and_leads(self):
        with tempfile.TemporaryDirectory() as temporary:
            registry, output = (Path(temporary) / name for name in ("registry.json", "snapshot.json"))
            registry.write_text(json.dumps({"sources": [{"id": "test", "url": "https://example.org/"}], "topics": []}))
            lead = dict(title="Sample", url="https://example.org/a", categories=["Financie"],
                        status="neoverený odkaz", deadline=None)
            with patch.object(collector, "REGISTRY", registry), patch.object(collector, "OUTPUT", output):
                with patch.object(collector, "collect", return_value=("a", [lead])):
                    self.assertEqual(collector.main(), 0)
                baseline = json.loads(output.read_text())
                with patch.object(collector, "collect", side_effect=OSError("unavailable")):
                    self.assertEqual(collector.main(), 1)
                failed = json.loads(output.read_text())
                self.assertEqual(failed["sources"][0]["status"], "error")
                self.assertEqual(failed["sources"][0]["fingerprint"], "a")
                self.assertEqual(failed["leads"], baseline["leads"])
                self.assertEqual(failed["history"][:-1], baseline["history"])
                self.assertEqual(failed["history"][-1]["status"], "error")
                with patch.object(collector, "collect", side_effect=OSError("still unavailable")):
                    self.assertEqual(collector.main(), 1)
                self.assertEqual(json.loads(output.read_text())["history"], failed["history"])
                with patch.object(collector, "collect", return_value=("b", [lead])):
                    self.assertEqual(collector.main(), 0)
                recovered = json.loads(output.read_text())
                self.assertEqual(recovered["sources"][0]["status"], "changed")
                self.assertEqual(recovered["leads"][0]["first_seen"], baseline["leads"][0]["first_seen"])
                self.assertEqual([event["status"] for event in recovered["history"]],
                                 ["baseline", "error", "changed", "recovered"])
                new_lead = dict(lead, url="https://example.org/b")
                with patch.object(collector, "collect", return_value=("b", [lead, new_lead])):
                    self.assertEqual(collector.main(), 0)
                    updated = json.loads(output.read_text())
                    self.assertEqual(updated["history"][-1]["status"], "new_leads")
                    self.assertEqual(updated["history"][-1]["count"], 1)
                    self.assertEqual(updated["history"][-1]["categories"], ["Financie"])
                    self.assertEqual(collector.main(), 0)
                self.assertEqual(json.loads(output.read_text())["history"], updated["history"])

    def test_alert_feed_and_panel(self):
        registry = {"sources": [{"id": "test", "name": "Zdroj & test", "url": "https://example.org/", "scope": "targeted"}]}
        item = {"title": "Novela zákona o sociálnych službách", "url": "https://example.org/novela", "categories": ["Sociálne služby"]}
        history = [
            {"id": "test", "at": "2026-12-19T05:15:00+00:00", "status": "baseline"},
            {"id": "test", "at": "2026-12-20T05:15:00+00:00", "status": "changed"},
            {"id": "test", "at": "2026-12-20T05:15:00+00:00", "status": "new_leads", "count": 20, "categories": ["Financie"]},
            {"id": "test", "at": "2026-12-21T05:15:00+00:00", "status": "error"},
            {"id": "test", "at": "2026-12-22T05:15:00+00:00", "status": "recovered"},
            {"id": "test", "at": "2026-12-23T05:15:00+00:00", "status": "new_candidates", "items": [item]},
            {"id": "test", "at": "2026-12-24T05:15:00+00:00", "status": "targeted_changed"},
        ]
        snapshot = {"history": history + [history[5]], "checked_at": history[-1]["at"]}
        alerts = builder.radar_alerts(registry, snapshot)
        self.assertEqual(len(alerts), 2)
        self.assertEqual(alerts[0]["kind"], "targeted_changed")
        self.assertEqual(builder.radar_alerts(registry, {"history": history[:5]}), [])
        feed = builder.alert_feed(registry, snapshot)
        self.assertEqual(feed, builder.alert_feed(registry, snapshot))
        items = ET.fromstring(feed).findall("./channel/item")
        self.assertEqual(len(items), 2)
        self.assertEqual(len({item.findtext("guid") for item in items}), 2)
        panel = builder.alert_panel(registry, snapshot)
        for alert, node in zip(alerts, items):
            self.assertEqual(node.findtext("title"), alert["title"])
            self.assertEqual(node.findtext("link"), builder.RADAR_URL + "#" + alert["id"])
            self.assertIn(f'id="{alert["id"]}"', panel)
            self.assertIn("+0000", node.findtext("pubDate"))
        self.assertIn("Zdroj &amp; test", panel)
        self.assertIn("nie overené právne povinnosti", builder.alert_feed(registry, {}).decode())
        self.assertIn("Zatiaľ nie sú", builder.alert_panel(registry, {}))
        self.assertIn('href="legislative-alerts.xml"', builder.page("legislativa"))

    def test_alert_window_and_stable_ids(self):
        registry = {"sources": [{"id": "test", "name": "Test", "url": "https://example.org/", "scope": "targeted"}]}
        events = [{"id": "test", "at": f"2026-12-19T05:{minute:02}:00+00:00", "status": "targeted_changed"}
                  for minute in range(50)]
        previous = builder.radar_alerts(registry, {"history": events[:49]})
        current = builder.radar_alerts(registry, {"history": events})
        self.assertEqual(len(current), builder.ALERT_LIMIT)
        self.assertEqual(current[1:], previous[:-1])

    def test_relevance_policy_and_historical_noise(self):
        src = {"scope": "discovery", "hosts": ["example.org"]}
        def classify(title):
            return builder.triage({"title": title, "url": "https://example.org/a", "categories": ["Financie"]}, src, "2026-12-20")[0]
        self.assertEqual(classify("Návrh rozpočtu kapitoly MF SR na roky 2027 - 2029"), "archive")
        self.assertEqual(classify("Zúčtovanie dotácií obciam za rok 2013"), "archive")
        self.assertEqual(classify("Usmernenie č. 2/2005-VO k verejnému obstarávaniu"), "archive")
        self.assertEqual(classify("Novela zákona o sociálnych službách"), "review")
        self.assertEqual(classify("Nové právne skutočnosti pre obce"), "high")
        self.assertEqual(classify("Metodické usmernenie pre účtovníctvo obcí 2026"), "high")
        self.assertEqual(classify("Zákon č. 583/2004 Z. z. o rozpočtových pravidlách územnej samosprávy"), "archive")
        self.assertEqual(classify("Nájomná zmluva na hrobové miesto"), "archive")

    def test_queue_dedup_never_claims_legal_status(self):
        registry = {"sources": [{"id": "test", "scope": "discovery"}]}
        row = dict(source="test", url="https://example.org/a?utm_source=x", title="Nové právne skutočnosti pre obce", categories=["Samospráva"], last_seen="2026-12-20", first_seen="2026-12-20")
        snapshot = {"checked_at": "2026-12-20", "leads": [row, dict(row, url="https://example.org/a#abc"), dict(row, url="https://example.org/b", title="Nájomná zmluva na hrobové miesto")]}
        queue = builder.working_queue(registry, snapshot)
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue[0]["priority"], "high")
        self.assertNotIn("deadline", queue[0])
        self.assertEqual(len(snapshot["leads"]), 3)

    def test_new_candidate_only_after_baseline_and_no_generic_alert(self):
        with tempfile.TemporaryDirectory() as temporary:
            registry, output = (Path(temporary) / name for name in ("registry.json", "snapshot.json"))
            registry.write_text(json.dumps({"sources": [{"id": "test", "url": "https://example.org/", "scope": "discovery"}], "topics": []}))
            def lead(title, url):
                return dict(title=title, url=url, categories=["Samospráva"], status="neoverený odkaz", deadline=None)
            a = lead("Nové právne skutočnosti pre obce", "https://example.org/a")
            b = lead("Novela zákona o sociálnych službách", "https://example.org/b")
            noise = lead("Nájomná zmluva na hrobové miesto", "https://example.org/noise")
            with patch.object(collector, "REGISTRY", registry), patch.object(collector, "OUTPUT", output):
                with patch.object(collector, "collect", return_value=("a", [a])):
                    collector.main()
                self.assertNotIn("new_candidates", [e["status"] for e in json.loads(output.read_text())["history"]])
                with patch.object(collector, "collect", return_value=("b", [a, b, noise])):
                    collector.main()
                events = [e for e in json.loads(output.read_text())["history"] if e["status"] == "new_candidates"]
                self.assertEqual(len(events), 1)
                self.assertEqual([x["url"] for x in events[0]["items"]], [b["url"]])
                with patch.object(collector, "collect", return_value=("b", [a, b, noise])):
                    collector.main()
                self.assertEqual(len([e for e in json.loads(output.read_text())["history"] if e["status"] == "new_candidates"]), 1)

    def test_official_rss_parsing_and_title_triage(self):
        registry = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        source = next(s for s in registry["sources"] if s["id"] == "slovlex-rss")
        def feed(items):
            return ("<rss><channel>" + "".join(
                f"<item><title>{title}</title><link>{url}</link></item>"
                for title,url in items) + "</channel></rss>").encode()
        pairs = [("Zákon o energetickej efektívnosti", "https://static.slov-lex.sk/law/360"),
                 ("Novela zákona o sociálnych službách", "https://example.org/false"),
                 ("Správa bez témy", "https://www.slov-lex.sk/other")]
        fp, leads = collector.parse_feed(feed(pairs), source, registry["topics"])
        self.assertEqual(fp, collector.parse_feed(feed(pairs[::-1]), source, registry["topics"])[0])
        self.assertEqual(len(leads), 1)
        self.assertEqual(leads[0]["categories"], ["Energetika"])
        self.assertEqual(collector.triage(leads[0], source, "2026-12-28")[0], "review")
        self.assertIsNone(leads[0]["deadline"])
        for raw in (b"<html>not a feed</html>", b"<rss><channel/></rss>",
                    feed([pairs[1]]), b"<!DOCTYPE rss><rss/>", b"<rss"):
            with self.assertRaises(ValueError):
                collector.parse_feed(raw, source, registry["topics"])
        atom = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Energetika</title><link href="https://static.slov-lex.sk/act"/></entry></feed>'
        self.assertEqual(len(collector.parse_feed(atom, source, registry["topics"])[1]), 1)

    def test_targeted_register_must_contain_official_detail_links(self):
        from io import BytesIO
        from email.message import Message
        class Response(BytesIO):
            def geturl(self):
                return "https://rokovania.gov.sk/RVL/Material"
            headers = Message()
        Response.headers["Content-Type"] = "text/html; charset=utf-8"
        registry = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        source = next(s for s in registry["sources"] if s["id"] == "gov-materials")
        html = '<a href="/RVL/Material/32381/1">Návrh zákona o hlavnom kontrolórovi územnej samosprávy</a>'
        with patch.object(collector,"urlopen",return_value=Response(html.encode())):
            _, found = collector.collect(source,registry["topics"])
            self.assertEqual(len(found),1)
            self.assertEqual(collector.triage(found[0],source,"2026-12-28")[0],"high")
        for html in ('<a href="/other">Návrh zákona o samospráve</a>',
                     '<a href="https://example.org/RVL/Material/123/1">Návrh zákona o samospráve</a>'):
            with patch.object(collector,"urlopen",return_value=Response(html.encode())):
                with self.assertRaises(ValueError):
                    collector.collect(source,registry["topics"])

    def test_funding_announcement_enters_queue(self):
        registry = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        source = next(s for s in registry["sources"] if s["id"] == "mpsvr")
        title = "Rezort práce zabezpečí na budúci rok financovanie domácej opatrovateľskej služby aj neverejných pobytových zariadení"
        item = dict(title=title,url="https://www.employment.gov.sk/showdoc.do?docid=72774",
                    categories=collector.classify(title, registry["topics"]))
        self.assertEqual(collector.triage(item, source, "2026-12-28")[0], "review")

    def test_read_only_probe_does_not_mutate_snapshot(self):
        with tempfile.TemporaryDirectory() as temporary:
            registry, output = (Path(temporary)/name for name in ("registry.json","snapshot.json"))
            registry.write_text(json.dumps({"sources":[{"id":"test","url":"https://example.org"}],"topics":[]}))
            output.write_text("unchanged")
            with patch.object(collector,"REGISTRY",registry),patch.object(collector,"OUTPUT",output):
                with patch.object(collector,"collect",return_value=("fp",[])):
                    self.assertEqual(collector.probe(["test"]),0)
                with patch.object(collector,"collect",side_effect=OSError("test failure")):
                    self.assertEqual(collector.probe(["test"]),1)
                with self.assertRaises(ValueError):
                    collector.probe(["unknown"])
            self.assertEqual(output.read_text(),"unchanged")

    def test_open_outages_have_stable_guid_and_clear_on_recovery(self):
        registry = {"sources":[{"id":"test","name":"Test","url":"https://example.org"},
                              {"id":"pending","name":"Nový","url":"https://example.org/new"}]}
        history = [{"id":"test","at":"2026-12-21T00:00:00+00:00","status":"error"}]
        source = dict(id="test", status="error", checked_at="2026-12-22T00:00:00+00:00", last_success=None)
        snapshot = dict(sources=[source],history=history)
        alerts = builder.radar_alerts(registry, snapshot)
        self.assertEqual(len(alerts),1)
        self.assertEqual(alerts[0]["kind"],"source_error")
        source["checked_at"]="2026-12-23T00:00:00+00:00"
        self.assertEqual(builder.radar_alerts(registry,snapshot),alerts)
        self.assertIn("1 neúspešných, 1 čaká",builder.radar_health_banner(registry,snapshot))
        source["status"]="unchanged"
        self.assertEqual(builder.radar_alerts(registry,snapshot),[])
        self.assertIn("0 neúspešných, 1 čaká",builder.radar_health_banner(registry,snapshot))

    def test_reviewed_milestones_match_calendar_export(self):
        registry = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        pairs = builder.legislative_milestones(registry)
        self.assertEqual(len(pairs),6)
        html = builder.legislative_calendar_html((PORTAL/"municipal-calendar.html").read_text(),registry)
        ics = builder.legislative_calendar_ics((PORTAL/"municipal-calendar.ics").read_text(),registry).decode()
        import re
        days = re.findall(r'data-calendar-event data-date="([^"]+)"',html)
        self.assertEqual(days,sorted(days))
        for case,m in pairs:
            self.assertEqual(html.count('id="event-'+m["id"]+'"'),1)
            self.assertEqual(ics.count("UID:"+m["id"]+"@"),1)
            self.assertIn("DTSTART;VALUE=DATE:"+m["date"].replace("-",""),ics)
        self.assertNotIn("UID:controller-uv31767",ics)
        self.assertTrue(all(len(line.encode()) <= 75 for line in ics.splitlines()))

    def test_static_gazette_metadata_and_relation_not_citation(self):
        import gazette_scan as g
        reg = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        raw = self.gazette_fixture(360)
        doc = g.parse_document(raw, 2026, 360, reg["topics"], collector.classify)
        self.assertEqual(doc["publication_date"], "2026-12-23")
        self.assertEqual(doc["approved_date"], "2026-12-08")
        self.assertEqual(doc["effective_versions"], ["2026-12-23", "2027-01-01", "2028-01-01"])
        self.assertEqual(doc["watched_relations"], ["583/2004"])
        self.assertIn("369/1990", doc["watched_mentions"])
        self.assertNotIn("369/1990", doc["amends"])
        self.assertIn("Financie", doc["categories"])
        self.assertIsNone(doc["deadline"])
        src = next(s for s in reg["sources"] if s["id"]=="slovlex-gazette")
        self.assertEqual(collector.triage(doc, src, "2026-12-29")[0], "high")
        self.assertIn("nie lehoty", builder.gazette_metadata(doc))
        self.assertIn("583/2004", builder.gazette_metadata(doc))
        with self.assertRaises(ValueError):
            g.parse_document(raw, 2026, 361, reg["topics"], collector.classify)
        with self.assertRaises(ValueError):
            g.parse_document("<html>Vyhlásené znenie</html>".encode(), 2026, 360, reg["topics"], collector.classify)

    @staticmethod
    def gazette_fixture(number, year=2026):
        return f"""<html><h1>{number}/{year} Z. z.</h1><h4>Vyhlásené znenie</h4>
        <table><tr><th>Dátum účinnosti</th><th>Novela</th></tr>
        <tr><td>23.12.{year} - 31.12.{year}</td></tr>
        <tr><td>01.01.{year+1} - 31.12.{year+1}</td></tr>
        <tr><td>01.01.{year+2} -</td></tr></table><h2>Obsah</h2>
        <table><tr><td>Číslo predpisu:</td><td>{number}/{year} Z. z.</td></tr>
        <tr><td>Názov:</td><td>Zákon o energetickej efektívnosti</td></tr>
        <tr><td>Typ:</td><td>Zákon</td></tr>
        <tr><td>Dátum schválenia:</td><td>08.12.{year}</td></tr>
        <tr><td>Dátum vyhlásenia:</td><td>23.12.{year}</td></tr>
        <tr><td>Legislatívny proces:</td><td>LP/{year}/131</td></tr></table>
        <button>Predpis mení</button><table><tr><td><a>583/2004 Z. z.</a></td><td>Rozpočty</td></tr></table>
        <button>Predpis vykonáva</button><table><tr><td>369/1990 Zb.</td><td>Samospráva</td></tr></table>
        <p>Citácia 369/1990 Zb. nie je novela.</p></html>""".encode()

    def test_gazette_scan_never_crosses_gap_and_resumes(self):
        import gazette_scan as g
        reg = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        src = dict(start_year=2026, start_number=360, max_requests=5)
        calls = []
        available = {360, 362}
        def fetch(year, number):
            calls.append(number)
            return self.gazette_fixture(number, year) if number in available else None
        fp, docs, state, err = g.scan(src, reg["topics"], collector.classify, None, "2026-12-29", fetch)
        self.assertIsNone(err)
        self.assertEqual(calls, [360,361])
        self.assertEqual(state["next_by_year"], {"2026":361})
        self.assertEqual([x["act_id"] for x in docs], ["360/2026"])
        self.assertEqual(state["stop_by_year"]["2026"], "missing_or_not_yet_published")
        available.add(361)
        calls.clear()
        fp2, docs2, state2, err = g.scan(src, reg["topics"], collector.classify, state, "2026-12-30", fetch)
        self.assertIsNone(err)
        self.assertEqual(calls, [360,361,362,363])
        self.assertEqual(state2["next_by_year"], {"2026":363})
        self.assertNotEqual(fp, fp2)
        self.assertEqual(len(docs2),3)

    def test_gazette_partial_failure_keeps_verified_prefix_and_retry(self):
        import gazette_scan as g
        reg = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        src = dict(start_year=2026, start_number=360, max_requests=5)
        def fetch(year, number):
            if number==360:
                return self.gazette_fixture(number)
            raise OSError("timeout")
        _, docs, state, err = g.scan(src, reg["topics"], collector.classify,None,"2026-12-29",fetch)
        self.assertIn("timeout",err)
        self.assertEqual(state["next_by_year"],{"2026":361})
        self.assertEqual(len(docs),1)
        _, _, state2, err2 = g.scan(src, reg["topics"], collector.classify,state,"2026-12-30",lambda *_:None)
        self.assertIn("anchor",err2)
        self.assertEqual(state2["next_by_year"],state["next_by_year"])

    def test_gazette_year_rollover_and_request_limit(self):
        import gazette_scan as g
        reg = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        src = dict(start_year=2026, start_number=360, max_requests=6)
        _, _, state, _ = g.scan(src, reg["topics"], collector.classify,None,"2026-12-29",lambda y,n:self.gazette_fixture(n,y) if n==360 else None)
        calls=[]
        def fetch(year,number):
            calls.append((year,number))
            return self.gazette_fixture(number,year) if year==2026 and number==360 else None
        _, _, updated, err = g.scan(src,reg["topics"],collector.classify,state,"2027-01-02",fetch)
        self.assertIsNone(err)
        self.assertIn((2027,1),calls)
        self.assertIn((2026,361),calls)
        self.assertLessEqual(len(calls),6)
        self.assertEqual(updated["next_by_year"]["2027"],1)


    def test_gazette_partial_persistence_in_collector(self):
        import gazette_scan as g
        reg = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        src = next(s for s in reg["sources"] if s["id"]=="slovlex-gazette")
        doc = g.parse_document(self.gazette_fixture(360), 2026,360,reg["topics"],collector.classify)
        with tempfile.TemporaryDirectory() as temporary:
            registry, output = (Path(temporary)/name for name in ("registry.json","snapshot.json"))
            registry.write_text(json.dumps({"sources":[src],"topics":reg["topics"]}))
            state=dict(next_by_year={"2026":361},anchor_hashes={"2026":"hash"},stop_by_year={"2026":"document_error"},requests=2)
            with patch.object(collector,"REGISTRY",registry),patch.object(collector,"OUTPUT",output):
                with patch.object(g,"scan",return_value=("fp",[doc],state,"timeout")):
                    self.assertEqual(collector.main(),1)
                partial=json.loads(output.read_text())
                self.assertEqual(partial["sources"][0]["status"],"error")
                self.assertEqual(partial["sources"][0]["gazette"],state)
                self.assertEqual(partial["leads"][0]["act_id"],"360/2026")
                with patch.object(g,"scan",return_value=("fp",[doc],state,None)) as scan:
                    self.assertEqual(collector.main(),0)
                    self.assertEqual(scan.call_args.args[3],state)
                fresh=json.loads(output.read_text())
                self.assertEqual(fresh["sources"][0]["status"],"unchanged")
                self.assertEqual(len(fresh["leads"]),1)
                self.assertIn("recovered",[e["status"] for e in fresh["history"]])

    def test_registry_and_case_semantics(self):
        registry = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        sources = {source["id"] for source in registry["sources"]}
        self.assertEqual(len(sources), len(registry["sources"]))
        for case in registry["review_cases"]:
            self.assertIn(case["source"], sources)
            self.assertTrue(case["references"])
            self.assertIsNone(case["annual_impact_eur"])
            self.assertIsNone(case["deadline"])
        self.assertIn("návrh", registry["review_cases"][0]["status"])
        self.assertIn("Vyhlásený zákon", registry["review_cases"][1]["status"])

    def test_rendered_leads_and_cases(self):
        snapshot = json.loads((PORTAL / "data/legislative-snapshot.json").read_text())
        html = builder.legislative_radar()
        registry = json.loads((PORTAL / "data/legislative-sources.json").read_text())
        self.assertEqual(html.count("<li data-radar-lead "), len(builder.working_queue(registry, snapshot)))
        self.assertIn("surovom dátovom archíve", html)
        self.assertNotIn("Nájomná zmluva na hrobové miesto", html)
        self.assertIn("SOZA 2027", html)
        self.assertIn("406/2025", html)
        self.assertIn("Nevyčíslený", html)
        self.assertIn("Stav automatického zberu", html)
        self.assertNotIn("href=", builder.radar_link("javascript:alert(1)", "<unsafe>"))
        self.assertEqual(builder.radar_link("javascript:alert(1)", "<unsafe>"), "&lt;unsafe&gt;")

    def test_deterministic_publication(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            builder.build(output)
            expected = PORTAL / "public"
            files = {path.relative_to(output) for path in output.rglob("*") if path.is_file()}
            self.assertEqual(files, {path.relative_to(expected) for path in expected.rglob("*") if path.is_file()})
            for path in files:
                self.assertEqual((output / path).read_bytes(), (expected / path).read_bytes(), str(path))


if __name__ == "__main__":
    unittest.main()

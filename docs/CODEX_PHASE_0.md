# Slovak Municipal Development Framework — Fáza 0
## Zadanie pre Codex: prevzatie forku a technický audit

**Dátum zadania:** 2026-12-17  
**Pracovný repozitár:** https://github.com/culikmiroslav2580/municipal-development-framework  
**Upstream:** https://github.com/honza-kasik/municipal-development-framework  
**Pilot:** Handlová 2040 (Handlová, Nová Lehota, Morovno).  
**Rozsah:** opakovateľný open-source analytický framework pre všetky slovenské obce a mestá, nie jednorazová štúdia Handlovej.

## 1. Cieľ a hranice tejto fázy

Vytvor spoľahlivý technický základ pre budúcu slovenskú adaptáciu existujúceho českého frameworku. V tejto fáze vykonaj audit, over funkčnosť pôvodného kódu a navrhni architektúru adaptácie. **Neimplementuj ešte slovenské dátové adaptéry, nové analytické výsledky, nové výpočty podielových daní, prognózy ani verejný portál.** Nezamieňaj audit s dokončením fázy 1.

Dlhodobý cieľ: z otázky o ľubovoľnej slovenskej obci získavať a overovať verejné dáta, počítať reprodukovateľné ukazovatele, posudzovať dokumenty a scenáre do roku 2040 a generovať zdrojmi podložené analytické dokumenty a interaktívny portál. Každé významné číslo musí mať zdroj, referenčný dátum/obdobie, metodiku, jednotku, identitu vstupu a výpočet. Neznámy údaj nie je nula. AI interpretuje overené výsledky, nevymýšľa číselné hodnoty ani nenahrádza deterministický model. Podmienené scenáre sa nesmú tváriť ako isté predpovede. Výstupy ostávajú oddelené od schválenia človekom.

## 2. Pracovný postup

### 0.1 Git, licencie a východiskový stav

- Over, že `origin` smeruje výhradne na používateľov fork; konfiguruj `upstream` na pôvodný projekt, ak ešte neexistuje. Nevykonávaj push na upstream ani force-push.
- Pred zmenami zaznamenaj presnú revíziu (SHA) forku a upstream základ, stav vetvy, existujúce necommitnuté zmeny a dostupnosť synchronizácie. Zachovaj cudzie zmeny; nepoužívaj deštruktívne príkazy.
- Pracuj na novej vetve `phase-0-technical-audit` (ak už existuje, bezpečne nadviaž). Nezlučuj do main bez kontroly používateľa.
- Zachovaj atribúciu autora, históriu, licenčné súbory a THIRD-PARTY-NOTICES.md. Kód je podľa upstream dokumentácie AGPL-3.0-only, pôvodná metodika/dokumentácia/textové skills CC BY-SA 4.0. Over komponentové práva podľa LICENSES/COMPONENTS.md. Samostatne zaznamenaj potenciálne podmienky získavaných/difundovaných dát, bez predpokladu, že všetky verejné údaje sú voľne redistribuovateľné.
- Prečítaj AGENTS.md, README.md, docs/architecture.md, docs/workflow.md, docs/skills.md, docs/extraction-status.md, relevantné .agents/shared a .agents/skills; rešpektuj pôvodné checkpointy a kontrakty.

### 0.2 Reprodukovateľné vývojové prostredie a základné overenie

- Použi Python podporovaný `pyproject.toml` (3.12–3.14), preferuj 3.12, ak je dostupný. Zaznamenaj OS, Python, pip, presné závislosti a verziu revízie; používaj samostatné virtuálne prostredie. Neinštaluj globálne, neznižuj verzie vyžadovaných knižníc potichu.
- Pokús sa spustiť nasledujúce kontroly; najskôr over dostupnosť nástrojov a dokumentáciu:
  ```sh
  python -m venv .venv
  # aktivuj .venv podľa OS
  python -m pip install ".[dev,audit,economy,spatial]"
  python -m pytest
  municipal-framework --help
  python -m ruff check .
  ```
- Over importy, základnú inštaláciu balíka a CLI, dokumentované príklady a voliteľné závislosti. Pridaj offline smoke test, iba ak je potrebný a používa existujúce overené testovacie fixture alebo explicitne označené syntetické dáta. Ak je možné, zreprodukuj jeden existujúci český príklad s pripnutými vstupmi; nemeň jeho výsledky a nemiešaj ich so slovenskými údajmi. Nespúšťaj nákladné alebo dlhé živé dátové sťahovania ako podmienku fázy 0.
- Zaznamenaj skutočné príkazy, návratové kódy, počet passed/failed/skipped, dôvody nedostupných kontrol a prípadnú existujúcu upstream chybu. Nikdy nehlás úspech bez vykonania. Ak sieť/prostredie zablokuje závislosti, explicitne označ stav BLOCKED/PARTIAL a nechaj presný reprodukčný postup. Neskrývaj chyby vypínaním testov, zmenou tolerancií alebo prepisovaním baseline.

### 0.3 Audit súčasnej architektúry

Zostav inventár komponentov s umiestnením v zdrojovom kóde, vstupmi/výstupmi, závislosťami, dostupnými testami, prenositeľnosťou a rizikom. Zdôvodni, čo možno znovu použiť bez zmeny, čo parametrizovať, čo implementovať ako slovenský adaptér a čo vyžaduje novú metodiku. Minimálne pokry:

| Doména / komponent | Otázka auditu |
| --- | --- |
| CLI, profil a schémy | Kde je natvrdo CZ, lokalita, formát kódu a jazyk? |
| `demography`, `cz/demography_sources.py`, kohortové modely | Je výpočet nezávislý od českých štatistických zdrojov a vekových definícií? |
| `finance`, `finance_metrics`, `cz/finance_sources.py`, RUD a `fiscal` | Oddeliť všeobecné účtovné výpočty od MONITOR, CZ klasifikácií a českých právnych pravidiel. |
| `housing`, `housing-demand` | Oddeliť sčítanie, časové rady, definície domácností a všeobecný model. |
| `spatial`, `spatial-planning`, `spatial-capacity` | Závislosti od RÚIAN/VFR/ÚHDP, NGÚP, českých vrstiev, CRS a legislatívy; zachovať bezpečné validačné pravidlá. |
| `dependencies.py`, `composition.py` | Kompatibilita identít, kontrakty, evidenčné väzby, kontrola integrity a efektívny horizont. |
| `document_text.py`, `strategy_audit*`, `strategic_*` | Audit PHSR/PHRSR a dohľadateľnosť tvrdení, opatrení, rozpočtu a ukazovateľov. |
| `publication*`, assets | Lokalizácia, gateovanie údajov a práva; offline, prístupnosť, tlač, bez falošných evidencií. |
| ingest, cache, evidence, validation, checkpointy a .agents | Opakovateľnosť, identita datasetov, stavy chýb, izolácia workspace, nezávislosť od modelu AI. |

Vyhľadaj krajinné predpoklady v kóde, schémach, CLI, konfigurácii, testoch, texte, dátumoch a menách zdrojov. Uveď konkrétne súbory a relevantné riadky. Rozlišuj pozorovanú skutočnosť od hypotézy. Navrhni kompatibilnú architektúru krajinných adaptérov (napr. samostatné `sk/` vedľa `cz/`), bez nutnosti meniť fungujúci český workflow. Ak navrhuješ spoločné rozhranie, popíš jeho dátový kontrakt, verziu, country/territory ID, časovú platnosť, zdroj, jednotky, coverage/status a spôsob validácie; neimplementuj ho nad rámec fázy 0.

### 0.4 Katalóg kandidátnych slovenských dátových zdrojov

Priprav maticu český zdroj → potenciálny slovenský ekvivalent → doména → vlastník/URL → granularita (obec, k. ú., okres, SR) → obdobie → formát/API → podmienky použitia → potrebná transformácia → stav overenia → riziko → nasledujúci krok.

Na preverenie zahrň najmä Štatistický úrad SR (DATAcube, SODB 2021 a historické série, identifikátory území), finančné dáta MF SR a verejné rozpočty/záverečné účty, RÚZ, CRZ, príslušné zdroje katastra a ÚGKK SR/ZBGIS, verejné geodáta, územnoplánovaciu dokumentáciu, oficiálne dokumenty samospráv a mesta Handlová. Ide o kandidátov, nie tvrdenie o dostupnosti API či verejnej licencii. Over dostupnosť a presnú dokumentáciu, keď sieť umožní. Neodvodzuj slovenské podielové dane z českého RUD, identifikátorov ani českého práva. Pri neoverených položkách uveď dôvod a žiadne vymyslené endpointy, údaje či pravidlá. Katalóg je audit, nie zber celého datasetu.

### 0.5 Pilot a budúce pravidlá

- Zadefinuj šablónu pilotného profilu Handlová 2040: identita mesta a administratívna hierarchia, štartovací horizont, požadované časové série, porovnateľné obce, miestne dokumenty, scenáre, zdroje, evidenčné a validačné pravidlá.
- Handlová, Nová Lehota a Morovno majú byť rozlíšené podľa skutočného územného typu a dostupnej granularite; pred použitím over oficiálne kódy a vzťahy. Nevytváraj falošné obecné ID ani neodhaduj hodnoty pre mestské časti. Ak nie je detail k dispozícii, označ ho ako unavailable.
- Územný kontext, zdroje a analýzy mesta drž oddelene od knižnice v samostatnom consuming workspace. Nekopíruj súkromné ani veľké nespracované dáta do verejného repozitára.
- Priprav verziovaný plán fáz 1–9, s jasnými závislosťami a akceptačnými kritériami. Urči rozhodnutia pred implementáciou a riziká.

## 3. Pôvodný plán ďalšieho vývoja (nemení sa)

| Fáza | Obsah |
| --- | --- |
| 0 | Fork a technický audit |
| 1 | Adaptéry slovenských verejných dát |
| 2 | Demografia Handlovej a podmienené scenáre do 2040 |
| 3 | Audit programu rozvoja / strategických dokumentov mesta |
| 4 | Rozpočet, financie a podielové dane podľa slovenských pravidiel |
| 5 | Bývanie a priestorové dáta |
| 6 | Územný plán, stavebná a rozvojová kapacita |
| 7 | Špecifické moduly Handlovej |
| 8 | Interaktívny portál s reprodukovateľnými zdrojmi a dokumentáciou |
| 9 | Nezávislé overenie, metodický a technický audit |

## 4. Povinné odovzdávané súbory

Vytvor v `docs/sk/` tieto výstupy (ak existujú, zachovaj ich a bezpečne aktualizuj):
- `PHASE_0_AUDIT.md` — baseline, výsledky kontrol, modulová matica, konkrétne nálezy a riziká.
- `DATA_SOURCE_MATRIX.md` — kandidátne a overené slovenské dátové zdroje a medzery.
- `ARCHITECTURE_DECISIONS.md` — návrh SK adaptérov, rozhodnutia, alternatívy, kompatibilita, licencie.
- `HANDLOVA_2040_PILOT.md` — rozsah profilu, administratívne overovanie a požadované dáta (bez predstieraných výsledkov).
- `ROADMAP.md` — fázy a definície dokončenia.
- `PROJECT_STATUS.md` — stručný checkpoint, SHA, stav PASS/PARTIAL/BLOCKED, výsledky testov, čo sa zmenilo, otvorené riziká a konkrétne nasledujúce úlohy pre fázu 1.

Povoľujem minimálne pomocné testy alebo dokumentačné úpravy potrebné pre overenie, nie rozsiahlu refaktorizáciu. Pokiaľ identifikuješ chybu upstream, zdokumentuj nález, reprodukciu a navrhni samostatný krok opravy. Originálny README neprepisuj a české workflows neznefunkčni. Nevytváraj falošné demo výsledky, verejný deployment ani PR do pôvodného projektu.

## 5. Akceptácia fázy 0

- [ ] Fork, origin/upstream a východiskový commit zdokumentované; pôvodné licencie, atribúcia a analytické kontrakty zachované.
- [ ] Vývojové prostredie a baseline kontroly reálne vykonané, výsledky presne zaznamenané; blokované kontroly sú viditeľné.
- [ ] Každá hlavná doména má prenositeľnostný audit a konkrétne odkazy na súbory.
- [ ] Zdrojová matica nezamieňa kandidátov s overenými zdrojmi a obsahuje dátové medzery.
- [ ] Návrh slovenskej vrstvy nenarušuje českú kompatibilitu a nepreberá české právne pravidlá ako slovenské.
- [ ] Pilot Handlová 2040 a roadmapa sú zdokumentované bez nepodložených údajov.
- [ ] Všetky požadované súbory existujú a zodpovedajú skutočnému stavu; žiadne tajomstvá, veľké datasety ani runtime cache v commite.
- [ ] Vlastné zmeny sú commitnuté na pracovnej vetve. Ak máš oprávnenie na push, pushni iba túto vetvu do forku a uveď commit SHA/link. PR do main môže byť návrh na kontrolu; automaticky nezlučuj.
- [ ] Fázu 1 nezačni bez výslovného pokynu.

Ak čas alebo výpočtový limit nedovolí všetko dokončiť, najprv ulož checkpoint do PROJECT_STATUS.md, commitni len korektné hotové výstupy a v závere jasne vypíš, čo nie je hotové. Neopakuj nákladnú prácu pri ďalšom spustení.

## 6. Záverečný report pre vlastníka

Napíš po slovensky stručné zhrnutie: stav fázy, vetva a SHA, súbory, počty testov a neuskutočnené kontroly, najdôležitejšie zistenia, riziká (vrátane licencií/zdrojov), odporúčané konkrétne prvé úlohy fázy 1. Oddeľ faktické zistenia od návrhov. Neoznač fázu ako dokončenú, ak niektoré kľúčové kritérium ostalo otvorené.

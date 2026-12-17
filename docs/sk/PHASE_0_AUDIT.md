# Fáza 0 · technický audit forku

Audit 17. 12. 2026 podľa [zadania](../CODEX_PHASE_0.md). Výsledky sa vzťahujú na zdrojovú revíziu nižšie. Návrhy slovenskej vrstvy sú v [ADR](ARCHITECTURE_DECISIONS.md).

## 0.1 · Git, východisková revízia a práva

| Položka | Overený stav pred dokumentačnými zmenami |
| --- | --- |
| Fork a `origin` | `https://github.com/culikmiroslav2580/municipal-development-framework.git` pre fetch aj push, bez samostatného push URL. |
| Lokálny stav | Samostatný existujúci diagnostický checkout, čistý index aj pracovný strom, `main` zhodná s `origin/main` na `f7e9276bae00d12d38626aa01c71fa961f62ea23831ef52573846cb6110dbc7b`. Checkout bol plytký. |
| `upstream` | Pridaný remote `https://github.com/honza-kasik/municipal-development-framework.git`. Doplnená história forku, načítaný `upstream/main` na `870cf5da79024c7ccebd0af789329dcb6ccc4399c875d5059acd1ae1426ab4d5`. |
| Spoločný základ | `git merge-base origin/main upstream/main` → `0083800e1789c33d8b5bf1e4f27a0ad6a8bb495ba0f4c5c7953e9eab85666296`. `git rev-list --left-right --count origin/main...upstream/main` → `3 4`. |
| Synchronizácia | Cez nakonfigurovanú proxy sa podarilo načítať oba repozitáre. Fork nad spoločným základom mení iba zadanie a SK rešerš. Štyri upstream commity obsahujú CI, nové overovanie citácií regulácií a aktualizácie README. Ich začlenenie má vlastný rozsah a vyžaduje nové baseline testy. |
| Pracovná vetva | `phase-0-technical-audit` založená z `f7e9276`. Pri `git ls-remote origin` vetva ešte nebola na forku. |

Zachované sú upstream história a atribúcia, pôvodné README, licenčné texty, THIRD-PARTY-NOTICES a analytické kontrakty. Software, testy a pôvodný prehliadačový kód majú AGPL-3.0-only. Pôvodná metodika, dokumentácia a textové skills majú CC BY-SA 4.0. Posúdenie opätovného použitia sa robí na úrovni dátovej distribúcie alebo konkrétneho výňatku. Verejná dostupnosť, licencia a právny základ reprodukcie sa zaznamenávajú osobitne. Audit metadát identifikoval prevádzkový `pypdf==7.4.0` ako BSD-3-Clause, ktorý existujúca tabuľka oznámení nespomína. Pre redistribuovaný wheel alebo prostredie preveriť konkrétne oznámenia knižníc. Používané natívne verzie sú GEOS 3.13.1, PROJ 9.5.1 a GDAL 3.12.4. [Komponenty](../../LICENSES/COMPONENTS.md) · [Oznámenia](../../THIRD-PARTY-NOTICES.md) · [Metodika práv](../../.agents/shared/public-sector-information-rights.md)

Audit vychádza z týchto dokumentov. [AGENTS.md](../../AGENTS.md), [README](../../README.md), [architektúra](../architecture.md), [workflow](../workflow.md), [skills](../skills.md), [stav extrakcie](../extraction-status.md), [rešerš SK](SOURCE_RESEARCH_2026-12-17.md), [evidenčný slovník](../../.agents/shared/evidence-vocabulary.md), [checkpointy](../../.agents/shared/state-and-checkpoints.md), [analýza](../../.agents/skills/municipal-analysis/SKILL.md), [audit](../../.agents/skills/municipal-evidence-review/SKILL.md) a [publikovanie](../../.agents/skills/municipal-publication/SKILL.md).

## 0.2 · Vývojové prostredie a overenie

Debian GNU/Linux 13.7 (trixie), Linux 6.18.64 x86_64, CPython 3.12.14, pip 25.0.1 v `.venv` bez globálnych balíkov. Balík 0.2.0, backend setuptools `>=77` v izolovanom builde. Kontrolný build použil setuptools 84.2.1. Zachované všetky projektové priame piny. [Metadáta balíka](../../pyproject.toml#L1-L24)

| Príkaz alebo kontrola | Kód | Pozorovanie |
| --- | --- | --- |
| `python3.12 -m venv .venv` a `source .venv/bin/activate` | 0 | Čisté virtuálne prostredie. |
| `python -m pip install .` | 0 | Nainštalovaných šesť priamych základných závislostí a tranzitívne závislosti. |
| `python -m pip install '.[dev,audit,economy,spatial]'` | 0 | Úspešná inštalácia všetkých rozšírení s pôvodnými pinmi. |
| `python -m pytest` | 0 | 282 prešlo, 0 zlyhalo, 0 preskočených. Trvanie 1259,38 s (20 min 59 s). |
| `municipal-framework --help` | 0 | Vypísal nápovedu vrátane analytických, auditných a publikačných príkazov. |
| `python -m ruff check .` | 0 | `All checks passed!` |
| `python -m pip wheel --no-deps --wheel-dir ../phase0-logs/wheel -v .` | 0 | Kontrolný build s `setuptools==84.2.1`, wheel SHA-256 `72469c2554df181700d9f3375b3981b55a6d8a590a0b7f8f4bf9b311b7144a6a`. |
| `python -m pip check` | 0 | `No broken requirements found.` |
| `python -c 'import duckdb, polars, yaml, jsonschema, xlrd, pypdf, pymupdf, geopandas, shapely, pyproj, pyogrio, pyarrow, pytest, ruff, municipal_framework'` | 0 | Základné, auditné, priestorové a vývojové importy. Import balíka smeroval do `.venv/lib/python3.12/site-packages`. |
| `profile.load(Path("examples/municipality.example.yaml"))` | 0 | Štruktúra dokumentovanej šablóny je platná pre profil `1.0.0`. |
| `municipal-framework analyse examples/municipality.example.yaml --out ../phase0-logs/example-run` | 1 | Dokumentované obmedzenie šablóny. `KeyError: 'inputs'` v `profile.py:47`. YAML neobsahuje tri pripnuté lokálne vstupy. Je to šablóna. Samostatný kandidát opravy upstream je presnejšia validačná chyba pri spustení nevyplneného profilu. |
| `municipal-framework audit-extract plan.txt --document-id PLAN --sha256 "$digest" --out claims.json` | 0 | Syntetický český text z existujúceho testu, hash z `sha256sum plan.txt`. Overenie výstupu v časti nižšie. |
| `municipal-framework demography 588024 --from 2010 --through 2025 --to 2040 --out runs/demography --cache empty-cache --offline` | 2 | **BLOCKED** pre skutočný český príklad Telč. `Cannot identify municipality: Source has no verified cached object`. V checkoute sú historické kontrolné záznamy, bez Mohelnických/Telčských archívnych dát a cache. |

Pre offline replay Telče použiť príkazy z historického checkpointu s pôvodnými pripnutými snapshotmi a lokálnou cache, potom porovnať uvedené fingerprinty. Pre Mohelnice treba archív profilu vrátane ročného panela, otváracieho stavu a scenárov. Dokumentované živé príklady README (Telč a publikácia z jeho výsledku) nemajú lokálne reálne vstupy. Počas auditu sa nesťahovali české analytické datasety. [Telč](../../state/autonomous-fiscal-telc-acceptance.json) · [Extrakcia Mohelnice](../extraction-status.md#what-the-extraction-verified) · [Pripravené vstupy](../workflow.md#1-prepare-the-analysis)

Pripravený lokálny príklad prešiel podľa [workflowu](../workflow.md#2-run-and-inspect-the-analysis). V oddelenom projekte som doplnil šablónu o pripnutý syntetický Parquet, CSV a JSON. Kohortový harmonogram použil hodnoty zo [syntetického unit testu](../../tests/test_core.py#L29-L43). Príkazy `municipal-framework analyse municipality.yaml --out analysis`, `municipal-framework analyse municipality.yaml --out replay`, `diff -r analysis replay` a `municipal-framework publish municipality.yaml --analysis analysis --out local-site` vrátili 0. Overil som hashe analytických výstupov, tlačovú stránku a stav `review_candidate` so `publisher_authorized: false`. Tento lokálny smoke zahŕňal štruktúru a integritu, bez prehliadačovej akceptácie verejného portálu.

Pri samostatnej extrakcii z pripnutého syntetického CZ textu sa potvrdili dve tvrdenia na strane 1 a identifikátor `PLAN` (kód 0 po oprave pomocnej kontroly, ktorá sa najskôr odkazovala na neexistujúce pole `candidates`. Príslušné pole je `claims`).

### Presné verzie z `python -m pip list --format=freeze`

```text
attrs==26.1.0
certifi==2026.11.20
duckdb==1.4.4
geopandas==1.1.3
iniconfig==2.3.1
jsonschema==4.26.0
jsonschema-specifications==2025.9.1
municipal-development-framework==0.2.0
numpy==2.5.5
packaging==26.4
pandas==3.1.2
pip==25.0.1
pluggy==1.7.0
polars==1.36.1
polars-runtime-32==1.36.1
pyarrow==23.0.1
Pygments==2.21.0
PyMuPDF==1.26.7
pyogrio==0.13.0
pypdf==7.4.0
pyproj==3.7.2
pytest==9.1.1
python-dateutil==4.0.0
PyYAML==6.0.3
referencing==0.37.0
rpds-py==2026.9.1
ruff==0.17.0
shapely==2.1.2
typing_extensions==4.16.0
tzdata==2026.6
xlrd==2.0.2
```

## 0.3 · Modulová matica

Odkazy na riadky zodpovedajú zdrojovej revízii `f7e9276`. Posledný stĺpec obsahuje návrh, čo urobiť po schválení príslušnej fázy.

| Komponent a konkrétna hranica | Vstupy → výstupy a závislosti | Existujúce testy | Prenositeľnosť a riziko |
| --- | --- | --- | --- |
| CLI, profil a schémy. [CLI](../../src/municipal_framework/cli.py#L57-L101) viaže demografiu na ČSÚ. [Schéma](../../src/municipal_framework/schemas/municipality.schema.json#L24-L85) používa ^CZ0[0-9]{2}$ a ORP. [Profil](../../src/municipal_framework/profile.py#L17-L55) overuje štruktúru, relatívnu cestu a SHA-256. | Príkaz/profil → dispatch alebo analýza z pripnutého Parquet, CSV a JSON. Závisí od PyYAML/jsonschema, metadát balíka a doménových workflowov. | [test_core](../../tests/test_core.py#L81-L93), [test_demography_publication](../../tests/test_demography_publication.py#L136-L151). | Opätovne použiť načítanie, ochranu ciest a hashovanie. Slovenská schéma a dispatch musia odlíšiť typ územia, krajinu a jazyk. Kolízie šesťmiestnych kódov sú vysoké riziko. |
| Demografia, [demography](../../src/municipal_framework/demography.py#L15-L24), [katalóg a resolver](../../src/municipal_framework/cz/demography_sources.py#L32-L133), [kohorty](../../src/municipal_framework/cohort_model.py#L18), [CZ model](../../src/municipal_framework/cz/demography_model.py). | ČSÚ územia, ročné bilancie, vek/pohlavie, otvorenie a národné sadzby → annual/panel, evidencia, projekcie alebo iba história. Kohorty aplikujú sadzby, vek a migračné profily. Česká cestná vrstva dodá definície a popisy. | [test_autonomous_demography](../../tests/test_autonomous_demography.py), [test_core](../../tests/test_core.py#L29-L43), [test_demography_review](../../tests/test_demography_review.py). | Znovu použiť prechod kohort a bilanciu pri zhodnej definícii otvoreného veku, dátumu a jednotky. Slovenský resolver, vstupné sadzby a zmeny metodiky vyžadujú adaptér a odbornú kontrolu. Riziko umelého rozdelenia vekových skupín. |
| Financie, [finance](../../src/municipal_framework/finance.py#L20-L72), [finance_metrics](../../src/municipal_framework/finance_metrics.py#L95-L193), [finance_sources](../../src/municipal_framework/cz/finance_sources.py#L9-L87), [klasifikácia](../../src/municipal_framework/config/finance_classification.yaml). | MONITOR (od 2010 v kóde), UCJED, ČSÚ populácia a CPI a výkazy → ročné nominálne/reálne metriky, peer coverage a validácia. `finance_metrics` zahŕňa MONITOR polia a kvantizáciu CZK. | [test_autonomous_finance](../../tests/test_autonomous_finance.py#L657). | Prenositeľné sú aritmetika so zachovaním null, faktory a výber porovnateľných období. Parametrizovať menu, škálu a kvantizáciu. Vytvoriť slovenskú účtovnú mapu a datované fázy rozpočtu. Riziko dvojitého započítania a nesprávnej konsolidácie. |
| RUD a fiskálne scenáre, [rud](../../src/municipal_framework/rud.py#L15-L24), [právne pravidlá](../../src/municipal_framework/cz/rud_rules.py), [piny](../../src/municipal_framework/config/rud_parameters.yaml), [fiscal_scenarios](../../src/municipal_framework/fiscal_scenarios.py#L15-L16). | e-Sbírka a české vyhlášky, národné vstupy, zverejnené podiely a MONITOR. Fiskál kombinuje platné závislosti a podmienenú populáciu → právny výpočet, oddelený pozorovaný výnos a scenárové rozdiely. | [test_autonomous_rud](../../tests/test_autonomous_rud.py), [test_fiscal_scenarios](../../tests/test_fiscal_scenarios.py). | Použiť validačné vzory a oddelenie pozorovania od modelu. Slovenské kritériá, časová účinnosť a národné menovatele sú nová metodika. Priamy prenos zákona alebo sadzieb má vysoké riziko. |
| Bývanie a dopyt. [housing](../../src/municipal_framework/housing.py#L21-L22), [SLDB 2011 parser](../../src/municipal_framework/cz/housing_sources.py#L1106-L1131), [housing_model](../../src/municipal_framework/housing_model.py), [metodický mostík](../../src/municipal_framework/housing_demand.py#L4342-L4430). | MOS/BVZ, české sčítania a RÚIAN 2025 → overené stavy a toky. Dopyt pridáva overené projekcie, domácnosti, obývanosť a scenárové predpoklady → stock-flow, podmienený dopyt a citlivosť. | [test_autonomous_housing](../../tests/test_autonomous_housing.py), [test_housing_demand](../../tests/test_housing_demand.py). | Prenositeľné mechanické toky, náhrada a aktivácia. Parametrizovať otvárací mostík a definície domácností. Pridať slovenský SODB/výstavba adaptér. Riziko zmeny zdroja a zámeny obývaných/celkových bytov. |
| Priestor. [spatial](../../src/municipal_framework/spatial.py#L25-L46), [CZ zdroje](../../src/municipal_framework/cz/spatial_sources.py), [validácia geometrií](../../src/municipal_framework/spatial_layers.py#L38), [CRS v kontrakte](../../src/municipal_framework/dependencies.py#L922-L947). | RÚIAN hranice, VFR budovy a parcely, kataster a ÚHDP → land use podľa registrácie, geometrie, hustoty, GeoParquet a GeoJSON. GeoPandas, Shapely, PyProj, Pyogrio, PyArrow. | [test_spatial](../../tests/test_spatial.py), [test_composition_spatial](../../tests/test_composition_spatial.py). | Znovu použiť validáciu geometrií, prekrytia, výmeru, audit pokrytia a stabilných ID. Pridať ZBGIS/kataster, parametrizovať triedy a validovať CRS. Právny typ parcely a využitie územia majú iné definície. |
| Plánovanie a kapacita. [NGÚP zdroj](../../src/municipal_framework/cz/spatial_planning_sources.py#L439-L450), [stavy](../../src/municipal_framework/cz/spatial_planning_sources.py#L607), [plánovací kontrakt](../../src/municipal_framework/spatial_planning.py#L75-L76), [kapacita](../../src/municipal_framework/spatial_capacity_workflow.py#L7791), [jadro](../../src/municipal_framework/spatial_capacity.py). | Validovaný priestor, NGÚP, lokálne regulatívy, VÚV/RÚIAN/AOPK a lesy → stav plánu, priestorové obmedzenia. Kapacita pridáva kompatibilné vrstvy, budovy, regulatívy a voliteľný dopyt → podmienený hrubý/čistý tok a verifikované hranice. | [test_spatial_planning](../../tests/test_spatial_planning.py), [test_spatial_capacity](../../tests/test_spatial_capacity.py#L1034), [test_composition_spatial](../../tests/test_composition_spatial.py). | Prenositeľný overlay a kontrola unikátnej alokácie. Vlastné slovenské účinnosti, taxonómia obmedzení, kategórie oprávnenosti a regulácia. Zachovať zásadu fail-closed, presný dátum, nulový výsledok iba pri overenom pokrytí a zhodnú časovú bázu dopytu. |
| Závislosti a kompozícia. [Identita](../../src/municipal_framework/dependencies.py#L267-L307), [overenie checkpointu](../../src/municipal_framework/dependencies.py#L510), [verzia](../../src/municipal_framework/composition.py#L51-L57), [horizont](../../src/municipal_framework/composition.py#L693-L702), [spotrebiteľská brána](../../src/municipal_framework/composition.py#L7977-L8044). | Runy s kontraktmi, hashe, artefakty a stav → graf výberu, spoločný analytický manifest, evidencia, konzistencia, identita a execution metadata. | [test_composition](../../tests/test_composition.py), [test_composition_spatial](../../tests/test_composition_spatial.py). | Zachovať graf, hashe, vnorenú izoláciu, oddelenie execution identity, statusy, selektory a efektívny horizont. Porovnávanie kódu/názvu/okresu neobsahuje krajinu ani platnosť. SK potrebuje samostatnú novú identitu. |
| Text a stratégia. [document_text](../../src/municipal_framework/document_text.py#L18-L35) obsahuje české skratky, [stem](../../src/municipal_framework/document_text.py#L245-L264) český stemmer. [strategy_audit](../../src/municipal_framework/strategy_audit.py#L220-L301), [strategic_framework](../../src/municipal_framework/strategic_framework.py#L85), [strategic_implementation](../../src/municipal_framework/strategic_implementation.py#L6). | Pripnuté PDF/PyMuPDF alebo text, konfigurované vzory, evidenčné ID, opatrenia a ukazovatele → kandidátne citácie a podobnosť, väzby, akčný register a validácia. | [test_core](../../tests/test_core.py#L101-L109), [test_strategy](../../tests/test_strategy.py). | Použiť integritu dokumentov, stránkové selektory, väzby a kontrolu registrov. Slovenské jazykové pravidlá a šablóny programov vyžadujú vzorky. OCR pre skeny a odborná adjudikácia môžu byť samostatné kroky. Podobnosť textu sama nedokladá vecnú pravdivosť. |
| Publikovanie. [Render lang=cs](../../src/municipal_framework/publication_render.py#L221), [ČSÚ texty](../../src/municipal_framework/publication_demography.py#L166), [verzia a lokalizácia](../../src/municipal_framework/publication_composition.py#L28-L95), [release gate](../../src/municipal_framework/publication_release.py), [assets](../../src/municipal_framework/assets). | Overené analýzy, dôkazy, práva, mapy, aktíva a samostatná interpretácia → lokálny HTML kandidát, tabuľky, tlač, offline data a distribučný register. | [test_demography_publication](../../tests/test_demography_publication.py), [test_publication_composition](../../tests/test_publication_composition.py). | Použiť štruktúru nálezov, filtráciu, offline tabuľky, tlač a gate schválenia. Parametrizovať menu, jazyk, zdroje, glosár, práva a datované CZ predpoklady. Akceptácia neskoršieho slovenského portálu bude zahŕňať reálny browser, klávesnicu, audit distribúcie a človeka. |
| Ingest, cache, evidencia a checkpointy. [ingest](../../src/municipal_framework/ingest.py#L35-L108), [snapshot_store](../../src/municipal_framework/snapshot_store.py#L79), [validate](../../src/municipal_framework/validate.py#L26), [evidence schema](../../src/municipal_framework/schemas/evidence.schema.json), [checkpointy](../../.agents/shared/state-and-checkpoints.md). | Zdroje, pripnuté manifesty, revízie a očakávané sklady → hashe, bezpečné overenie kópií, validačné nálezy a dôkaz. Skills riadia proces, analytiku možno spustiť bez AI. | [test_core](../../tests/test_core.py#L56-L93), [test_autonomous_finance](../../tests/test_autonomous_finance.py#L618-L654), [test_composition](../../tests/test_composition.py#L1589). | Znovu použiť obsahovú integritu a izoláciu. Pridať klientov s verziou vstupnej schémy, štandardmi časov a právami. Schému označenú ako navrhovanú nezapisovať do existujúceho registra. Pri chybe uchovať jej stav a už overené údaje. |

## Záver auditu

Krajinná vrstva má odovzdávať deterministickému jadru normalizované údaje s overenou zdrojovou identitou a dôkazmi. Prechod do SK ovplyvňuje aj kompozíciu, priestorové kontrakty, publikačné jednotky a právnu metodiku. Krajinné adaptéry a verziované SK kontrakty sú návrhom na riešenie. Uvedené CZ predpoklady boli pozorované v zdroji. V [matici](DATA_SOURCE_MATRIX.md) sú rozsah a stav každého slovenského zdroja. [Pilot](HANDLOVA_2040_PILOT.md) a [plán](ROADMAP.md) určujú podmienky overenia pred ďalšími fázami.

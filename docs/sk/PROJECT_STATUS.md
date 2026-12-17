# Projektový checkpoint · fáza 0

Dátum auditu 17. 12. 2026. **PARTIAL** pre overenie reálneho českého replay a slovenských zdrojových kontraktov. Rozsah práce tejto vetvy je audit a návrh.

| Údaj | Stav |
| --- | --- |
| Fork | `culikmiroslav2580/municipal-development-framework` |
| Pracovná vetva | `phase-0-technical-audit` |
| Východiskové SHA forku | `f7e9276bae00d12d38626aa01c71fa961f62ea23831ef52573846cb6110dbc7b` |
| Spoločný základ | `0083800e1789c33d8b5bf1e4f27a0ad6a8bb495ba0f4c5c7953e9eab85666296` |
| Porovnané SHA upstreamu | `870cf5da79024c7ccebd0af789329dcb6ccc4399c875d5059acd1ae1426ab4d5` |
| Zmeny tejto vetvy | Šesť dokumentov v `docs/sk/`. Existujúci výskumný podklad, atribúcia, licencie, kód, české workflowy a kontrakty sú zachované. |
| Inštalácia a nástroje | **PASS**. Python 3.12.14, pip 25.0.1. Základ, štyri rozšírenia, importy, `pip check`, `municipal-framework --help` a Ruff s kódom 0. |
| Úplné testy | **PASS**. `python -m pytest` → 282 prešlo, 0 zlyhalo, 0 preskočených, kód 0. Trvanie 20 min 59 s. |
| Dokumentované offline overenie | **PASS**. Pripravená šablóna so syntetickými pripnutými vstupmi prešla analýzou, identickým replay aj generovaním lokálneho review kandidáta. Extrakcia z pripnutého syntetického CZ textu potvrdila dve tvrdenia na strane 1. |
| Reálny pôvodný český príklad | **BLOCKED**. Telč offline, kód 2: `Cannot identify municipality: Source has no verified cached object`. Pôvodný archív vstupov Mohelnice chýba. |
| Pilotné územia | ZBGIS doložil Handlovú `513997` a hierarchiu. SODB a mesto doložili Morovno a Novú Lehotu ako časti Handlovej. Detailné kódy a platnosť častí zostávajú otvorené. |
| Dokumentácia | [Audit](PHASE_0_AUDIT.md) · [Dátové zdroje](DATA_SOURCE_MATRIX.md) · [Architektúra](ARCHITECTURE_DECISIONS.md) · [Pilot](HANDLOVA_2040_PILOT.md) · [Plán](ROADMAP.md) |

## Otvorené položky a nasledujúca práca

- Replay pôvodného českého prípadu potrebuje datovaný archív alebo cache od vlastníka historického runu. Presný offline príkaz a chybové hlásenie sú v audite.
- Schváliť rozsah fázy 1A a kontrakt `territory/1.0.0`. Získať datovaný výrez územného registra, kódy a časovú platnosť pre obe časti, zachovať typy a rodiča. Doplniť regresiu rovnomennosti Novej Lehoty (doložený konflikt v lexikóne) a prípad chýbajúceho oficiálneho identifikátora.
- Pred 1B dohľadať povolený verejný prístup k metadátam kocky STATdata a potvrdiť presné dimenzie a coverage. Dokumentovaný dotaz na `om7101rr` vrátil HTTP 403. Po schválení skúsiť iba reprodukovateľný výrez Handlovej 2021–2025.
- Overiť práva pre každú konkrétnu distribúciu, najmä neúplný štítok FIN 1-12, práva pri neskoršom publikovaní vrstiev, PDF výňatkov a obnoviteľných exportov. Pre slovenské podielové dane samostatne preveriť datované právne znenie a národné vstupy.
- Oddelene posúdiť aktualizáciu upstreamu a prípadnú validačnú správu pre nevyplnenú vzorovú šablónu. Prípadné preberanie upstream zmien vyžaduje opakovať baseline.

Fáza 1 čaká na výslovný pokyn vlastníka.

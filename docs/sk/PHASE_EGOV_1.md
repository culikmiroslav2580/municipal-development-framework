# Transparentná Handlová – fáza EGOV 1
Checkpoint 22. 12. 2026. Vlastník schválil postupný import. Vetva
`phase-egov-1-historical-import`, základ `6120e1d38ca5268acc5f96a4ad138bc60c137e6798077607fd17e2e2ab5d3663`.

## Roadmap (samostatná od existujúcich fáz)
1. EGOV 1 – historický export, import, kontrola úplnosti a checkpoint.
2. EGOV 2 – overenie rozdielov v pokrytí, revízií a priebežný import
   (RSS ako signalizácia, nie doklad úplnosti; pravidelné CSV porovnania).
3. EGOV 3 – väzby zmluva/objednávka/faktúra, obdobie a typ účtovnej udalosti,
   kategorizácia a analýza dodávateľov; nikdy nesčítavať tri typy dokladov ako výdavky.
4. EGOV 4 – rozpočet, záverečné účty, CRZ a obstarávanie, miestne uznesenia.
5. EGOV 5 – samostatný portalový modul a browser testy, iba po overení práv a údajov.
6. EGOV 6 – parametrizácia pre ďalšie samosprávy, automatické alerty a recenzia.

## Zdroj a reálny import
- [Oficiálny eGov register mesta](https://zmluvy.egov.sk/Egov/contracts/place:337),
  všetky tri prepínače zapnuté, export cez verejné tlačidlo CSV export.
- [RSS](https://zmluvy.egov.sk/egov/rss/place:337) zistené v živom portáli,
  funkčnosť a pokrytie zatiaľ netestované.
- ZIP obsahoval štyri CP1250 CSV súbory oddelené bodkočiarkou.
- 35 283 unikátnych dokumentov: 3 683 zmlúv, 8 315 objednávok,
  22 120 faktúr, 1 150 dodatkov, 15 výpovedí.
- Počítadlo portálu pri stiahnutí: 35 294. Rozdiel 11 (0,031 %).
  Úplnosť historického registra je **PARTIAL**, dôvod rozdielu neoverený.
- Publikačné dátumy 23. 4. 2020 až 22. 12. 2026; nejde o obdobie
  účtovných udalostí (historické dokumenty mohli byť zverejnené hromadne).
- 24 chýbajúcich cien (9 objednávok, 15 výpovedí), 214 záporných faktúr,
  1 394 nulových cien; nula je vykázaná hodnota, nie dôkaz nulového záväzku.
- Zdrojové polia vrátane neupravených dátumov a odkazov zachované
  v súkromnej SQLite databáze; prílohy dokumentov neboli sťahované.
  Primárny kľúč je eGov ID z odkazu, nie číslo dokladu.
- Všetky sumy EUR v centoch, chýbajúca suma SQL NULL, záporné hodnoty zachované.
  Žiadne súčty naprieč druhmi dokumentov ani tvrdenia o skutočnom čerpaní.

## Reprodukcia
```bash
python tools/import_handlova_egov.py /private/source.zip /private/snapshot.sqlite \
  --expected-count 35294
python tests/test_handlova_egov_import.py -v
```
Cielené testy: 5/5 PASS, Python 3.12.16; py_compile PASS.
Dva reálne offline importy s identickým auditom a SQLite SHA256
`14462093ddd4b434e44dc0b1f40fc4dee53a4592b66128d596927f81c3072664`.
Celý projektový test suite a Ruff neboli spustené (úplný checkout a nástroje
v pracovnom prostredí chýbali). [Strojový audit](EGOV_IMPORT_AUDIT_2026-12-22.json).

Súkromný checkpoint bol uložený do používateľových súborov mimo GitHubu:
originálny ZIP, SQLite a audit. SHA256 balíka
`05339ea66567e9796b12b095b875ab29a08f58a37e8db220ba6717cbea25d4e5`.
Zdroj je dostupný aj používateľovi cez verejný export, ale nové exporty sa môžu líšiť.

## Distribučné rozhodnutie
Zdroj: eGov Systems / mesto Handlová, snapshot 22.12.2026.
Verejný register poskytuje stiahnutie CSV, no licenčné podmienky masovej
redistribúcie, práva k databáze a ochrana osobných údajov ešte nie sú vyhodnotené.
Trieda 6: dočasne nezverejňovať surový export, SQLite ani detailné osobné údaje
v repozitári, verejnom portáli alebo CI artefaktoch. Verejný kód a agregované
počty bez osobných údajov (trieda 5) sú oddelené. Nejde o záver, že zdroj je
právne zakázaný. Pred externou publikáciou vykonať osobitné odborné posúdenie.

## Ďalší krok
V EGOV 2 porovnať nezávislé filtrované exporty (zmluvy/dodatky, faktúry a
objednávky) s celkovým počtom a vyšetriť možnú odlišnosť počítadla,
dátových zmien či exportného filtra. Overiť RSS a históriu zmlúv vrátane CRZ,
nepredpokladať úplnosť mimo eGov. Ukladať verzie a detegovať aj zmenené či
odstránené záznamy; až potom automatizovať pravidelné zbery.

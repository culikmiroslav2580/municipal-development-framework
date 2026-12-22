# Transparentná Handlová – EGOV 2
Checkpoint 22. 12. 2026. **PARTIAL**. Nadväzuje na draft PR #31
(EGOV 1); produkcia a main nezmenené.

## Overenia zdroja
- Pôvodný [register](https://zmluvy.egov.sk/Egov/contracts/place:337) uvádzal
  35 294 zverejnených dokumentov. Pinned ZIP obsahoval 35 283 unikátnych ID.
  Rozdiel 11 zostáva nevysvetlený; neoznačovať ho za odstránenie dokumentov.
- Živý kontrolný export ani samostatné filtrované exporty neboli získané:
  obnovenie stránky a navigácia v prehliadači skončili timeoutom.
- [RSS](https://zmluvy.egov.sk/egov/rss/place:337): curl HTTP 403, samostatná
  diagnostika urllib HTTP 200 s odpoveďou text/html, nie XML. RSS formát a
  pokrytie neoverené; status PARTIAL. Žiadne údaje z RSS sa nepromujú.
- Opakovaný offline import **toho istého** pripnutého archívu: 35 283
  nezmenených, 0 pridaných, 0 upravených, 0 chýbajúcich. Oba SQLite výstupy
  majú SHA256 z EGOV 1. Nie je to dôkaz, že živý register sa nezmenil.
- [Strojový audit](EGOV_UPDATE_AUDIT_2026-12-22.json).

## Implementácia
`tools/update_handlova_egov.py` porovná dva úplné ZIP exporty cez overený
importer EGOV 1. Identita: eGov ID, nie číslo dokladu. Porovnáva všetky
pôvodné polia (aj popis a väzby), nezávisle od poradia riadkov.
Výstup: nemenný súkromný balík oboch zdrojov/SQLite, audit, súkromný zoznam
ID a zmenených polí, SHA256 inventár a marker READY. Neprepíše referenciu
ani existujúci výstup. V prípade výpadku ostáva posledný balík nedotknutý.
Doklad neprítomný v novom exporte je iba **missing_from_export**, nikdy
automaticky odstránený. Starší, neúplný, neoverený či zmenený export
z rovnakého dňa vyžaduje kontrolu; aj kandidát s rovným počtom a bez
chýbajúcich ID musí byť pred použitím posúdený. Žiadne automatické
nahradenie referencie. Surové dáta a ID delta iba súkromne.

```bash
python tools/update_handlova_egov.py compare /private/reference.zip \
  /private/candidate.zip /private/comparison-2026-12-23 \
  --reference-count 35294 --candidate-count <observed_count>
python tools/update_handlova_egov.py rss
```

Porovnanie vracia 0 pri nezmenenom alebo použiteľnom kandidátovi, 2 pri
potrebe kontroly; chybné archívy zlyhajú bez READY. RSS 2 pri nedostupnosti
alebo neoverenom formáte. RSS fingerprint je iba signál o zložení feedu;
nepreukazuje nové dokumenty ani úplnosť. Automatizovaný workflow
`.github/workflows/egov-signal.yml` je kandidát na dennú kontrolu
(05:10 UTC) po zlúčení do main. Pri PR spúšťa iba offline regresie; pri
dennom/manuálnom behu sumarizuje iba počty a stav RSS, má read-only
oprávnenia, neodosiela surové archívy ani nemení portal. Automatický
zber CSV a plánovaný privátny import čakajú na overenie stabilného
povoleného exportného rozhrania a privátneho úložiska. Workflow zatiaľ
nie je aktivovaný v main, reálny GitHub Actions beh neoverený.

## Testy a ďalší krok
15/15 cielených offline testov PASS (5 EGOV 1, 10 EGOV 2). py_compile
PASS. Plný suite a Ruff nespustené; úplný checkout nie je dostupný.
Záver: technický porovnávač PASS; živá akvizícia a úplnosť PARTIAL.

Pred návrhom produkčných finančných výpočtov EGOV 3:
získať nezávislé filtrované exporty a vyriešiť 11 ID, potvrdiť RSS a
auditovať práva ďalšej distribúcie. Surové exporty ani SQLite nesmú byť
verejné podľa otvoreného rozhodnutia o právach v EGOV 1.

## BANÍK AI – nasledujúca samostatná vývojová vetva
V prototypovej fáze môže pracovať nad overenými agregátmi a dokumentmi
s citáciami; finančné hodnoty iba z deterministického SQL s rozlíšením
typu dokladu a obdobia, chýbajúce zdroje explicitne. Súkromný snapshot nie
je oprávnenie na publikovanie osobných údajov. Žiadne produkčné nasadenie,
žiadne LLM API alebo platený backend zatiaľ neboli implementované.

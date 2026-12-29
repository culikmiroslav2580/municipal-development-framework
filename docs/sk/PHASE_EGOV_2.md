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
17/17 cielených offline testov PASS (5 EGOV 1, 12 EGOV 2). py_compile
PASS. Plný suite a Ruff nespustené; úplný checkout nie je dostupný.
Záver: technický porovnávač PASS, RSS PASS (doplnok nižšie); úplnosť CSV PARTIAL.

Pred návrhom produkčných finančných výpočtov EGOV 3:
získať nezávislé filtrované exporty a vysvetliť rozdiel 11 dokumentov,
auditovať práva ďalšej distribúcie. Surové exporty ani SQLite nesmú byť
verejné podľa otvoreného rozhodnutia o právach v EGOV 1.

## BANÍK AI – nasledujúca samostatná vývojová vetva
V prototypovej fáze môže pracovať nad overenými agregátmi a dokumentmi
s citáciami; finančné hodnoty iba z deterministického SQL s rozlíšením
typu dokladu a obdobia, chýbajúce zdroje explicitne. Súkromný snapshot nie
je oprávnenie na publikovanie osobných údajov. Žiadne produkčné nasadenie,
žiadne LLM API alebo platený backend zatiaľ neboli implementované.


## Doplnenie – živé RSS overené 22. 12. 2026
Pôvodný RSS odkaz je HTML rozcestník, nie XML. Zo samotného rozcestníka
boli zistené štyri konkrétne odkazy s parametrom type:
- [Všetky dokumenty](https://zmluvy.egov.sk/egov/rss/place:337/type:vsetky)
- [Zmluvy](https://zmluvy.egov.sk/egov/rss/place:337/type:zmluvy)
- [Faktúry](https://zmluvy.egov.sk/egov/rss/place:337/type:faktury)
- [Objednávky](https://zmluvy.egov.sk/egov/rss/place:337/type:objednavky)

Všetky štyri odpovedali HTTP 200 s application/rss+xml a 50 položkami.
Overené RSS 2.0, identita kanála, atom:self, detail ID, guid a dátum
zverejnenia s časovým pásmom. 200 položiek naprieč feedmi predstavuje
150 unikátnych dokumentov, všetky nájdené v historickej súkromnej databáze.
Zmluvný kanál zahŕňal 40 zmlúv a 10 dodatkov. Nejde o nový historický
export a rozdiel 11 oproti počítadlu nie je vyriešený.
Príkaz `python tools/update_handlova_egov.py rss --feed all` skončil 0;
denný workflow bude po zlúčení kontrolovať všetky štyri kanály. Rozšírený
parser odmieta nesprávny kanál, duplicitné/neplatné ID a prázdny feed.
Publikuje iba agregáty, časové hranice a hash množiny ID, nikdy surový XML.
RSS je okno posledných záznamov, negarantuje úplnosť, revízie či odstránenia.
Na tie slúži porovnanie verzií plných CSV exportov. Kontrola identifikátorov
zaznamená zmenu zloženia feedu, nie zmeny textu pri rovnakom ID.
GitHub Actions beh po zlúčení stále treba overiť.
[Audit živého RSS](EGOV_RSS_LIVE_AUDIT_2026-12-22.json).

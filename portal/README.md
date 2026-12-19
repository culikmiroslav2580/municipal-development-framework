# Handlová 2040 · portál fázy 8

Statický slovenský analytický portál nad pripnutými výrezmi fáz 1–7.
Osem stránok, lokálne aktíva, bez API kľúčov, analytiky, externých fontov,
mapových dlaždíc a runtime závislostí.

## Lokálny náhľad a reprodukcia

Z koreňa repozitára:

```sh
python tools/prepare_handlova_portal_data.py
python portal/build.py
python -m http.server 8765 --directory portal/public
```

Otvoriť http://localhost:8765/ . Vygenerovaný adresár sa verzionuje a test
porovnáva každý bajt proti čerstvému buildu. Výrez hranice možno
zopakovať s pripnutým GML podľa `python tools/prepare_handlova_portal_boundary.py --help`.
Originály zdrojov nie sú v portáli. Licenčný a dátový register je v
`release.json`; zdroj kódu a výrezov je dostupný aj z metodiky.

## Testy

```sh
ruff check .
python -m pytest -q
node portal/check-interactions.cjs
# Po nainštalovaní Playwright a jeho Chromium (v prostredí s povoleným prehliadačom):
node portal/check-browser.cjs
```

Browser test overuje 390/768/1440 px, voľby scenárov, klávesnicu, dotyk,
zoom mapy, no-JS offline, lokálne odkazy a sieťové požiadavky. Voliteľne
`PORTAL_SCREENSHOTS` označuje existujúci adresár pre snímky. Vizuálna
kontrola a kontrola tlačového výstupu v prehliadači sú súčasťou akceptácie.

## Vercel

Importovať repozitár, vybrať Root Directory **portal** a Framework Preset
**Other**. `vercel.json` používa statický výstup `public`, bez build kroku.
Žiadne tajomstvá ani databáza. Pred produkčným nasadením vlastník schváli
rozsah práv a dôkazov a prejde browser test a vizuálnu kontrolu preview.
Prvé produkčné nasadenie je dostupné na https://handlova-2040.vercel.app/.
Desktopová kontrola a interaktívne prvky boli overené na živej verzii.
[Browser akceptácia](https://github.com/culikmiroslav2580/municipal-development-framework/actions/runs/50533987199)
prešla v GitHub Actions (24 vykreslení, 390/768/1440 px, dotyk,
offline bez JS, tlač A4). Mobil a tablet používajú tú istú URL; širšie
grafy a tabuľky je možné posúvať vodorovne. Nezávislé odborné overenie
zostáva vo fáze 9.

## Legislatívny radar (rozšírenie, kandidát)

Radar eviduje odtlačky stránok a odkazy, nie úplný register právnych
predpisov. Archív zachováva aj staršie odkazy a nepreklasifikuje ich spätne.
Stav zdroja a posledný úspešný zber sú oddelené. Tri konkrétne zdroje pre
SOZA a reformu PPO čakajú na prvý automatický zber; ich verejné stránky
boli predbežne skontrolované 19. 12. 2026. Dátum návrhu alebo časovej
verzie nie je termín povinnosti. Dopady na rozpočet sa bez doložených
miestnych vstupov nevyčíslujú. Odborná recenzia nebola vykonaná.

Lokálna reprodukcia z pripnutého snapshotu (bez siete):
```sh
python portal/build.py
python -m unittest discover -s tests -p test_legislative_radar.py
node portal/check-interactions.cjs
```
Zber: `python portal/collect_legislation.py` (vyžaduje sieť). Denný workflow
na main aktualizuje snapshot; nový kandidát nepovažovať za schválené
produkčné nasadenie bez výsledkov CI a kontroly.


### Automatické upozornenia

Radar generuje RSS 2.0 na `/legislative-alerts.xml` a rovnaké udalosti
zobrazuje priamo v legislatívnom radare. Čítačka RSS môže používateľovi
doručovať upozornenia podľa vlastného nastavenia; portál neposiela e-mail,
SMS ani push priamo a neukladá osobné údaje odberateľov.
Denný workflow existujúceho zberu regeneruje aj kanál. Sleduje zmenu
odtlačku, nové odkazy (po prvom zbere), prechod do výpadku a obnovenie.
Nezmenený výsledok, opakovaný výpadok ani prvotný inventár nevyvolá
nové upozornenie. Existujúci archív odkazov sa spätne nerozosiela.
Identifikátor udalosti je stabilný podľa zdroja, času a typu; kanál
a panel obsahujú najviac 40 najnovších udalostí, úplná história
zostáva v snapshote. Čas záchytu nie je dátum účinnosti zákona.
Pri presadení portálu na inú doménu upravte RADAR_URL v build.py.

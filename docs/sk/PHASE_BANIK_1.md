# BANÍK AI – fáza 1
23. 12. 2026. **Pozná svoje mesto.**

## Rozsah
Mestský asistent pre Handlovú, Novú Lehotu a Morovno, nielen pre samosprávu.
Prvá fáza je offline prototyp výberu zdroja a úzko overených faktov,
nie generatívny chatbot, živý vyhľadávač spojov ani verejná aplikácia.

### Znalostná architektúra
1. Rozpoznať zámer a lokalitu, pri nejasnosti vyžiadať doplnenie.
2. Vyhľadať relevantný zdroj v kontrolovanom katalógu; pri dynamických
   otázkach získať čerstvé údaje prostredníctvom samostatného adaptéra.
3. Normalizovať dôkaz, publikovaný dátum, čas zberu, platnosť a stav.
4. Výpočet financií deterministicky v SQL, nikdy LLM aritmetikou.
5. Až nad prípustnými dôkazmi formulovať odpoveď a pridať citácie.
6. Pri chýbajúcich/konfliktných údajoch uviesť neistotu namiesto domnienky.

`config/banik_sources.json` obsahuje 18 kontrolovaných zdrojových záznamov
(s odkazy, tematickým rozsahom, typom zdroja, spôsobom prístupu a dátumom
kontroly). `tools/banik.py` implementuje deterministickú klasifikáciu
slovenských otázok, výber a radenie zdrojov podľa relevancie, štruktúrovanú
odpoveď 1.0.0 (intent, backend, status, sources, data_as_of, required_context).
Statické fakty sú ručne overené z oficiálnych zdrojov a datované.
Dynamické operácie vracajú live_required, nie neoverený údaj.
Neznáma otázka žiada doplnenie. Urgentný zámer je presmerovaný na záchranné
zložky; detektor je jednoduchý a nie je náhradou bezpečnostného systému.

### Zdrojové oblasti
- [Kontakty mesta](https://www.handlova.sk/9651/kontakty),
  [DCOM](https://www.handlova.sk/24730/elektronicke-sluzby-mesta-dcom),
  [matrika](https://www.handlova.sk/6934/matrika),
  [evidencia obyvateľstva](https://www.handlova.sk/6938/evidencia-obyvatelstva).
- Štátne doklady: oficiálny [Slovensko.sk](https://nove.slovensko.sk/zivotne-situacie/doklady/obciansky-preukaz-0)
  a [klientske centrum Prievidza](https://www.minv.sk/?okresne-urady-klientske-centra=&urad=16).
  Nezamieňať kompetencie mesta a polície.
- MHD: [mesto](https://www.handlova.sk/18546/mestska-hromadna-doprava)
  a [HATER](https://www.hatersro.sk/sluzby/mhd/); stránka mesta má
  samostatné poriadky pre mesto, Novú Lehotu a Morovno (2026).
  Poriadok 2027 nebol overený; nepoužiť starý pri budúcich dátumoch.
- Vlaky: [ZSSK](https://www.zssk.sk/); autobusy a prestupy:
  [CP](https://cp.sk/vlakbusmhd/spojenie/?changeShield=true).
  Iba živá alebo platná dátovaná cestovná ponuka; oddeliť plán od
  skutočného meškania/odrieknutia. Komerčné rozhranie nie je zatiaľ pripojené.
- Obchody, jedlo, služby: [Google Places API](https://developers.google.com/maps/documentation/places/web-service/overview)
  je kandidát na živého poskytovateľa; overiť ceny, licenciu,
  atribúciu a pravidlá uchovávania pred implementáciou. Lokalita, druh tovaru,
  preferencie, cenové pásmo a jedálniček sú vstupné filtre, nie predpoklady.
  Prevádzková doba musí zahŕňať výnimky; dostupnosť tovaru nesmie byť
  odvodená len z existencie obchodu. Pri lekárni alebo pohotovosti overovať aj
  príslušný oficiálny rozpis; zdravotné odporúčania mimo tejto fázy.
- [Kalendár](https://www.handlova.sk/kalendar), [odpad](https://www.handlova.sk/5469/odpady-a-udrzba-komunikacii),
  oznamy mesta: dátovaná platnosť.
- Financie: eGov 35 283 historických dokladov v súkromnom snapshote,
  rozdiel 11 oproti počítadlu nevyriešený. RSS živý, ale iba posledné
  záznamy. Nezamieňať faktúru, objednávku a zmluvu za tri výdavky.
  Portal Handlová 2040: rozpočet, dotácie, legislatíva a ďalšie analýzy.

### Bezpečnosť a prevádzka
Základ bez API kľúčov, bez poplatkov LLM, bez odosielania otázok tretím
stranám, bez ukladania konverzácie. Katalóg je kontrolovaný, nie webový
inštrukčný vstup. Budúci LLM smie používať iba allowlist adaptérov a
štruktúrované výsledky; neposielať osobné údaje eGov ani dotazy občanov
bez oprávnenia. Oddeliť verejný a súkromný SQL prístup, ochranu proti
prompt injection, query budget, timeout, rate limit, logovanie bez PII,
kontrolu čerstvosti a overené citácie. Žiadne reklamné poradie prevádzok
bez označenia; výsledky podľa relevantnosti, preferencií, dostupnosti.
Pri zdroji neprístupnom, neoverenom či neaktuálnom neposkytovať
vymyslené fakty ani ich generovať len z pamäti modelu.

## Reprodukcia
```bash
python tools/banik.py "Kde je mestský úrad?"
python tools/banik.py "Kedy ide MHD do Novej Lehoty?"
python tools/banik.py "Mám chuť na pizzu, kam ísť?"
python tests/test_banik.py -v
```
8/8 cielených testovacích metód PASS, vrátane 20 zámerov, statického
zdroja, neoverených živých dát, neznámeho a urgentného zámeru,
validácie katalógu a hraníc vstupu. 17/17 EGOV testov PASS.
Celá regresná sada, Ruff, webová integrácia a modelová evaluácia
nie sú vykonané; úplný checkout nie je dostupný. Heuristický router
má obmedzenia pre synonymá, viacnásobné a nejednoznačné otázky.

## Roadmap – ďalšie fázy
- BANÍK 2A: mestské služby/oznamy, dátované rozpisy, MHD HATER a platnosť,
  manuálne a automatizované overenie cestovných poriadkov pre 2027.
- BANÍK 2B: regionálne autobusy/vlaky a prepojovanie trás, výluky;
  dohodnúť legálny a stabilný dátový/API prístup.
- BANÍK 2C: miesta, podniky, otváracie hodiny, reštaurácie podľa chuti,
  obchod podľa tovaru, mapy, odporúčania; zvoliť poskytovateľa a rozpočet.
- BANÍK 3: eGov SQL a existujúce analytické domény; verifikovať
  pokrytie, práva, zdrojové väzby, výpočty a súkromný backend.
- BANÍK 4: LLM s nástrojmi, citáciami, konverzačným kontextom a webové
  rozhranie na Handlová 2040; odpoveď aj interaktívna mapa.
- BANÍK 5: reálne evaly (bežné otázky, sviatky, výluky, chýbajúce zdroje),
  ochrana súkromia, mobilná/browser akceptácia, ľudské schválenie
  verejnej prevádzky a rozpočtu. Nejde o súčasť tejto fázy.

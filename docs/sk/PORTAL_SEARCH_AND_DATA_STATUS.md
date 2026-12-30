# Vyhľadávanie a aktuálnosť údajov – Handlová 2040

Pracovný návrh 30. 12. 2026. Modul rozširuje existujúci statický portál,
bez serverovej databázy, externého vyhľadávača, AI modelu alebo nových
externých požiadaviek. Nevykonáva nové právne, finančné ani priestorové
výpočty. Stav analytických podkladov PARTIAL zostáva zachovaný.

## Použiteľnosť

- Odkaz „Vyhľadať informácie“ je dostupný z každej stránky. Výsledky
  vedú do konkrétneho modulu, prípadu, projektu, výzvy, termínu alebo
  kalkulačky, nie na externý vyhľadávač. Pri explicitnom vyhľadaní
  sa fokus presunie na nadpis výsledkov; ovládanie „Upraviť hľadanie“
  vráti používateľa k formuláru. Zobrazených je prvých 15 výsledkov,
  ďalšie možno zobraziť bez presmerovania. Funguje aj klávesnicou.
- Podporujeme diakritiku aj písanie bez nej, viac slov, otázky so
  základnými stop-slovami, čísla a kódy, ručne definované slovenské
  synonymá a sedem oblastí. Nejde o kompletnú lematizáciu, rozpoznávanie
  preklepov ani sémantické AI vyhľadávanie. Všetky významové slová
  musia nájsť zhodu; pri nulovom výsledku možno zrušiť filtre.
- URL fragment uchováva hľadaný text a oblasť (najviac 160 znakov).
  Fragment sa neposiela v HTTP požiadavke, ale môže sa uložiť do histórie
  prehliadača alebo dostať k príjemcovi skopírovaného odkazu. Nevkladajte
  osobné údaje. Portál neposiela dopyty ďalšej službe, nepridáva analytiku
  ani neukladá dopyty na server. Hosting môže evidovať návštevy stránok.
- Bez JavaScriptu zostáva celý staticky vygenerovaný adresár položiek
  a pôvodné odkazy. Prehliadač môže využiť vlastné hľadanie na stránke.
- Priamy odkaz otvorí relevantný zbalený projekt, grant, legislatívny
  prípad alebo úverovú časť kalkulačky. Pri odkaze na starší termín
  kalendár zobrazí aj uplynulý termín; neoznačuje ho tým za nesplnený.

## Zdroje indexu a poradie

`portal/search_index.py` vytvára adresár pri každom deterministickom
`portal/build.py`. Základ tvoria kurátorské tematické položky (popisy a
slovník, nie nové dátové tvrdenia). Dynamické položky používajú:

- už verejné projekty z registra investičných signálov;
- výlučne výzvy vracané tým istým `grant_radar.register`, ktorý tvorí
  pracovný prehľad, vrátane jeho deduplikácie, stavu a označenia revízie;
- ručne preskúmané legislatívne prípady a prednostné signály z existujúcej
  prioritizovanej pracovnej fronty (nie surový archív); signály majú
  stabilný odkaz z SHA-256 kanonickej adresy a označenie „Neoverený odkaz“;
- presne tie termíny, ktoré boli skutočne vygenerované do verejného
  kalendára, vrátane jeho overených dotačných uzávierok.

Generátor kontroluje, že každý cieľ vedie na existujúcu verejnú stránku
alebo fragment a že nie je duplicitný. Do vyhľadávania sa nepridávajú
surové archívy, externé plné texty ani celý obsah tabuliek. Neoprávnenosť
konkrétneho projektu ani jeho oprávnenosť sa z tematickej zhody neodvodzuje.
Výsledok automatického signálu alebo časového záznamu nie je potvrdenou
právnou povinnosťou. Zobrazujú sa dátované stavy zo snímky.

`portal/assets/portal-search.js` porovná normalizované slová; presná zhoda
má vyššiu váhu než prefix alebo synonymum, titul má vyššiu váhu než
kľúčové slová, popis či metadáta, presná fráza v titule má bonus. Malý
bonus kategórie pomáha pri všeobecných dopytoch (napríklad dotácie a
kalendár), pri zhode skóre ostáva pôvodné poradie. Nepoužíva sa model
relevantnosti, pravdepodobnosti ani platené API. Výsledky sa vykresľujú
presunom už escapovaných uzlov, nie vkladaním dopytu ako HTML.

## Aktuálnosť údajov

Nová časť metodiky „Kedy boli údaje aktualizované?“ agreguje výlučne
pripnuté zverejnené snímky. Samostatne uvádza dátum pokusu, posledného
úspešného zberu, referenčné obdobie a rozsah dostupných zdrojov.
Chýbajúci/duplicitný/neznámy stav sa nikdy nepočíta ako úspech.
Čiastočný úspech jednej služby neznamená plný úspech radaru.
Výpadok s posledným známym úspechom je odlíšený od výpadku bez údajov.
Časový limit sa uvádza iba ak je doložený chybou v snímke; surové
technické výpisy neprenášame do nového prehľadu.

Príklad z pripnutého vstupu pri vývoji 30. 12. 2026: snímka grantov
uvádza timeout ITMS21+ a posledný úspech 29. 12. 2026. Nejde o nový
živý pokus. Pre legislatívu sú posledné úspechy po zdrojoch v radare.
Pre trh práce publikačný workflow zámerne prenáša len validované údaje;
neúspešná kandidátska snímka môže zostať iba ako auditný artefakt, teda
prehľad nepreukazuje stav posledného pracovného behu. Nový výstup
`portal/public/metodika.html` je výslovne v povolenom rozsahu obnovy
trhu práce, bez rozšírenia publikačných oprávnení.

Historické referenčné roky a scenárové horizonty neznamenajú dátumy
živých aktualizácií. Dostupná stavebná kapacita ostáva neurčená;
úspešný register nie je odborným posúdením pozemku.

## Inšpirácia (overené 30. 12. 2026)

- [Mesto Bratislava – vyhľadávanie](https://bratislava.sk/vyhladavanie):
  samostatný vstup a rozdelenie výsledkov podľa druhu informácie.
- [GOV.UK – služby a informácie](https://www.gov.uk/search/services):
  vyhľadávacie pole, počet výsledkov, filtre a možnosť ich zrušenia.
- [Helsinki – popis mestského vyhľadávania](https://www.hel.fi/en/decision-making/information-on-helsinki/design-and-digitalisation/digital-helsinki/ai-in-the-city-of-helsinkis-services/ai-register/helfi-main-search):
  orientácia občana aj pomocou otázok; Handlová používa lokálny
  deterministický slovník, nie ich model ani dizajn.

Inšpirácia je funkčná; nepreberá sa cudzí dizajn, obsah, kód ani model.

## Akceptácia

```sh
python portal/build.py
python -m pytest -q
node portal/check-portal-search.cjs
node portal/check-interactions.cjs
NODE_PATH=/cesta/k/node_modules node portal/check-browser.cjs
NODE_PATH=/cesta/k/node_modules node portal/check-accessibility.cjs
```

Regresia overuje bezpečné odkazy, verejný rozsah indexu, stavy výziev,
kalendárne uzávierky, neoverené signály, časové a chybové hranice,
reprodukovateľnosť, rozsah obnovy snímky trhu práce a bezpečnosť dopytu.
Chromium: 12 stránok × 390/768/1440 px, prirodzená otázka, diakritika,
filtre, návrat históriou, URL, prázdny výsledok, klávesnica, otvorenie
konkrétneho záznamu a staršieho kalendárneho termínu, offline a bez JS.
Doplnková CI kontrola používa pripnutý axe-core na automaticky
zistiteľné pravidlá WCAG 2.0/2.1 A/AA a overuje horizontálny pretek
pri 200 % koreňovej veľkosti písma na vyhľadávaní a metodike pri
320/390/1440 px, vrátane vyhľadaných výsledkov.
Naďalej je potrebný používateľský test s obyvateľmi a manuálny audit
asistenčnými technológiami; technické testy nie sú takým testom.

Táto integračná vetva kombinuje občiansky vzhľad PR #43 s funkciami
PR #44. Oba pull requesty ostávajú samostatné; integračná vetva je
voliteľná na kontrolu, nie nasadenie do produkcie. Kombinácia zachováva
obe automatizované kontroly prístupnosti.

# Handlová 2040 · portál fázy 8

Statický slovenský analytický portál nad pripnutými výrezmi fáz 1–7.
Jedenásť stránok, lokálne aktíva, bez API kľúčov, analytiky, externých fontov,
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
node portal/check-portal-search.cjs
# Po nainštalovaní Playwright a jeho Chromium (v prostredí s povoleným prehliadačom):
node portal/check-browser.cjs
# S dev-only axe-core@4.14.1 v NODE_PATH/app node_modules:
node portal/check-accessibility.cjs
```

Browser test overuje 390/768/1440 px, voľby scenárov, klávesnicu, dotyk,
zoom mapy, no-JS offline, lokálne odkazy a sieťové požiadavky.
Kontroluje aj 9 občianskych skratiek, 44 px hlavné ovládacie prvky, zväčšené
písmo, skok na hlavný obsah, 320 px reflow a obnovu filtrov. Samostatný
axe-core smoke test kontroluje dostupné pravidlá WCAG 2.1 A/AA;
nenahrádza manuálne overenie s používateľmi a asistenčnými technológiami. Voliteľne
`PORTAL_SCREENSHOTS` označuje existujúci adresár pre snímky. Vizuálna
kontrola a kontrola tlačového výstupu v prehliadači sú súčasťou akceptácie.

## Vyhľadávanie a dátová aktuálnosť

`vyhladavanie.html` je lokálny adresár tém a zverejnených pracovných
záznamov. Podporuje vyhľadávanie bez diakritiky, frázy, oblasti a priame
odkazy na konkrétne položky. Bez JavaScriptu zobrazí úplný adresár.
Metodika (`metodika.html#stav-udajov`) zobrazuje stav jednotlivých
zberov, posledné úspechy a referenčné obdobia. Nie je to živá kontrola
ani nové odborné posúdenie. Podrobnosti, obmedzenia a skúšky sú v
[metodike vyhľadávania a aktuálnosti](../docs/sk/PORTAL_SEARCH_AND_DATA_STATUS.md).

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
predpisov. Od P0.2 je pracovný prehľad oddelený od surového JSON archívu:
deterministické pravidlá v `legislative_relevance.py` vyžadujú konkrétny
signál zmeny/usmernenia a tematickú väzbu na samosprávu. Výslovná väzba
dostane vyššiu prioritu. Kontextové zdroje, rutinné menu, staré prevádzkové
ročníky a odkazy mimo povolených domén nepatria do pracovného prehľadu.
Kanonické URL deduplikujeme iba na zobrazenie; surové pozorovania ostávajú
v snapshote. Kritériá môžu vynechať relevantný nález, nejde o posúdenie práva.
Ručne preskúmané prípady majú zdroj, dátum kontroly a odporúčané kroky.
Dátum návrhu alebo časovej verzie nie je termín povinnosti. Dopady na rozpočet
sa bez doložených miestnych vstupov nevyčíslujú. Odborná recenzia nebola vykonaná.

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
Denný workflow regeneruje aj kanál. RSS od P0.2 posiela iba nové
prioritizované kandidátske odkazy po prvom zbere a zmeny textu špecializovaného
zdroja po porovnateľnom odtlačku. Výpadky, obnovenia, všeobecné zmeny obsahu
a surové nové odkazy ostávajú v technickej histórii, nie v RSS.
Existujúci archív sa spätne nerozosiela. Identifikátor udalosti je stabilný;
kanál a panel obsahujú najviac 40 signálov. Čas záchytu nie je dátum účinnosti.
Nové zdroje Slov-Lex – legislatívne procesy a metodiky MF SR vyžadujú prvý
živý zber; JavaScript shell sa označí ako neúspech, nie úplný zber.
Pri presadení portálu na inú doménu upravte RADAR_URL v build.py.

## Kalkulačka SOZA: finančné dopady (kandidát na review)

Na stránke Legislatívny radar je porovnanie základnej odmeny 2026 a návrhu 2027
pre verejné miestne podujatia na voľnom priestranstve bez vstupného (2026 C.2.4.6–8;
2027 C.2.2.6). Primárne zdroje, verzie, rozsah a metodika sú priamo v rozhraní.
Kontrola 19. 12. 2026: oficiálna stránka označuje 2027 za návrh; číselné údaje
boli porovnané s textom návrhu a informačným dokumentom SOZA. Strany 45–46
platnej verzie boli vizuálne skontrolované; vizuálne načítanie návrhu zlyhalo.

Výpočet je bez DPH a pred zľavami, neuplatňuje osobitné licenčné dohody ani
sankcie. Používateľ dodáva skutočné alebo scenárové náklady, celé EUR a celé
tarifné hodiny/dni; nie sú predvyplnené miestne údaje. V roku 2026 sa do základu
zahŕňa kreatívna zložka a ozvučenie, v návrhu 2027 iba kreatívna zložka.
Pri iných tarifách je možné porovnávať vlastné doložené odmeny alebo vlastné
odhady; nejde o automatický výpočet podľa príslušného sadzobníka. Výsledok je
podmienený, nie faktúra; DPH a zľavy treba posúdiť zvlášť. Neúplný riadok
blokuje agregáciu. Bez siete a bez uloženia vstupov na server; žiadne nové
závislosti. Kalkulačka nemá tvrdé väzby na počet obyvateľov ani rozpočet Handlovej.

```sh
node portal/check-soza-impact.cjs
python portal/build.py
python -m unittest discover -s tests -p test_legislative_radar.py
node portal/check-interactions.cjs
# S Playwright/Chromium:
node portal/check-browser.cjs
```
Všetky testovacie sumy sú syntetické alebo reprodukujú dva ilustračné príklady
v návrhu SOZA (16 000 a 54 000 EUR). Automatický výpočet nepreberá aktualizácie
sadzieb z radaru; po zmene tarify je potrebná odborná aktualizácia a testy.

## UI redesign – päť pracovných oblastí

Spoločná navigácia a aplikačný rámec sú definované v `portal/build.py` (UI,
PAGE_LABELS, SECTIONS, ui_navigation, ui_link). Na desktope je ľavý panel,
na tablete a mobile kompaktné menu; analytika a stratégia majú vnorené
odkazy na pôvodné statické stránky. Nové stránky `analytika.html` a
`kalkulacky.html` používajú rovnaký generátor. Pôvodných deväť URL, RSS,
identifikátory grafov, zdrojov a upozornení zostali zachované. Starý odkaz
`legislativa.html#soza-impact` vedie na blok s odkazom na samostatnú kalkulačku.
Bez JavaScriptu zostávajú navigácia, odkazy, tabuľky, metodika a RSS dostupné.
Nejde o multi-tenant implementáciu: konfigurácia identity a navigácie je
pripravená na opätovné použitie, konkrétne analytické údaje a texty sú pilotné.
Tarifný engine, zber, RSS generovanie, analytické údaje a modely sa nemenia.

CI overuje deterministický build, celú Python sadu a browser interakcie
pri 390/768/1440 px; snímky všetkých jedenástich stránok a vyplnenej
kalkulačky sú v artefakte handlova-browser-screenshots.

## Kalkulačka PPO – reforma opatrovania

Na stránke Kalkulačky je samostatný rozpočtový scenár pre obec ako
poskytovateľa terénnej opatrovateľskej služby; radar naň odkazuje.
Nejde o výpočet individuálneho nároku, pobytovej služby či dotácie
externému poskytovateľovi. Mesačné stropy formálnej starostlivosti
(časová verzia 1. 1. 2027) a bežný kombinovaný režim bez kumulácie sú
pripnuté k zákonu 406/2025 a zverejneným sumám MPSVR. Podklady boli
skontrolované 19. 12. 2026; odborná recenzia neprebehla.
Zákon: https://static.slov-lex.sk/static/SK/ZZ/2025/406/20270101.print.html
MPSVR: https://employment.gov.sk/sk/rodina-socialna-pomoc/prispevok-pomoc-pri-odkazanosti/vyska-prispevku.html

2026: ročné náklady mínus úhrady, NP POS a ďalšie externé príjmy.
2027: ročné náklady mínus modelované PPO, doplatky bez PPO a ostatné
externé príjmy. PPO je časť úhrady, nie ďalší príjem nad účtovanú sumu.
Vstupy dodáva samospráva; bez fiktívnych miestnych údajov. Záporné krytie
je modelový prebytok. Pri kombinácii a nepravidelnom čerpaní je možné
zadať ručný scenár doložených úhrad, nie automatický výpočet kumulácie
alebo preddavku. Nevyhodnocuje ochranu príjmu, likviditu či oprávnenosť.
Žiadne osobné údaje ani serverové ukladanie. Radar nemodifikuje sadzby.

Testy: `node portal/check-ppo-impact.cjs`, následne existujúci build,
testy radaru, SOZA a Playwright (390/768/1440 px, no-JS).

## Monitor stratégie a investičných projektov – prechod 2026

Sekcia Stratégia obsahuje dátovo riadený register `data/investment-monitor.json`.
Výber zahŕňa projekty známe pred nástupom vedenia a signály z nového obdobia.
PRM 2022–2030 je východiskový dokument, nie automaticky nový program vedenia.
Druhy dôkazov sú oddelené od skutočného stavu plnenia. Verejná priorita ani
bod programu MsZ nie je schválený záväzok. Neznámy rozpočet, čerpanie, termín
a plnenie ostávajú null. Zverejnený návrh rozpočtu nie je schválený rozpočet.
Zdroje boli skontrolované 19.12.2026; zápisnice/uznesenia a zmluvy zatiaľ nie sú
úplne overené. Výber nie je úplný register mesta. Aktualizácia záznamov je ručná
po overení dôkazov; existujúci automatický radar nemení projektové stavy.
Filter a detaily fungujú offline; bez JS sú všetky záznamy dostupné.

## Centrum kalkulačiek a rozpočtový simulátor

Katalóg na kalkulacky.html má tri nástroje. Odkazy #soza-impact a #ppo-impact
ostávajú kompatibilné; bez JS sú všetky metodiky dostupné. Prepínanie ponecháva
vstupy v pamäti stránky, neukladá ich na server. Nový simulátor využíva historické
bežné príjmy 17 562 330,07 €, výdavky 16 902 964,47 €, DPFO 6 242 952,33 €,
vykázané úvery/výpomoci 542 700,89 € z PHASE_4_FINANCE.md (2025) a existujúce
projekcie. Nejde o schválený rozpočet 2027, zákonný výpočet DPFO či dlhu.
Neutrálne nulové budúce predpoklady sú označené; pokročilé podiely miezd,
energií, populácie, investícií, grantov, istiny a dodatočného úroku zadáva
používateľ. Model počíta ročne nominálne sumy, bez nových úverov a rezerv;
medziročné prebytky sa nezapočítavajú do súčtu nedostatkov. Pôvodný SOZA/PPO
engine a analytické modely sa nemenia. Test: node portal/check-budget-impact.cjs.

### Dotačný radar

V stratégii (kotva `#dotacny-radar`) sú oddelené dátované preskúmané prípady a
automatické signály financovania. Register zdrojov a témy sú v
`data/grant-sources.json`, ručne preskúmané dôkazy v `data/grant-reviewed.json`.
Denný workflow `grant-monitor.yml` z hlavnej vetvy zbiera nové odkazy
(`python3 portal/collect_grants.py`), zachováva prvý a posledný záchyt a predchádzajúce
výsledky pri výpadku, potom regeneruje publikáciu. ITMS21+ sa zbiera cez
oficiálne stránkované API, ostatné zdroje poskytujú verejné HTML odkazy.
Chybný alebo prázdny zdroj je označený ako neúspešný. Radar viditeľne
uvádza dátum posledného úspešného zberu ITMS a pri výpadku nevkladá
nepotvrdené termíny ITMS do kalendára. Nezávislá diagnostika bez úpravy
snímky: `python3 portal/collect_grants.py --probe-itms --archive /tmp/itms-probe`.
Pri úspešnom úplnom zbere možno pripraviť novú kandidátsku snímku mimo
produkcie: skopírovať aktuálny JSON do pracovného súboru a použiť
`--snapshot` s touto cestou a `--archive`; pred publikovaním skontrolovať
stav všetkých zdrojov a zmeny oproti najnovšiemu main.
Termíny, stav, oprávnenosť, alokácie a spolufinancovanie vyžadujú doloženú kontrolu;
tematická zhoda s investíciou nie je potvrdená oprávnenosť ani financovanie.

## Kalendár a nový investičný úver
Kalendár v legislatívnom radare (#kalendar), dostupný aj z prehľadu mesta, má 12 dátovaných položiek s rozlíšením podmienených lehôt, účinnosti, financovania a dvoch kandidátskych dotačných uzávierok. Filtre a odpočet dní Europe/Bratislava; ICS export s 7-dňovou pripomienkou je manuálny import, bez synchronizácie. Termíny sa overujú ručne, radar ďalej monitoruje zdroje. Bez JS je zoznam a export dostupný. Nie je to úplná evidencia plnenia.
Simulátor modeluje jeden nový investičný úver: rovnomerná istina, fixný ročný úrok, čerpanie na začiatku roka, splátka na konci. Úrok je bežný výdavok, istina a čerpanie finančné operácie. Obmedzenie na nepokrytý kapitálový výdavok, splátkový kalendár aj po 2040. Predbežný § 17 ods. 6 test vyžaduje ručné doložené agregáty pre rok 2026/2027; 60 % a 25 % sa porovnávajú bez zaokrúhľovania percent. Výnimky, ručenia, dodávateľské úvery a krátenie základne sú zodpovednosťou overovateľa. Hranice 50/58/60 a ods. 13/14 vysvetlené; bez právneho stanoviska či prognózy budúcich pravidiel. Pôvodný nulový úver zachováva výsledky.

## Aktualizácia trhu práce a pripravenosť po audite

Nové mesačné výrezy ÚPSVaR sú oddelené od deterministického archívu 2025
v `data/labour-snapshot.json`. Prvý zber január–november 2026 bol overený
existujúcim validátorom 52 obcí; týždenný workflow `labour-monitor.yml`
kontroluje ďalšie ročníky a archivuje kandidátsky artefakt. Po schválení vlastníkom 20.12.2026 sa úspešne validovaný zber automaticky publikuje len do štyroch povolených súborov; pri chybe sa produkčný snapshot nemení a zlyhanie je zaznamenané vo workflow. Portál zobrazuje referenčné obdobie, dátum kontroly
a odkazy na zdroje, nie tvrdenie o aktuálnom stave v reálnom čase.
Podrobnosti a zostávajúce externé podmienky: [PILOT_READINESS](../docs/sk/PILOT_READINESS.md).

### Pracovné filtre a export legislatívnych signálov

V pracovnom prehľade možno hľadať viac slov v ľubovoľnom poradí, bez
diakritiky, a kombinovať ich s oblasťou, prioritou a zdrojom. Tlačidlo
**Zrušiť filtre** obnoví všetky signály. **Export výsledkov (CSV)** stiahne
len zobrazené automatické signály do UTF-8 súboru (BOM, bodkočiarka pre
lokálne tabuľkové procesory) vrátane zdroja, odkazov a dátumov záchytu.
Texty z externých zdrojov sú ošetrené proti interpretácii ako vzorce.
Každý riadok ostáva neovereným odkazom, nie potvrdenou povinnosťou.
Nejde o export ručne posúdených prípadov, termínov účinnosti ani právnych
záverov. Export je lokálny, bez internetu, odosielania či ukladania údajov
na server. Bez JavaScriptu zostávajú pôvodný zoznam a jeho zdroje dostupné.

### Kontrola pokrytia legislatívneho radaru (28.–29. 12. 2026)

- Ručná kontrola primárnych zdrojov odhalila chýbajúce prípady 360/2026,
  351/2026, UV-31767/2026 a UV-35923/2026 a doplnila oznámenie MPSVR
  z 22. 12. k reforme opatrovania. Prípady nie sú nezávislou právnou recenziou.
- Nové zdroje: kandidátsky RSS Slov-Lex, zoznam materiálov vlády a
  prehľad predložených návrhov NR SR. Kým neprebehne úspešný živý zber,
  zostávajú v stave čakajúci/neoverený. RSS podporuje RSS 2.0 a Atom;
  prázdny, neplatný alebo neoficiálny obsah sa nepovažuje za úspech.
  Pri zoznamoch vyžadujeme odkaz na detail, inak zber zlyhá bezpečne.
  Pokrytie je obmedzené na obsah dostupnej strany/kanála; nejde o
  úplné prehľadávanie parlamentu, legislatívnych procesov či Zbierky zákonov.
- Pracovné signály zahŕňajú energetiku, vybrané čísla novelizovaných
  predpisov a oznámenia financovania. Ide o záchyt podľa titulku,
  nie parser úplného textu a právnej účinnosti.
- Otvorený výpadok zobrazuje horné upozornenie a RSS položku so stabilným
  ID za jeden incident; po obnovení zberu incident už nie je otvorený.
  Posledné úspešné údaje zostávajú zachované. Nezamieňať s právnou zmenou.
- Šesť potvrdených zákonných dátumov/míľnikov energetiky sa renderuje
  z registra prípadov do HTML aj ICS. Dátumy navrhovaných zákonov sa
  automaticky nepridávajú ako lehoty. Kalendár nezaručuje splnenie povinnosti.
- PPO: samostatný povinný scenárový vstup štátnej podpory 2027, bez
  predvyplnenej sumy; ostatné príjmy ju musia vylúčiť. Celoštátna suma
  nie je alokácia mesta.
- Diagnostika bez zápisu: `python3 portal/collect_legislation.py --probe
  slovlex-rss gov-materials nrsr-bills` (jednorazová sieťová kontrola zdrojov).
  PR CI ju spúšťa samostatne ako neblokujúcu kontrolu; prípadný výpadok
  je explicitný výsledok diagnostiky, nie úspech zberu.

### Nezávislý zber Zbierky zákonov (29. 12. 2026)

Sekvenčný zber využíva informatívne statické vyhlásené znenia Slov-Lexu
(`static.slov-lex.sk/static/SK/ZZ/{rok}/{číslo}/vyhlasene_znenie.html`),
od čísla 351/2026. Každý dokument musí mať zodpovedajúce číslo a dátum
vyhlásenia; nesprávny dokument, zlyhanie siete alebo chýbajúce číslo sa
nepreskakuje. Kontrola opakuje poslednú overenú kotvu, pokračuje uloženým
kurzorom, v januári sleduje oba ročníky. Limit je 14 požiadaviek na beh;
HTTP 404 označuje hranicu alebo medzeru, nie úplnosť Zbierky zákonov.
Pri neskoršom výpadku ostáva už overený úsek zachovaný.

Záznam obsahuje číslo, dátum vyhlásenia, typ, LP identifikátor (ak je k
dispozícii), začiatky časových verzií a SHA-256 zdrojového dokumentu.
Explicitné tabuľky „Predpis mení/ruší“ sa odlišujú od obyčajných citácií
sledovaných predpisov v texte. Citácia nie je dôkazom novelizácie.
Automatické signály nevytvárajú zákonnú povinnosť ani nový termín v kalendári.
Odkaz na záväzné PDF slúži na manuálne overenie. Pracovný prehľad a CSV
uvádzajú identifikátor, publikáciu a relevantné odkazy; RSS ostáva signálom
na odborné posúdenie.

Read-only diagnostika: `python3 portal/collect_legislation.py --probe slovlex-gazette`.
Nový zber je neoverený do úspešnej živej kontroly; nepokrýva návrhy, MPK ani
historické obdobie pred začiatočným číslom. Ostatné zdroje zostávajú v radare.


## Verejné rozhranie pre obyvateľov

Prezentácia používa jasné názvy v navigácii a priamy vstup podľa bežných
otázok. Ovládanie je viditeľné bez skrytého hamburger menu. Nastavenie
„Väčšie písmo“ sa ukladá iba lokálne v prehliadači, ak je úložisko dostupné.
Ovládanie filtrov a kalkulačiek vyžaduje JS; obsah, zdroje, tabuľky a odkazy
sú dostupné aj bez JS.

Úvodná fotografia je archívna Handlová (Branik P, 20. 8. 2010,
CC BY-SA 3.0, zmenšená do WebP), nie zobrazenie aktuálneho stavu.
Viac o zmenách a akceptácii v [UX zápise](../docs/sk/UX_RESIDENT_PORTAL.md).

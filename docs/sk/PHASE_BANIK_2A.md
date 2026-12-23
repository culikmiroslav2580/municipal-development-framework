# BANÍK 2A – mestské služby, oznamy a MHD

Stav k 23.12.2026. Nadväzuje na BANÍK 1 (PR #33). Samostatný offline/opt-in
backend; neobsahuje LLM, verejné UI, platené API ani nasadenie.

## Čo pribudlo
- Sedem nových zámerov mestskej agendy: miestne dane, pes, mestský byt,
  overovanie podpisov, sociálne oddelenie, školy, verejné osvetlenie.
  Všetko naviguje na oficiálny zdroj, bez vymyslených právnych postupov.
- Rozpis MsÚ na 21.12.2026–6.1.2027 vrátane víkendov, sviatočných
  uzávierok a skoršieho konca pokladní. Od 7.1.2027 len zverejnený
  pravidelný týždenný vzor, nie potvrdenie aktuálnych hodín konkrétneho
  oddelenia. Zdroj: https://www.handlova.sk/novinka/146554/otvaracie-hodiny-mestskeho-uradu-pocas-sviatkov
  a https://www.handlova.sk/9651/kontakty-a-strankove-hodiny.
- HATER oznámil zachovanie 14-dňového zvozu a výmenu parity týždňov
  v roku 2027; konkrétne ulice/dátumy bez úplného rozpisu nezodpovedáme.
- Živý RSS mesta (https://www.handlova.sk/rss), výslovný opt-in
  `--live-notices`: obmedzená sieťová požiadavka, XML bez DTD/ENTITY,
  iba oficiálne odkazy a filtrované praktické titulky, žiadne telá článkov,
  žiadne ukladanie dotazov alebo RSS položiek. Nezamieňať publikovanie
  oznamu za platnosť udalosti. Filter nie je úplný ani univerzálny.
  Živý test 23.12.: 10 položiek vo feede, 1 vyhovela filtru.
- 3 linky MHD, 6 smerov, 72 stĺpcov spojov a 124 riadkov zastávok
  (vrátane opakovaných zastávok). Všetky tri oficiálne PDF zo
  https://www.handlova.sk/18546/mestska-hromadna-doprava stiahnuté,
  SHA-256 uložený pri zdroji. Textové tabuľky normalizované po stĺpcoch,
  počet buniek kontrolovaný pre každý riadok. Legenda linky 2
  vizuálne kontrolovaná: pracovné dni, víkend, letná/zimná verzia,
  školské prázdniny a výnimky 24.–26.12. a 31.12. Dátum platnosti
  pôvodných PDF 1.7.–31.12.2026, vyhľadávanie povolené iba
  23.–31.12.2026 (obdobie, pre ktoré sme overili kalendár). Po
  31.12. sa neponúkne žiadny spoj zo starého rozpisu. Zatiaľ bez
  prestupov, skutočných meškaní, výluk, cien a automatického prepisu PDF.
  V zdroji Morovno opravené formátovanie času 16:.20 → 16:20
  a preklep cenrum → centrum. Identické odchod/príchod/line deduplikované.
- Samostatná kontrola indexu a SHA-256; nové PDF sú kandidáti na
  manuálnu kontrolu, nie automaticky nové platné spoje.
  Nie je nastavený plánovaný beh ani notifikácia.

## Reprodukcia
```bash
python tools/banik.py "Kedy je otvorený mestský úrad?" --date 2026-12-23
python tools/banik.py "Kedy ide MHD do Novej Lehoty?" --date 2026-12-23 --time 08:00 --from-stop centrum --to-stop "Nová Lehota, dedina"
python tools/banik.py "Aké sú aktuálne oznamy mesta?" --live-notices
python tools/banik_mhd_check.py
python tests/test_banik_city.py -v
python tests/test_banik.py -v
```

Zmluva fázy 1 ostáva kompatibilná: explicitné voliteľné kontextové
parametre day/after/origin/destination/live_notices; výsledok môže
obsahovať details. Stav published_timetable/published_schedule
nie je živé overenie prevádzky; live_feed_titles označuje iba
úspešné načítanie RSS. Bez dátumu a presných zastávok sa nevyvodzuje
odchod. Lokalita bez konkrétnej zastávky nie je automaticky zastávka.

## Hranice a nasledujúca fáza
Pred januárom 2027 získať a overiť nový oficiálny rozpis a kalendár.
Doplniť úplný pouličný rozpis odpadu a rozšíriť praktické RSS kategórie.
BANÍK 2B: regionálne vlaky/autobusy, schválený dátový/API prístup,
odchody/príchody, prestupy a výluky. BANÍK 2C: miesta, podniky, otváracie
hodiny, reštaurácie podľa preferencií, obchody podľa tovaru.

Testy: 16 nových + 8 BANÍK 1 + 17 EGOV = 41 cielených metód PASS.
Úplný checkout, globálna regresia, linter a nasadenie neboli dostupné.

Živá kontrola indexu 23.12.2026: všetky tri pripnuté PDF dostupné,
SHA-256 zhodné, bez chýbajúcich odkazov. Dva ďalšie odkazy sú
koncesná zmluva 2026 a mapa trás (nie nový rozpis pre rok 2027);
až manuálne preverenie odlišuje typ dokumentu. Nový rozpis 2027
na tomto indexe v čase kontroly nebol zistený.

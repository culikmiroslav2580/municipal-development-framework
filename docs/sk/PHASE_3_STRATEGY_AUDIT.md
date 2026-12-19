# Fáza 3 · Audit programu rozvoja Handlovej 2022–2030

Audit k 18. 12. 2026 sa týka obce **SK/municipality/513997**. Zahŕňa **17 vybraných záznamov** a samostatnú maticu troch opatrení. Najvyššie priority sú doplniť ročné vyhodnotenia, určiť spôsob merania spokojnosti a dostupnosti služieb a prepojiť prioritné projekty s dokladmi o financovaní. Stav dôkazov je **PARTIAL**.

## A · Východisko a verzia dokumentu

Vetva `phase-3-sk-strategy-audit` vznikla z aktuálneho `main` na `b3d4b14`. Lokálny prípravný checkpoint a jeho originály sa zachovali bez zmien. Východisko tvoria technický audit, územné a populačné kontrakty, mestský import 1C a podmienené scenáre fázy 2. [Fáza 0](PHASE_0_AUDIT.md) · [1A](PHASE_1A_TERRITORY.md) · [1B](PHASE_1B_POPULATION.md) · [1C](PHASE_1C_DEMOGRAPHY.md) · [2](PHASE_2_PROJECTION.md)

Mesto v správe datovanej na stránke 26. 7. 2022 výslovne potvrdzuje schválenie programu a odkazuje na jeho zverejnenie. HTML atribút `datetime` uvádza 25. 7. 2022. Ide o údaje článku, presný dátum hlasovania a číslo uznesenia ostávajú neoverené. Verejný portál rokovaní vrátil HTTP 403. Mestské správy o plnení uznesení za 2022, 2023 a 2024 sú súhrny a identifikujú iné rozhodnutia. Nedoložili konkrétne schvaľovacie uznesenie k PRM. [Správa o schválení](https://www.handlova.sk/novinka/33957/poslanci-schvalili-program-rozvoja-mesta-handlova-na-obdobie-rokov-2022-2030) · [Súhrny MsZ](https://www.handlova.sk/18522/spravy-o-plneni-uzneseni-msz)

Auditovaná distribúcia je 123-stranové PDF publikované mestom 13. 4. 2023 v sekcii programu. Správa dokladá schválenie programu a presná bajtová väzba na prílohu uznesenia zostáva otvorená. Prílohy PDF sú SWOT (fyzické strany 80–101), akčný plán (102–109) a vyhodnotenie prieskumu (od 110). Stránka uvádza aj vstupnú správu a vyhodnotenie programu 2016–2022, každé ako samostatný dokument. Oficiálne vyhľadávanie podľa názvu našlo správu o schválení, skoršie oznámenie a stránku programu. Dotaz „dodatok k programu rozvoja“ vrátil prázdny zoznam. Samostatný dodatok ani ročné vyhodnotenie súčasného akčného plánu sa v kontrolovaných zdrojoch nenašli. Ide o medzeru v pokrytí vyhľadávania. [Stránka programu](https://www.handlova.sk/14480/prm-mesta-handlova-2022-2030) · [Skoršie oznámenie](https://www.handlova.sk/novinka/32357/oznamenie-o-strategickom-dokumente-program-rozvoja-mesta-handlova-2022-2030)

[Inventár a auditný vstup](handlova-strategy-audit.json) uvádza presné URL, lokálne názvy, vydavateľov, dátumy alebo neznámy dátum, MIME, rozsah, podmienky lokálnej práce, SHA-256 a selektory. Hlavné PDF má SHA-256 `3d3fc32e300e06bdea5004cf48820a9e13b644d6a586da79a5c7bfbded82ac4b`. Schvaľovaciu správu čítame z HTML s SHA-256 `0eb9da95c1880c63afc0ca1f297c84e38c0e084046066ffe81e021479d422223`. Originály, textové extrakcie, rendery a lokálne výstupy ostávajú v pracovnom priestore. Budúca distribúcia PDF, grafiky, výňatkov a prípadných osobných údajov vyžaduje vlastné posúdenie.

## B · Metóda a rozsah

Účelová vzorka pokrýva numerické tvrdenia, demografickú hypotézu, SWOT, všetky tri strategické ciele, vybrané ukazovatele, harmonogram a finančný rámec. Prvý reálny beh vyhodnotil deväť záznamov. Rozšírený beh pridal osem. Menovateľ verdiktov je **17 záznamov vzorky**. Mesto uvádza 22 opatrení a 95 ukazovateľov. Výber nebol náhodný a z podielov nemožno odvodiť stav celého programu. [Správa mesta](https://www.handlova.sk/novinka/33957/poslanci-schvalili-program-rozvoja-mesta-handlova-na-obdobie-rokov-2022-2030)

Pri faktoch sa posudzuje zhoda územia, jednotky, definície a referenčného obdobia. Kontextová porovnateľnosť je oddelená od samotnej numerickej zhody. Pri SWOT sa kontroluje konkrétnosť javu, podmienky, časový rámec a opora v dôkazoch. Ciele sa hodnotia podľa väzby na problém a merateľnosti výsledku. Pri opatreniach sa kontroluje prepojenie cieľa, gestora, ukazovateľa, termínu, vykazovania a finančného podkladu. Závažnosť je vysoká pri dôsledkoch na merateľnosť cieľa, rozhodnutie o financovaní alebo sledovanie plnenia. Stredná označuje medzeru v porovnaní alebo vykazovaní. Nízka sa týka doplnenia kontextu alebo zdrojového údaja. Vzorka nemá súhrnné skóre kvality.

**Verdikty v rozsahu vzorky.** Potvrdené (`supported`) 7, rozporné (`contradicted`) 1, nedostatok dôkazu (`insufficient_evidence`) 2, neporovnateľné (`not_comparable`) 1, zastaraný plánovací podklad (`outdated_at_audit_date`) 1 a ciele, úsudky alebo hypotézy (`not_factual_claim`) 5. Pri pláne znamená „potvrdené“ doložený zápis v dokumente. Plnenie opatrenia, čerpanie a účinok vyžadujú osobitný dôkaz.

## C · Hodnotiaca matica

Fyzická strana PDF je v stĺpci uvedená ako prvá, vytlačené číslo je v zátvorke. Tabuľka zhŕňa [presné selektory a dôkazy](handlova-strategy-audit.json). [Oficiálny program](https://www.handlova.sk/data/page/handlova.sk/14480/program-rozvoja-mesta-handlova-2022-2030.pdf)

| ID | PDF (tlač) | Verdikt | Zistenie |
|---|---:|---|---|
| DEM01 | 6 (5) | Rozporné | V tej istej tabuľke 16 007 osôb a 8 555 ha dávajú 187,11 os./km². Zapísaná hustota je 188,22. Rozdiel sa týka vnútornej aritmetiky a vyžaduje potvrdenie referenčného menovateľa. |
| DEM02 | 14 (13) | Potvrdená zhoda celku | Súčet tabuľky národností 16 199 numericky sedí na celok SODB k 1. 1. 2021 v Lexikóne IV, CSV záznam 2498, stĺpec 10. Zhoda sa vzťahuje na celok. |
| DEM03 | 10 (9) | Neporovnateľné | PRM uvádza 16 007 k 31.12.2021. Mestský register uvádza 16 342 k 1.1.2022 a používa iný zdroj. Chýba dobový výrez ŠÚ SR rovnakej definície a referencie. |
| DEM04 | 12 (11) | Nedostatok dôkazu | Graf 5 uvádza podiely 13,48 / 67,08 / 19,44 %. SODB z 1.1.2021 dáva 13,20 / 67,69 / 19,11 %. Graf neuvádza porovnateľný referenčný deň a menovateľ. |
| DEM05 | 11 (10) | Hypotéza | Odchod za prácou a vzdelaním je možné vysvetlenie. Migračné súčty neposkytujú motívy. |
| SW01 | 81 (80) | SWOT úsudok | Plán obnovy je príležitosť aj hrozba. Pri oboch zápisoch treba opísať mechanizmus a podmienky. |
| SW02 | 80 (79) | Nedostatok dôkazu | Absencia koncepcie bývania je tvrdenie SWOT. Chýba overený datovaný inventár bytových politík, ktorý by ho rozhodol. |
| CL01 | 55 (54) | Cieľ | Spokojnosť obyvateľov je cieľ 1. Prehľad cieľov neobsahuje východiskové meranie, cieľovú hodnotu ani metódu. |
| CL02 | 61 (60) | Cieľ | Ekonomický cieľ reaguje na koniec banskej činnosti. Vybraný ukazovateľ areálu sleduje projektový výstup. Doplniť sledovanie pracovných miest. |
| CL03 | 63 (62) | Cieľ | Modernizácia a atraktivita sa spájajú s obslužnosťou. Pri vybranej rekonštrukcii ciest sa meria rozsah práce. Doplniť prístupnosť a bezpečnosť. |
| ME01 | 67 (66), 102 (101) | Potvrdený plán | Opatrenie 1.1.1 má pre nové zariadenia sociálnych služieb východisko 0 a cieľ 3. Kapacita a dostupnosť vyžadujú doplňujúce ukazovatele. |
| ME02 | 71 (70), 105 (104) | Potvrdený plán | Opatrenie 2.1.1 má pre revitalizovaný banský areál východisko 0 a cieľ 1. Akčný plán uvádza potenciálne zdroje, gestora a horizont. |
| ME03 | 72 (71), 107 (106) | Potvrdený plán | Opatrenie 3.1.1 má pre rekonštrukciu miestnych ciest východisko 0 a cieľ 10 km. Akčný plán uvádza vlastné zdroje a horizont 2022–2030. |
| ME04 | 72 (71) | Potvrdený zápis | Ukazovateľ dĺžky cyklotrasy Handlová – Prievidza používa jednotku „počet“ a cieľ 20. Jednotka vyžaduje opravu alebo potvrdenie. |
| FIN01 | 77 (76) | Potvrdený rámec | Finančná časť uvádza potenciálne zdroje. Sumu, záväzné krytie a čerpanie z tejto časti nevieme určiť. |
| MON01 | 77 (76) | Potvrdený plán | Dokument predpokladá ročné zverejnenie hodnotenia. Hodnotenia aktuálneho PRM sa v preverenom inventári nedoložili. |
| TIME01 | 41 (40) | Zastaraný podklad | Kalendár na rok 2022 má historickú hodnotu. Na plánovanie po audite treba aktuálny kalendár. |

**Opatrenia a finančné zabezpečenie.** Matica má tri opatrenia, po jednom na strategický cieľ. Všetky tri majú deklarovaný zdroj, gestora a spoločný horizont 2022–2030. Ani jeden z auditovaných riadkov neurčuje sumu, stav pridelenia zdroja, evidenciu skutočnosti alebo konkrétny ročný míľnik. Pri 1.1.1 ide o sociálne oddelenie. Pri 2.1.1 o vedenie mesta, mestské projekty a odbor výstavby a ďalších územných agend. Pri 3.1.1 o vedenie mesta a odbor výstavby a ďalších územných agend. Rozpočet, záväzok, platba a čerpanie ostávajú samostatné ukazovatele s neznámou hodnotou pre túto vzorku.

**Druhé manuálne čítanie.** Kontroloval som čísla, tlačenú stranu a umiestnenie buniek na vykreslených originálnych stranách PDF. Prešiel som DEM01 (6), DEM02 (14), CL01 (55), SW01 (81), FIN01 a MON01 (77), ME01 (67 a 102), ME02 (71 a 105), ME03 (72 a 107) aj ME04 (72). Pri tabuľkách najmä na stranách 67, 71, 72 a 102 textový extraktor zachytil nadpis bez buniek. Tieto selektory majú metódu `visual`. Kontrola potvrdila nesúlad jednotky cyklotrasy. OCR som nepoužil. Druhé čítanie vykonal ten istý hodnotiteľ, nezávislá odborná recenzia ostáva otvorená.

**Demografický kontext.** Príkaz kontroluje SHA-256, schému, analytický odtlačok a územnú identitu pripnutého výstupu 1C a fázy 2. Scenáre 13 467 / 13 285 / 12 837 osôb k 1. 1. 2040 slúžia na skúšanie odolnosti plánov pri predpoklade stálych hraníc. Dva validačné dátumy majú obmedzenú výpovednú hodnotu a vekové projekcie chýbajú. Scenáre nevstupujú do verdiktov o minulých tvrdeniach ani do odhadu počtu žiakov, seniorov alebo kapacít. [Fáza 2](PHASE_2_PROJECTION.md)

## Priority pre mesto

1. **Vysoká · ročné vykazovanie a verzie (MON01, FIN01).** Zverejniť jeden register verzií PRM, dodatkov a ročných vyhodnotení. K prioritnému projektu doplniť míľnik, gestora, stav, doklad rozpočtového krytia a dátum aktualizácie.
2. **Vysoká · meranie výsledku (CL01, ME01, ME04).** Navrhnúť rovnakú otázku pre opakovaný prieskum spokojnosti a zverejniť menovateľ. Pre služby doplniť kapacitu, využitie a čakaciu dobu. Potvrdiť veličinu, jednotku a cieľ cyklotrasy.
3. **Stredná · overiteľná demografia (DEM01–DEM05, SW01–SW02).** Zjednotiť zdrojové poznámky, uviesť referenčný deň a revíziu. Prepočítať hustotu. Pri SWOT doplniť dátum kontroly, podmienku a konkrétny dôkaz.
4. **Stredná · merateľné míľniky (CL02–CL03, ME02–ME03).** Rozdeliť horizont 2022–2030 na ročné ciele. Pri areáli sledovať obsadenosť a pracovné miesta. Pri cestách zverejniť výkaz úsekov a pravidlá ich sčítania.

## D · Reprodukcia a overenie

V izolovanom Python 3.12 nainštaluj projekt cez `python -m pip install .`. Pre regresiu použi aj existujúce piny `dev`, `audit` a `spatial`. Do samostatného mestského adresára WORK ulož pôvodné súbory pod názvami `sources.*.file` a podľa pinov v [konfigurácii](handlova-strategy-audit.json). `observations.json` a `projection.json` získaj z pripnutého lokálneho výstupu, prípadne z doloženého replay fázy 2. Meniace sa HTML môže vrátiť odlišné bajty. Také vydanie vyžaduje novú kontrolu selektorov a schválenie pinov.

```sh
for output in replay-a replay-b
do
  municipal-framework audit-strategy-sk --country SK --code 513997 \
    --config docs/sk/handlova-strategy-audit.json --inputs "${WORK:?}" \
    --out "$WORK/$output" || test "$?" = 5 || exit 1
done
diff -r "$WORK/replay-a" "$WORK/replay-b"
```

[Schéma konfigurácie](../../src/municipal_framework/schemas/sk-strategy-audit-input.schema.json) definuje `sk-strategy-audit-input/1.0.0`. Výsledok `sk-strategy-audit/1.0.0` obsahuje maticu tvrdení a opatrení, inventár, Markdown a manifest. Metóda `reviewed-page-selectors/1.0.1` overuje strany, textové kotvy a doloženú identitu obce. Vizuálny selektor odkazuje na pripnutú stranu a ručne overenú bunku. Kód 5 znamená ohraničený audit `partial`, 6 neplatný vstup, 7 chýbajúci alebo nedostupný povinný vstup a 2 chybu syntaxe. Chýbajúce voliteľné dôkazy vedú k neovereným zisteniam. Fingerprint zahŕňa konfiguráciu, inventár vrátane hashov a dostupnosti, kontrakt a verziu metódy. Zápis hotových súborov používa atómové premenovanie adresára.

Checkpoint A `008d52e` obsahuje prvých deväť záznamov. B `3321ac3` zaviedol samostatný offline modul. C `9c423bb` zachytáva 17 záznamov, správu o schválení a testy. Audit využíva existujúce čisté funkcie kontroly schémy a pinov, výstupu CSV a atómového zápisu. Česká logika extrakcie a hodnotenia ostala v pôvodnom príkaze.

### Pôvodný audit z 18. 12. 2026

Nasledujúce odtlačky a výsledky sa vzťahujú na metódu `reviewed-page-selectors/1.0.0` pred opravou slovných záverov.

| Výstup | SHA-256 |
| --- | --- |
| analytický odtlačok | `509f4dbb6362660b9b5a7b9ebcab05c3590b21e06cb67d366b043826b1e120dc` |
| audit.json | `8f9135a2157f2f6e2e180fbab4537a5130cc00482cfdfd42c463a2dff48e4e57` |
| audit.md | `8efcf68fa53de1b5e3a6b9797fbc94b7119f5f98f4a9f6a0a910a47c00914cb3` |
| claims.csv | `85da929f143074c81e8c2c88e7982ddbd66fa079ad75854289ab45c00dcd6177` |
| measures.json | `b390ce98c510cb61d4bfdda381bef2f625a36ba960484ba1470e64ef6e64cf82` |
| measures.csv | `f97e794e9df721fbf0f916adc4f02d50ae7057e0f64d968db0c11b4f6ffdd7ef` |
| evidence.json | `fdd79e0915a14c7a175b939888c3b2d3908efb86928618adc397fc4ad92eeefa` |
| manifest.json | `a264b9df52df931a39415229f66dfa7d9e5813c8a2d90a68bc3f8af1d0773208` |

| Overenie v Python 3.12.14 | Kód | Výsledok |
| --- | ---: | --- |
| `python -m pip install .` | 0 | Inštalácia wheelu do izolovaného prostredia za 3,893 s |
| `python -m ruff check .` | 0 | Bez nálezov |
| Hlavný CLI a `audit-strategy-sk --help` | 0, 0 | Obe nápovedy dostupné |
| Dva reálne offline behy | 5, 5 | 17 záznamov, tri opatrenia, 0,701 a 0,710 s |
| `diff -r` dvoch výstupov | 0 | Sedem súborov bajtovo zhodných, SHA-256 inventára overené |
| `python -m pytest -q tests/test_sk_strategy.py` | 0 | 8 prešlo za 1,23 s. Syntetické vstupy, zablokovaná sieť |
| `python -m pytest` | 0 | 342 prešlo za 121,78 s, vrátane baseline 334 |

## Oprava slovných záverov v PR #6

Metóda `reviewed-page-selectors/1.0.1` vytvára aktuálny text `finding` podľa
verdiktu a dostupných dôkazov. Pôvodný text zo vstupného poľa `finding` sa
uchová samostatne ako `manual_finding` v `audit.json` a `claims.csv`.
Markdown označuje tvrdenie dokumentu a aktuálny záver a odkazuje na ručné
zistenia v oboch štruktúrovaných výstupoch. Verzie vstupného aj výstupného
kontraktu zostávajú 1.0.0. Zmena metódy vstupuje do odtlačku, takže nový
výstup má vlastný adresár aj pri rovnakých vstupoch.

| Záznam | Kontrola slovného záveru |
| --- | --- |
| DEM02 | Chýbajúce alebo vyradené pozorovanie vedie k `insufficient_evidence`. Pri porovnateľných údajoch sa uvedie zhoda alebo rozpor spolu s oboma hodnotami. |
| DEM03 | Odlišný dátum vedie k `not_comparable` s referenciami oboch hodnôt. Pri chýbajúcom pozorovaní sa uvedie medzera v dôkazoch. |
| DEM04 | Metóda `unverified` zachováva `insufficient_evidence`. Pôvodné porovnanie s podielmi SODB patrí do ručného zistenia. |

Osem nových regresných prípadov používa definície DEM02–DEM04 z pilotnej
konfigurácie, syntetické PDF a simulované pozorovania alebo chýbajúci vstup.
Kontroly prechádzajú cez CLI a čítajú všetky tri formáty. Existujúci test
overuje bajtovú zhodu dvoch offline behov. Pôvodná vzorka 17 záznamov
a jej historické odtlačky zostávajú výsledkom pôvodného auditu.

Po oprave v nainštalovanom balíku na Python 3.12.14 prešiel Ruff, cielené
testy `tests/test_sk_strategy.py` (16/16 za 0,33 s) aj úplná regresia
(350/350 za 128,48 s vrátane baseline 342). Všetky tri príkazy vrátili kód 0.

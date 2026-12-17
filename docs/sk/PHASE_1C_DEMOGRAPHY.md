# Fáza 1C · demografické údaje a kontroly

## Checkpoint A · získané originály

Vetva `phase-1c-sk-demography` vychádza z `1794f6d5be883be6b30bc454579d2427ec6a62fd3853387370d70866e4f0e79e`. Originály mestských stránok, školského dokumentu a komunitného plánu vrátili HTTP 200. Boli uložené mimo Git a pripnuté 17. 12. 2026 okolo 15:14 UTC. Lexikón IV vrátil HTTP 206 pre `Range: bytes=0-900000`, CP1250/CSV. Z pôvodných buniek sú doložené mestské stavy 2021–2026, tabuľky tokov za 2023/2025 a obecný riadok SODB 2021. Oprávnenie na redistribúciu originálov zostáva otvorené.

| Originál | SHA-256 |
| --- | --- |
| [Ročné stavy](https://www.handlova.sk/fakty) | `61ad2594393494f8632a2062717e798f78183c68c8d6bdc1f921ac940527ff80` |
| [Bilancia 2023](https://www.handlova.sk/novinka/76616/viete-kolko-ma-handlova-obyvatelov) | `69ac38bbd64980e10607d9d9eb2fe9736918bc7c73b632617270591acc5bcecc` |
| [Bilancia 2025](https://www.handlova.sk/novinka/126280/pocet-obyvatelov-z-roka-na-rok-klesa) | `dfd3139c90653bbf9924a927477051ff1b64873c1d85702f3b86f06a90cd3446` |
| [Školský dokument](https://www.handlova.sk/data/news_files/handlova.sk/127571/koncepcia-rozvoja-skolstva_mesta_handlova-1.pdf) | `6b549aa9e9cc5fda99b33ff799886c058b76631fb2a95e734d8fc652c8d3b6e5` |
| [Komunitný plán](https://www.handlova.sk/data/page/handlova.sk/6416/kpss_2023_2030.pdf) | `a2d3d9b5e4b41d15540e3882b9517265110620a75f12cd7d9a82840dadbc22cd` |
| [Lexikón IV](https://www.scitanie.sk/storage/app/media/dokumenty/SLO2021IV.csv) | `47de42cc55fab4cc7f1d4bac8a6388b7d9fa295c3ed5b412f84516a7e38e4993` |

## Checkpoint B · mestské stavy a bilancie

Import načítal **18 buniek** zo šiestich januárových stavov webovej série (päť požadovaných rokov a doplnkový stav 1.1.2026). Kontrola mužov, žien a celku prešla pri každom z nich. Ročné správy pridali 12 stavových buniek a 24 tokových buniek. Počty sú z celej obce, bez odhadovania hodnôt častí. Vstupy k 1.1.2021 a 1.1.2022 na stránke „Základné fakty“ evidujú zverejnený počet obyvateľov. Výslovný režim trvalého pobytu v doložených ročných správach sa spätne nerozširuje na všetky roky.

| Kalendárny rok | Otvorenie | Narodení | Zomretí | Prisťahovaní | Odsťahovaní | Prirodzená zmena | Čistá migrácia | Celková zmena | Uzavretie | Rezíduum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2023 | 16 109 | 93 | 228 | 191 | 253 | −135 | −62 | **−197** | 15 912 | 0 |
| 2025 | 15 760 | 79 | 201 | 197 | 240 | −122 | −43 | **−165** | 15 595 | 0 |

Bilancie použili výhradne príslušnú tabuľku ročnej správy (tabuľka 1, riadky 1–6, stĺpce 2–4). Rezíduum je nulové aj samostatne pre mužov a ženy v oboch rokoch. Explicitná korekcia v zdroji chýba, pole `correction` preto ostáva null a vykázané rezíduum je neupravené. Verejná vzťahová kontrola zdrojových buniek nedokladá historickú nemennosť hraníc. [Ročná správa 2023](https://www.handlova.sk/novinka/76616/viete-kolko-ma-handlova-obyvatelov) · [Ročná správa 2025](https://www.handlova.sk/novinka/126280/pocet-obyvatelov-z-roka-na-rok-klesa)

Komunitný plán pridáva **48 tokových buniek** za 2021–2024 a 12 stavových buniek vo svojej sérii. Použité sú tabuľky 2, 4, 5, 6 a 7 na stranách PDF 15, 18, 19, 21 a 22. Bilancie tejto série pre 2021–2023 sú `incompatible`, pretože zdroj nepotvrdzuje zhodný bilančný základ stavov a tokov a vyskytujú sa konflikty vydaní. V hlavnej sérii ostávajú roky 2021, 2022 a 2024 `unavailable`. Toky v školskom dokumente (PDF strana 9, tabuľka 1) neboli mapované na kalendárny rok, lebo nadpis „K 1. januáru“ nerozhoduje o intervale tokov. [Komunitný plán](https://www.handlova.sk/data/page/handlova.sk/6416/kpss_2023_2030.pdf) · [Školský dokument](https://www.handlova.sk/data/news_files/handlova.sk/127571/koncepcia-rozvoja-skolstva_mesta_handlova-1.pdf#page=9)

| Konflikt | Doklad a spracovanie |
| --- | --- |
| 8 076 oproti 8 073 mužom k 1.1.2024 | V ročnej správe 2023 text „počet Handlovčanov mužov klesol na 8 076“ oproti bunke tabuľky 1/6/2. Na kontrolu bilancie sa použila ucelená tabuľka, ktorú pri uzavretí potvrdzuje webová séria. Text ostáva v samostatnej sérii s rozdielom +3. [Správa](https://www.handlova.sk/novinka/76616/viete-kolko-ma-handlova-obyvatelov) |
| 15 978 oproti 15 912 k 1.1.2024 | Školský dokument, PDF 9, tabuľka 1, riadok „Počet obyvateľov“, oproti januárovej webovej tabuľke. Rozdiel +66, bez automatického výberu revízie. [Školský dokument](https://www.handlova.sk/data/news_files/handlova.sk/127571/koncepcia-rozvoja-skolstva_mesta_handlova-1.pdf#page=9) |
| Komunitný plán oproti webu a správe | Stav 2022 je nižší o 207, stav 2024 o 152. Toky 2023 oproti ročnej správe sa líšia o −27 narodení, −67 úmrtí, +6 príchodov a −62 odchodov. Rozdiely majú vlastné kontrolné riadky, zdroje sa pri bilancii nekombinujú. [Komunitný plán](https://www.handlova.sk/data/page/handlova.sk/6416/kpss_2023_2030.pdf) |
| Mesto oproti SODB k 1.1.2021 | 16 532 oproti 16 199, rozdiel **333**. Otázka metodiky/revízie, bez vyvodzovania migrácie. Mestská citácia SODB 16 199 na PDF strane 14, tabuľka 1, sa zhoduje s lexikónom. Ide o rovnaké sčítanie. [Mesto](https://www.handlova.sk/fakty) · [SODB](https://www.scitanie.sk/statisticky-lexikon-obci) |

## Checkpoint C · vek a SODB

Lexikón IV, fyzický riadok 2498 (PČ 2496), doložil `obec` `513997` v okrese `307` a kraji `3`. Stĺpce 5 a 6 sú prázdne, takže ide o obecný celok. Výslovná typovaná väzba na ZBGIS z fázy 1A používa číselné polia 28–33 a názvovú hierarchiu len ako sprievodný dôkaz. Pre mestské stránky je v manifeste navyše datovaná identifikácia celomestského rozsahu a pôvodu tabuľky. Kontinuita historických hraníc je `unverified`. Priamo uvedené "Kód časti obce" `406338` (Morovno) a `406867` (Nová Lehota) na PČ 2507 a 2509 dokladajú iba typovaný snapshot Lexikónu 2021. Import údaje častí nečítal a kontrakt fázy 1A ostáva zachovaný. Kód `506311` nepatrí do tejto väzby. [Lexikón IV](https://www.scitanie.sk/statisticky-lexikon-obci)

SODB k **1.1.2021**, trvalý pobyt, celok 16 199 (7 984 mužov, 8 215 žien) z polí 10–12. Polia 13–15 obsahujú tri neprekrývajúce sa triedy dosiahnutého veku. Horná hranica poslednej triedy je otvorená. Súčet sedí na rovnaký obecný cenzový menovateľ.

| Dosiahnutý vek | Osoby | Podiel z 16 199 |
| --- | ---: | ---: |
| 0–14 | 2 138 | 13,20 % |
| 15–64 | 10 965 | 67,69 % |
| 65+ | 3 096 | 19,11 % |

Rozpis po jednotlivých rokoch veku a vekové skupiny podľa pohlavia nie sú v tomto výreze. Školská tabuľka 2 na PDF strane 10 obsahuje 20 buniek za 2021–2025. Ostali v karanténe s dôvodom `school_age_inclusivity_unproven` a bez spotrebiteľskej hodnoty. Zdroj neuvádza jednoznačnú inkluzivitu a pokrýva len detské triedy. [Školský dokument](https://www.handlova.sk/data/news_files/handlova.sk/127571/koncepcia-rozvoja-skolstva_mesta_handlova-1.pdf#page=10)

Katalógové SK-03/SK-04 zostávajú otvorené pre štátne ročné bilancie a podrobné veky. Overenie oficiálneho katalógu v prehliadači vypršalo pri navigácii a kontrole dostupnosti. `om7005rr` je naďalej kandidát z rešerše. V tejto fáze sa nezískali ďalšie kódy, rozmery alebo primárne výrezy STATdata a blokované API požiadavky z 1B sa neopakovali. Priamy SODB webový odkaz vrátil HTTP 200 HTML so stránkovou šablónou bez požadovanej overiteľnej bunky. Pripnutý lexikón je priamym oficiálnym vstupom. [SK-03/SK-04](DATA_SOURCE_MATRIX.md) · [Rešerš](SOURCE_RESEARCH_2026-12-17.md)

## Kontrakty a použitie

Príkaz `import-demography` používa nový `demography-input/1.0.0` a `observation/2.0.0`. Čítačka fázy 1B, `population-input/1.0.0` a `observation/1.0.0`, zostáva samostatná s pôvodnou validáciou vydavateľa ŠÚ SR. Nové série explicitne uvádzajú `source_kind`, vydavateľa a definíciu. Mestská publikácia, štátna bilancia a cenzus sa neprepájajú bez dôkazov.

- JSON manifest viaže dokumenty na pôvodný SHA-256, URL, vydavateľa, MIME, encoding, dátum a práva. Ku každému zdroju obsahuje selektory pre kontrolu územného rozsahu. K záznamu priradí overiteľný selektor bunky HTML/CSV alebo riadka PDF, očakávaný originálny symbol a územný dôkaz. PDF text sa číta cez pripnutý `pypdf`. Rozdiel oproti transkripcii alebo SHA-256 ukončí import s chybou. Surové dokumenty a manifest s reálnym výrezom zostávajú v mestskom pracovnom priestore.
- Januárový stav je okamih, toky majú interval `[1.1., 1.1. ďalšieho roka)`. Primárne počty sú nezáporné celé osoby. Korekcia sa prijíma len s výslovným selektorom dôkazu, znamienko patrí korekciám a odvodeným saldám. Bilancia porovnáva rovnakú obec, dokument, sériu, definíciu, obdobie, revíziu a pohlavie. Metodický zlom bráni porovnaniu.
- Neoveriteľná identita, neznámy symbol a nejasná veková hranica sa izolujú. Vek má dolnú a hornú inkluzívnu hranicu v dokončených rokoch, prípadne otvorenú hornú triedu. Podiel vznikne len pri úplnom neprekrývajúcom sa pokrytí, rovnakom dni, zdroji, definícii a pohlaví a zhodnom celku.
- `observations.json` a `observations.csv` obsahujú normalizované dáta a karanténu. `checks.json` a `checks.csv` evidujú saldá, vekové kontroly, súčty pohlaví a rozdiely medzi sériami. `execution.json` obsahuje lokálne cesty a časy. Stabilný analytický adresár sa zverejní atómovo. Offline príkaz neotvára sieť.

Do adresára `objects/` ulož originály pod ich SHA-256 názvami. `manifest.json` zostav podľa [vstupnej schémy](../../src/municipal_framework/schemas/demography-input.schema.json) s oddelenými sériami a selektormi uvedenými vyššie. Selektory používajú číslovanie od jednotky. Lokálny auditný manifest bol zostavený z pripnutých originálov a jeho SHA-256 je `aa5a2188fcde118aaba53cd2abc720793d0e87e56c3b29f4a18488ead6322f7a`. Použitý stav 1A ZBGIS má manifest SHA-256 `07d2e33a123bd93ca6bc33564c09e6edab1e836530e2e739e73d9ce909945d27`. Pripravená kópia je v pracovnom priestore auditu mimo Git.

```sh
python -m pip install .
municipal-framework import-demography --help
manifest_pin=$(sha256sum manifest.json | cut -d' ' -f1)
territory_pin=$(sha256sum territory/manifest.json | cut -d' ' -f1)
municipal-framework import-demography --country SK --code 513997 --registry ZBGIS \
  --manifest manifest.json --manifest-sha256 "$manifest_pin" --originals objects \
  --territory-snapshot territory --territory-sha256 "$territory_pin" \
  --retrieval-log retrieval.json --offline --out out
```

| Návratový kód | Stav |
| --- | --- |
| 0 | Platný import a kontroly bez otvorených položiek |
| 2 | Chyba syntaxe CLI |
| 5 | `partial`, medzery, rozdiely, karanténa alebo syntetický vstup |
| 6 | Neplatný kontrakt, zdroj, selektor, mapovanie alebo hash |
| 7 | Chýbajúci alebo nedostupný lokálny vstup |

## Checkpoint D · offline opakovanie a regresia

Dva samostatné reálne offline behy nad kópiami pripnutých dokumentov skončili kódom 5 s odtlačkom `5677e1691543321700517f2ec7f8c45c5da2e5b9cb1a71fa47720ad8681e5c33`. Zhodovali sa všetky štyri analytické súbory. Výstup má 143 buniek, z toho 123 pozorovaných (48 stavových, 72 tokových, tri vekové) a 20 izolovaných školských vekových buniek. V počtoch sú samostatné série a opakované merania. Nejde o 48 nezávislých stavových pozorovaní. Porovnanie pohlaví prešlo v 39 zhodných skupinách. Žiadne syntetické dáta sa v pilotnom výstupe nenachádzajú.

| Súbor | SHA-256 |
| --- | --- |
| observations.json | `062078179754caf3e3e5179a785d8d3863c37b8d78bc26cbc108218e705a29db` |
| observations.csv | `a1d06040648336270229f5dabca3aa8cf62040ce279f4d2660ee3577ca50344e` |
| checks.json | `7a48a7bb40156ca6b23ea988643eb001d5e37e953d5b9bee923b39be26edeb67` |
| checks.csv | `cbe61ec3df897fc4256df9ce9c3480a2cbd8cec46a246e4abdf2a9e3daf5d043` |

| Kontrola | Výsledok |
| --- | --- |
| `python -m pip install .`, Python 3.12.14, pip 25.0.1 | 0, samostatný wheel v `.venv` |
| `python -m ruff check .` | 0 |
| `municipal-framework --help` a `municipal-framework import-demography --help` | 0 pre oba príkazy. |
| Pilotný smoke a chýbajúci lokálny manifest | Kód 5 s reálnym výstupom. Kód 7 pre chýbajúci manifest, bez vytvorenia výsledku. |
| `python -m pytest -q tests/test_sk_demography.py` | 0, 13 prešlo za 16,82 s. Výslovne syntetický CLI výrez obsahoval jednu stavovú bunku, žiadny reálny údaj. |
| `python -m pytest` v nainštalovanom balíku | 0. Prešlo 330 testov, 0 zlyhalo, 0 preskočených. Trvanie 1 259,43 s (20 min 59 s). |

Prvý cielený beh odhalil tri neúplné syntetické fixture. Upravili sa identifikátory a oddelenie kópie krížového mapovania. Nad nainštalovaným balíkom sa od začiatku spustil nový úplný beh s opravenými testami.

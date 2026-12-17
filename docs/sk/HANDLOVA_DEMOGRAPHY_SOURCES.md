# Handlová — doplňujúca rešerš reálnych demografických údajov

Kontrola verejne publikovaných údajov 17.12.2026. Územie: mesto Handlová v okrese Prievidza, obec 513997 podľa fázy 1A. Záznam je manuálne čítaná evidencia zdrojov a kontrolné hodnoty, nie hotový pripnutý import ani úplné potvrdenie historickej územnej kontinuity. Originálne bajty, SHA-256 a práva konkrétnej distribúcie musí pred produkčným importom doložiť implementátor. Zdrojové čísla sa nesmú automaticky zlúčiť medzi definíciami.

## A. Mestská evidencia – ročné stavy

Mesto Handlová, [Základné fakty](https://www.handlova.sk/fakty), stránka upravená 2.3.2026, tabuľka počtu obyvateľov. Údaje k 1. januáru; pre 2023–2026 evidovaný trvalý pobyt explicitne doložený tiež mestskými správami B a C. Ide o mestský administratívny zdroj, nie STATdata.

| Dátum | Muži | Ženy | Celkom |
|---|---:|---:|---:|
| 2021-01-01 | 8370 | 8162 | 16532 |
| 2022-01-01 | 8266 | 8076 | 16342 |
| 2023-01-01 | 8159 | 7950 | 16109 |
| 2024-01-01 | 8073 | 7839 | 15912 |
| 2025-01-01 | 7988 | 7772 | 15760 |
| 2026-01-01 | 7892 | 7703 | 15595 |

Všetkých šesť súčtov pohlaví sedí. Zmena 2021-01-01 → 2026-01-01 = -937 (-5,67 %). Stránka uvádza aj staršie hodnoty do 2007, chýba 2016; nevypĺňať interpoláciou. Všetky hodnoty sú za celé mesto, nie za časti. Zatiaľ 5/5 rokov 2021–2025 vizuálne doložených mestom, **0/5 oficiálne importovaných STATdata rokov**, tieto dva stavy nesplývajú.

## B. Rok 2023 – ročná bilancia mesta

Mestský úrad, [správa z 16.1.2024](https://www.handlova.sk/novinka/76616/viete-kolko-ma-handlova-obyvatelov), tabuľka. Narodení 93, zomretí 228, prisťahovaní 191, odsťahovaní 253. Prirodzená zmena -135, migrácia -62, spolu -197. Otvorenie 16109, uzavretie 15912, rezíduum 0. Tabuľka uvádza 8073 mužov na konci, sprievodný text omylom 8076; evidovať konflikt a selektor, nie bez stopy opraviť.

## C. Rok 2025 – ročná bilancia mesta

Mesto, [správa z 15.1.2026](https://www.handlova.sk/novinka/126280/pocet-obyvatelov-z-roka-na-rok-klesa), tabuľka.

| Ukazovateľ | Muži | Ženy | Spolu |
|---|---:|---:|---:|
| Stav 2025-01-01 | 7988 | 7772 | 15760 |
| Narodení | 44 | 35 | 79 |
| Zomretí | 111 | 90 | 201 |
| Prisťahovaní | 88 | 109 | 197 |
| Odsťahovaní | 117 | 123 | 240 |
| Stav 2026-01-01 | 7892 | 7703 | 15595 |

Prirodzená zmena -122, migrácia -43, spolu -165. Rezíduum celkom aj podľa pohlavia = 0. Ide o explicitný kalendárny rok 2025, nie stav 1.1.2025.

## D. Ďalšie oficiálne zdroje a konflikty (1C)

- [Koncepcia rozvoja školstva mesta Handlová](https://www.handlova.sk/data/news_files/handlova.sk/127571/koncepcia-rozvoja-skolstva_mesta_handlova-1.pdf#page=9), kap. 2.1, tabuľka 1 (tlačená s. 8), a nasledujúca tabuľka vekových skupín. Mesto uvádza evidenciu MsÚ. Pozor: stav 1.1.2024 = 15978, zatiaľ čo A a B = 15912 (rozdiel 66). Časové označenie stĺpcov tokov treba overiť (nie sú automaticky kalendárne roky podľa označenia zásoby). Vekové skupiny 0–3, 3–6, 6–15 atď. vyžadujú explicitnú metodiku hraníc; nepredpokladať úplnosť ani neprekrývanie. [Staršia verzia](https://www.handlova.sk/data/news_files/handlova.sk/126062/koncepcia-rozvoja-skolstva_09_01_2026.pdf#page=8) má rovnaký konflikt. Overiť schválené vydanie a prípadnú revíziu.
- [Komunitný plán sociálnych služieb 2023–2030](https://www.handlova.sk/novinka/121717/komunitny-plan-socialnych-sluzieb-2023-2030), schválený 30.10.2025 uznesením 919, [PDF](https://www.handlova.sk/data/page/handlova.sk/6416/kpss_2023_2030.pdf). Vhodný na vek, starnutie a potreby, cielené overenie tabuliek a strán je úloha 1C; návrh nezamieňať za schválenú verziu.
- ŠÚ SR SODB 2021, [oficiálna tabuľka Handlová podľa národnosti](https://www.scitanie.sk/obyvatelia/zakladne-vysledky/struktura-obyvatelstva-podla-narodnosti/OB/SK0227513997/OB). Celkový počet s trvalým pobytom k 1.1.2021 = 16199, kód územia v URL SK0227513997; oproti A je rozdiel 333 osôb. Samostatný cenzový snapshot, nie dôkaz totožnosti ročnej bilancie. V 1C vyhľadať oficiálne tabuľky veku/pohlavia a lexikón s doloženým typom územia; nerozširovať na citlivé demografické údaje bez potreby.
- Sekundárne portály [SUMDATA](https://sumdata.sk/statistika/pocet-obyvatelov-mesta-handlova/) a [regi.sk](https://www.regi.sk/handlova/statistiky?udaje=obyvatelia) uvádzajú rad pripisovaný ŠÚ SR, vrátane 15289 ku koncu 2025. Iba navigačný podklad a kandidát na porovnanie; primárny výrez STATdata chýba. Neimportovať ako oficiálne overené a nepoužívať na nahradenie mestskej evidencie. Pri získaní štátneho radu osobitne preveriť zlom po SODB 2021.

## E. Stav

Vizuálne zistené primárne publikované počty a dve úplné bilancie rozširujú pilot. Nie je to vykonaný produkčný import, ani nezávislé overenie mestských údajov voči ŠÚ SR. Existujúci parser 1B viaže vydavateľa na ŠÚ SR; rozšírenie o explicitný mestský zdroj s dôkazmi, bez falošného vydavateľa a bez oslabenia validácie, je úlohou 1C.

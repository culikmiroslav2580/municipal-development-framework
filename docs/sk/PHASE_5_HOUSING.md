# Handlová · bývanie a priestorové dáta

19. 12. 2026 · pracovná vetva phase-5-sk-housing z main f240295d.
Rozsah podľa fázy 5 v [pláne](ROADMAP.md). Dátový stav PARTIAL.
Výsledky nie sú odhadom stavebnej kapacity ani odporúčaním na výstavbu.

## Bývanie

ŠÚ SR, [lexikón SODB 2021](https://www.scitanie.sk/statisticky-lexikon-obci),
časť II, PČ 62, mesto 513997, stĺpce CSV 5, 8, 11, 14, 17, 20 od 1.
V jednotlivých sčítaniach uvádza riadok tieto počty bytov.

| Rok | 1970 | 1980 | 1991 | 2001 | 2011 | 2021 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Byty | 4 648 | 5 366 | 5 947 | 6 185 | 6 307 | 6 032 |

Časť IV nezávisle v rámci tej istej publikácie uvádza rovnakých 6 032
trvalo obývaných bytov. [Územné kontroly](PHASE_5_HOUSING_PILOT.md)
overujú aj domy a domácnosti. Podľa [metodiky](https://www.scitanie.sk/storage/app/media/dokumenty/SLO2021I-V.pdf)
pri stĺpcoch 14–17 a 20 vyžaduje obývanosť aspoň jednu osobu s trvalým
pobytom. Cenzové domácnosti používajú súčasný pobyt a v byte ich môže byť
viac. Neodvodzujeme neobsadenosť ani deficit. Definície a územná kontinuita
medzi staršími sčítaniami nie sú potvrdené. Rozdiel −275 od 2011 do 2021
nevyjadruje počet zaniknutých bytov.

[STATdata st2001rs](https://statdata.statistics.sk/public/ui/dc/domov/data-view/view/st2001rs?lang=sk)
neposkytla cez verejné API prístup k metadátam, obecný rozsah zostáva
nepotvrdený. Ročná výstavba je null. Okresné hodnoty nepoužívame.
Rozšírenie --flow súbor.json --flow-sha256 HASH prijme samostatný doplnok
so zdrojom source (HTTPS) a poľom rows. Každý riadok má municipality
"513997", year (1970–2025), completed_flats (nezáporné celé číslo alebo
null) a selector (riadok alebo bunka). Duplicitné roky sú zakázané.
Doplnok má stav user_supplied. Rok 2025 vyžaduje preskúmanie možného
zlomu od tretieho štvrťroka. Pred porovnaním overiť definíciu dokončenia,
územie, vydanie a metodiku. Program série automaticky nespája.

## Podmienená potreba bývania

Pre každý rok 2026–2040 a tri populačné scenáre z [fázy 2](PHASE_2_PROJECTION.md)
používame tri ilustračné predpoklady počtu osôb na obývaný byt.
Počet bytov je podiel zaokrúhlený nahor. Predpoklady nie sú odhadom
budúcej veľkosti domácnosti. Chýba samostatný model kolektívneho bývania,
rezervy, migrácie domácností a budúcej použiteľnej ponuky.

| Úbytok do 2040 | Osoby | 2 osoby/byt | 2,5 osoby/byt | 3 osoby/byt |
| --- | ---: | ---: | ---: | ---: |
| Nižší | 13 467 | 6 734 | 5 387 | 4 489 |
| Referenčný | 13 285 | 6 643 | 5 314 | 4 429 |
| Vyšší | 12 837 | 6 419 | 5 135 | 4 279 |

## Územný audit

GKÚ/ÚGKK SR, [ZBGIS WFS](https://www.gku.sk/geoportal/sluzby/mapove-sluzby/wfs/wfs-zbgis/),
obec 513997, objekt aktualizovaný 30. 6. 2026, EPSG:5514. Plocha
geometrie 85 563 696,40 m² a evidovaná výmera 85 552 509 m² sa líšia
o 11 187,40 m². Plošné kontroly používajú geometriu.
[INSPIRE ÚGKK](https://www.skgeodesy.sk/geoportal/inspire/ukladacie-sluzby/)
poskytol WFS cp a cp_uo. Výrez obálky zahŕňa susedov. Zo všetkých
31 655 a 35 668 prvkov podľa počtu služby vyberáme tri katastrálne
územia podľa lokálnych ID, Handlová 815608, Morovno 838501, Nová Lehota
841803. Zhodu názvov a kódov kontrolujeme v oboch vrstvách území.
Nespoliehame sa na zhodu s kódmi častí obce. Hranice troch katastrálnych
území pokrývajú 99,99315 % geometrie mesta v oboch zdrojoch.

GeoJSON EPSG:4326 transformujeme do EPSG:5514. Pred zjednotením vynecháme
neplatné, prázdne alebo bezplošné geometrie. Pokrytie je podiel prieniku
zjednotenia s obcou na ploche obce. Prekryv v rámci vrstvy je súčet
výmer mínus výmera zjednotenia. Hodnoty sú geometrické, nie právne.

| Register | Prvky | Unikátne odkazy | Vylúčené | Pokrytie | Prekryv v registri |
| --- | ---: | ---: | ---: | ---: | ---: |
| C | 16 789 | 16 789 | 70 | 97,54173 % | 0,02 m² |
| E | 25 562 | 25 494 | 11 | 65,18301 % | 2,07 m² |

Prienik C a E v obci má 54 631 862,56 m². Registre sa nesčítavajú.
Počet prvkov sa môže líšiť od počtu odkazov na parcely. Odlišné vydania
a vylúčené geometrie obmedzujú interpretáciu medzier a presahov.
Nepublikujeme pôvodné geometrie, mapu ani vlastnícke údaje. Pred distribúciou
treba doložiť práva ku každej vrstve. Budovy a adresy SK-13 neboli overené.
WFS geoserver/bu/ows vrátil ServiceUnavailable (WFS vypnuté).
Pred využitím v kapacitnom modeli treba overiť alternatívnu distribúciu
budov, adresy a funkčné využitie. Počet budov nemožno získať z počtu parciel.

## Reprodukcia

Z koreňa repozitára v čistom prostredí Python 3.12. Cache a výstupy mimo Git.

```sh
python -m pip install '.[spatial,dev]'
work=$(mktemp -d)
python tools/prepare_sk_housing.py "$work/cache" > "$work/downloads.txt" || exit 1
for n in 1 2; do
  municipal-framework audit-housing-sk --inputs "$work/cache" --out "$work/$n.json" || test "$?" -eq 5 || exit 1
done
cmp "$work/1.json" "$work/2.json"
ruff check .
python -m pytest -q
```

[Inventár](../../src/municipal_framework/assets/sk-housing.json) obsahuje 40 vstupov,
URL, dátum a SHA-256 pôvodných aj normalizovaných vydaní. Pri WFS sa
ignoruje timeStamp odpovede a pri JSON formátovanie a poradie kľúčov.
Poradie prvkov a vecné údaje sú záväzné. Pri zmene vydania alebo stránkovania
treba obnoviť pôvodnú cache alebo preskúmať nové vydanie. Existujúci výstup
sa neprepisuje. Kód 5 označuje čiastočné pokrytie, 6 neplatný vstup,
7 chýbajúci vstup alebo závislosť. Oba offline behy skončili kódom 5,
SHA-256 zhodných výstupov ff2e16f4693e6ccf2d5c2fc6a0f3accf6067e405b56248b20be2887a825ccc54.

## Testovanie

Python 3.12.16, nainštalovaný balík, Ruff bez nálezov. Na main s fázou 5
prešlo 365 testov za 143,29 s vrátane 15 nových. Následne sme posunuli
vetvenie príkazu v CLI, aby nevznikol konflikt s PR #7. Cielené testy
15/15 za 0,66 s. Pri skúšobnej integrácii prvá príprava načítala starú
inštaláciu bez finančného modulu. S riadne nainštalovanou kombináciou
PR #7 (35aaccdc) a fázy 5 prešlo 394 testov za 141,13 s. GitHub vetvy
zostávajú samostatné.

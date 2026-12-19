# NEXT_TASK — aktuálny stav

Aktualizované 19. 12. 2026. Fázy 4 a 5 zlúčené (PR #7 a #8).
Fáza 6 bola zlúčená v PR #9. Doplnená kontrola návrhu ZaD 4 odhalila chýbajúci FPB 9-1-66 v oboch bilanciách sietí. Návrh žiadosti mestu je na konci správy.
[Správa](docs/sk/PHASE_6_CAPACITY.md) eviduje dátový stav PARTIAL.

## Otvorené podklady

Pred ďalším kapacitným výpočtom potvrdiť úplné účinné znenie územného
plánu Handlovej vrátane ZaD 4, overiť vektorové FPB, pokrytie obmedzení,
stav sietí a budov a kompatibilnú použiteľnú ponuku bývania. Nezamieňať
historický návrh 142 bytov za disponibilnú kapacitu.
Zachovať dôkazové piny, neupravovať zdrojové čísla bez doloženého vydania.

Technický checkpoint: 404 testov, Ruff PASS, dva zhodné reálne offline
výpočty (PARTIAL). Fáza 7 pokračuje prvým modulom trhu práce. Pozri
[plán](docs/sk/ROADMAP.md) a [stav projektu](docs/sk/PROJECT_STATUS.md).

## Fáza 7 – rozpracovaná

[Trh práce Handlovej](docs/sk/PHASE_7_LABOUR.md): 12 mesiacov 2025,
offline kontrola a výpočty PDU, dátovo PASS v tomto rozsahu.
Ďalší krok: overiť dostupnosť odborných vrstiev starých banských
diel a podmienky ich použitia, bez odvodzovania individuálneho
rizika z polohy bodov. Fáza 6 ostáva PARTIAL.

PR #10 a #11 zlúčené. [Modul geologických podmienok](docs/sk/PHASE_7_MINING.md)
má dokladované javy zo stanoviska MŽP SR, pripnuté rozhodnutie a hranicu.
Import 4 priestorových vrstiev je pripravený, živý zdroj vracia 503.
Stav PARTIAL. Reálny výrez, aktuálne odborné a plánovacie podklady
ostávajú otvorené. Ďalší nezávislý krok podľa plánu je ohraničenie
portálu fázy 8; nezahrnúť neoverené kapacitné a geologické hodnoty.

## Fáza 8 – kandidát portálu

PR #12 zlúčené. [Handlová 2040](docs/sk/PHASE_8_PORTAL.md):
statické stránky, interaktívne scenáre, hranica a metodika.
Ďalší krok: akceptačný browser test a vizuálna kontrola v prostredí s
Chromium, potom samostatné schválenie verejného nasadenia na Vercel.
Fáza 9 vyžaduje nezávislého recenzenta; otvorené dátové medzery trvajú.

### Nasadenie

PR #13 zlúčené, produkcia [handlova-2040.vercel.app](https://handlova-2040.vercel.app/).
Desktop a interakcie overené. Browser akceptácia v CI PASS: 24
vykreslení na šírkach 390/768/1440 px, dotyk, offline bez JS a tlač.
Ďalší krok: nezávislá recenzia fázy 9; dátový stav PARTIAL.

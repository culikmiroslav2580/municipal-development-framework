# Handlová – lokalitná kontrola návrhu ZaD 4

Overené 29. 12. 2026 z archívu zverejneného pri [návrhu na verejné
prerokovanie](https://www.handlova.sk/novinka/93499/navrh-upn-mesta-handlova-zmeny-a-doplnky-c-4-k-verejnemu-pripomienkovaniu-a-prerokovaniu).
Člen archívu: `Návrh UPN mesta Handlová ZaD 4/NAVRH UPN HANDLOVA _ZaD 4_sprievodna sprava.pdf`.
SHA-256 zhodný s inventárom `sk-zad4.json`:
`5cc75df3fd90bc69f3d83b37a44f66faeba28eda644c44e809f5e7c4906ee07c`.

Selektory: fyzická strana 16 návrhové bloky IBV, s. 21 bilancia vody
(návrhoví obyvatelia), s. 23 bilancia elektriny (návrhové byty).
Presný výňatok bez extrapolácie:

| FPB | Byty v bilancii elektriny | Osoby v bilancii vody |
| --- | ---: | ---: |
| 6-2-24 | 6 | 18 |
| 9-1-52 | 15 | 45 |
| 9-1-53 | 15 | 45 |
| 9-1-54 | 12 | 36 |
| 9-1-55 | 11 | 33 |
| 9-1-56 | 25 | 75 |
| 9-1-57 | 27 | 81 |
| 9-1-58 | 25 | 75 |
| 9-1-59 | 10 | 30 |
| 9-1-61 | 11 | 33 |
| 9-1-62 | 5 | 15 |
| 9-1-63 | 7 | 21 |
| 9-1-64 | 18 | 54 |
| 9-1-65 | 5 | 15 |
| 9-1-66 | — | — |
| 9-1-67 | 4 | 12 |
| Spolu (15 doložených blokov) | 196 | 588 |

Každý doložený riadok má 3 osoby na byt. Návrhové súčasné zaťaženie
v s. 23: 196 × 11 kW × 0,3 = 646,8 kW (t. j. 3,3 kW na byt).
Chýbajúci 9-1-66 znamená neznámy vstup, nie nulu. FPB 9-1-60 sa
v zozname návrhových blokov na s. 16 nenachádza.

Tabuľky dimenzujú siete; **nepreukazujú dostupnú kapacitu**, aktuálny
stav realizácie ani účinnosť ZaD 4. Historický horizont 2020 a jeho
142 bytov je samostatný podklad, nesčítava sa s návrhom. Na overenie
účinnosti je potrebný schvaľovací akt a aktuálne úplné znenie od mesta.
Pri tomto overení priamy prístup na mestské stránky územného plánu a
register VZN vrátil HTTP 403. Z toho nevyplýva neschválenie ZaD 4.
Dostupný bol verejný archív odkazovaný v pôvodnom auditnom inventári.

## Opakovanie kontroly

Stiahnite archív z poľa `archive` v
[src/municipal_framework/assets/sk-zad4.json](../../src/municipal_framework/assets/sk-zad4.json).
Originály neukladáme do Gitu. Skript overí odtlačok členov, ktoré používa,
a porovná zdrojové tabuľky s výstupom portálu (vyžaduje pypdf):

```sh
python tools/verify_handlova_localities.py zad.zip
```

Stav celkového kapacitného auditu ostáva PARTIAL.

# Handlová · rozpočet, dlh a podielové dane

19. 12. 2026 · základ `fc97398` po PR #6 vrátane `1868891` · vetva
`phase-4-sk-finance`. **Dátový stav PARTIAL.** Vzorka obsahuje 242 peňažných buniek
z rokov 2021–2025. Zo 70 aritmetických kontrol má jedna nenulové rezíduum.
Nezávislé potvrdenie celej bilancie a zákonných ukazovateľov chýba.

**Priorita pre mesto** je potvrdiť schválený medzisúčet bežných príjmov
rozpočtových organizácií (RO). Na s. 9 [účtu 2025](https://www.handlova.sk/zverejnovanie/detail/523730/zaverecny-ucet-mesta-za-rok-2025)
dáva šesť položiek 81 641 + 79 576 + 101 735 + 28 440 + 31 380 + 201 070
spolu **523 842 €**, rovnako ako s. 3. Vytlačených je 509 223 €.
Rezíduum `2025.approved.ro_subtotal` je **−14 619 €**. Oba údaje ostávajú
v dátach. Rozdiel sa týka plánu. Skutočnosť na oboch stranách je 650 409,80 €.

### Kontrola príjmov RO za rok 2025 · metóda v2

Každá fáza má dve kontroly. Súčet šiestich riadkov zo s. 9 porovnávame
s medzisúčtom na s. 9 aj so súhrnom na s. 3. V upravenom rozpočte sú
všetky tri sumy 684 579,00 €, v skutočnosti 650 409,80 €. Schválený
medzisúčet preto nemení plnenie počítané z upraveného rozpočtu.

Samostatne porovnávame osem publikovaných percent v štvrtom stĺpci
(s. 3 r. 30, s. 9 r. 34–40). Plnenie je 100 × skutočnosť / upravený
rozpočet toho istého riadka. Zaokrúhľujeme priamo na jedno desatinné
miesto (ROUND_HALF_UP). Šesť hodnôt súhlasí, dve sa odlišujú.

| Položka | V dokumente | Prepočet | Rozdiel v percentuálnych bodoch |
| --- | ---: | ---: | ---: |
| Súhrn RO, s. 3 | 95,6 % | 95,0 % | +0,6 |
| ZŠ Mierové námestie, s. 9 | 100,9 % | 100,8 % | +0,1 |

Celkové plnenie 95,008728 % po zaokrúhlení súhlasí so s. 9 (95,0 %).
Pri škole vychádza zo 127 395,97 € a 126 323,00 € plnenie 100,849386 %.
Medzikrok 100,85 % by vysvetľoval výsledok 100,9 %, postup mesta však
nemáme potvrdený. Rozdiely predkladáme mestu na vysvetlenie bez úpravy
zdrojových hodnôt. Samy osebe nedokazujú stratu peňazí.

Pole `ro_execution` v audit.json obsahuje selektory, pôvodný údaj,
odkazy na sumy a verdikt. Chýbajúce percento alebo nekladný menovateľ
znamenajú UNAVAILABLE. Počty sú oddelené od rezíduí v centoch.
Pri ME03 vyžaduje `verification` práve jednu kontrolu súčtu istiny
a úrokov a jednu kontrolu voči prílohe čerpania. Zhodná dvojica dáva
PASS, zistený rozdiel v kompletnej dvojici FAIL a chýbajúca alebo duplicitná
kontrola UNAVAILABLE. Ani PASS nepotvrdzuje dosiahnutie cieľa 10 km.

## Rozsah a dôkazy

[Inventár 18 vstupov](../../src/municipal_framework/assets/sk-finance-v1.json)
obsahuje presné URL, vydavateľa, vydanie, selektory, dátum prístupu a SHA-256
vrátane PDF v ZIP (názvy CP852). Verejný prístup nepreukazuje povolenie
redistribúcie. Originály, kontaktné údaje fyzických osôb a celé výňatky
do Git nepatria. Interné správy sú z uvedeného základu podľa LICENSE.

* [Kontakty mesta](https://www.handlova.sk/9651/kontakty-a-strankove-hodiny),
  položka IČO, a RÚZ `entity.json` zhodne uvádzajú 00318094.
  Mesto Handlová, forma 801, id 30508, sídlo SK0227513997 zodpovedá
  SK/municipality/513997. RÚZ `statement` 6944515 za január až december
  2025 má idUJ 30508 a konsolidovana=true. Úpravy záznamov 3. 7. a 3. 11.
  2026. **not_comparable** voči pokladničnému rozpočtu mesta s RO.
  Nepriraďujeme sumy mestským častiam, firmám ani príspevkovým organizáciám.
* Mestské účty, s. 1 a 3. Uznesenia 1261, 224, 506, 788/A a 1051 v poradí rokov.
  Účet 2025 schválený 28. 5. 2026 uvádza dve zverejnenia 9. 6. 2026 a pri
  webe 9. 6. 2025. Posledný údaj vyžaduje overenie. Pôvodný rozpočet
  schválený 12. 12. 2024 č. 682, desať zmien do 31. 12. 2025 podľa s. 3.
  Používame tri stĺpce záverečného účtu. Samostatné uznesenia o zmenách
  sme nezrekonštruovali. Rozpočet 2026 do vzorky nevstupuje.
* MF otvorené dáta FIN 1-12, dlh a bilancia zo [zdrojovej matice](DATA_SOURCE_MATRIX.md)
  vrátili HTTP 503. Dostupné ročníky, revízie, stĺpce a licencie týchto
  exportov zostávajú neoverené. Príloha výročnej správy RÚZ vrátila HTTP 403.
  Zhoda dvoch mestských príloh je vnútorná kontrola.
* Druhé čítanie vykreslených originálov potvrdilo na s. 3 účtu 2025 príjmy
  schválené 20 112 659,00, upravené 19 539 096,00, skutočné 19 177 957,17,
  skutočné výdavky 18 469 125,50, saldo 708 831,67 a príjmy RO 523 842,00
  v schválenom pláne. Na s. 9 som vizuálne skontroloval aj šesť riadkov
  a medzisúčet. Kontrolu vykonal ten istý hodnotiteľ bez nezávislej recenzie.

## Bilancia v nominálnych EUR

| Rok | Celkové príjmy s FO | Výdavky s FO | Hrubé saldo | Bežné saldo s RO | Plnenie príjmov / výdavkov oproti úprave |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2021 | 15 875 296,90 | 14 474 776,96 | 1 400 519,94 | 1 362 715,64 | 95,72 % / 88,30 % |
| 2022 | 16 623 966,69 | 15 825 222,22 | 798 744,47 | 434 250,84 | 96,41 % / 92,11 % |
| 2023 | 18 047 426,94 | 16 690 534,18 | 1 356 892,76 | 1 048 231,27 | 100,91 % / 93,36 % |
| 2024 | 19 552 422,46 | 19 069 779,25 | 482 643,21 | −10 921,90 | 97,97 % / 95,55 % |
| 2025 | 19 177 957,17 | 18 469 125,50 | 708 831,67 | 659 365,60 | 98,15 % / 94,52 % |

Na s. 3 v roku 2021 pripočítame samostatné bežné RO, v rokoch 2022–24
sú už zahrnuté (kontrola bežného salda postupne na s. 15, 16, 15, 16).
V roku 2025 pripočítame osobitne bežné aj kapitálové RO. Rozpočtové
saldo nezodpovedá definícii akruálneho výsledku. Bez kompatibilného
priemerného počtu obyvateľov a pripnutého CPI neuvádzame ročné sumy
na osobu ani stále ceny.

**Prechod zo s. 3 na s. 15 v roku 2025**

| Krok | Príjmy | Výdavky | Saldo |
| --- | ---: | ---: | ---: |
| Bežný rozpočet | 17 562 330,07 | 16 902 964,47 | 659 365,60 |
| Kapitálový rozpočet | 340 196,98 | 253 444,40 | 86 752,58 |
| Finančné operácie (FO) | 1 275 430,12 | 1 312 716,63 | −37 286,51 |
| FO po odpočte zábezpek RK 456002 a 819002 | 1 196 013,93 | 1 242 716,63 | −46 702,70 |
| Spolu po odpočte 79 416,19 a 70 000,00 | 19 098 540,98 | 18 399 125,50 | 699 415,48 |

Bežné a kapitálové saldo spolu 746 118,18 €. Po upravených FO a vylúčení
464 185,30 € ostáva 235 230,18 €. Rezíduá prechodu sú nulové.
Kapitálové výdavky mesta 229 204,40 € dosiahli 75,29 % upraveného plánu
304 410 €. RO navyše čerpali 24 240 €. Kapitálové výdavky slúžia ako
približná mierka investícií. Vstup na s. 8 má pri pláne kapitálových grantov
zdvojenú čiarku, používame iba doloženú skutočnosť 93 529,31 €.

Z bežných príjmov samotného mesta 16 911 920,27 € tvoria podľa s. 4–6
granty a transfery 8 412 743,10 € (49,74 %) a dane 7 880 451,96 € (46,60 %).
DPFO 36,91 %, daň z nehnuteľností 868 413,95 € (5,13 %) a odpadový poplatok
678 698,52 € (4,01 %) sú vnorené položky. Podiely sa nesčítavajú s daňami.

## Dlh a väzba na stratégiu

Rezervný fond ku koncu roka 187 897,08 € (s. 17), bankové úvery a výpomoci
542 700,89 € (s. 19), záväzky v prehľade splatnosti 4 833 778,86 € (s. 20).
Širší súvahový riadok záväzkov na s. 19 má inú definíciu. Mesto vykazuje
na s. 21–22 upravený dlh 542 700,89 € voči 16 501 200,16 € (3,29 %)
a službu 446 453,54 € voči 8 283 101,90 € (5,39 %). Istina 830 132,44 €
plus úroky 46 664,73 € mínus predčasná splátka 430 343,63 €.
Základ za rok 2024 sedí so s. 3 účtu 2024 a po započítaní úprav so znamienkami
na s. 21 aj s vykázaným upraveným menovateľom.

[583/2004](https://static.slov-lex.sk/static/SK/ZZ/2004/583/20241215.html)
od 15. 12. 2024 do 31. 12. 2025, § 17 ods. 6–8, pri prijatí návratného
financovania pracuje so 60 % skutočných bežných príjmov predošlého roka
a 25 % zníženej základne (verejné zdroje, EÚ, zahraničie a osobitné príjmy).
Do dlhu vstupujú istiny, investičné dodávateľské úvery a ručenia.
Výnimky zahŕňajú určené fondy vrátane ŠFRB, vybrané návratné zdroje
a kvalifikované predfinancovanie do výšky príspevku. Pri splátkach sa vylučuje
jednorazové predčasné splatenie. Bez výkazov FIN a zmluvného overenia
výnimiek, ručení a krátení ostáva samostatné zákonné posúdenie **unavailable**.

[ME03](PHASE_3_STRATEGY_AUDIT.md) · PRM fyzicky 72 a 107, tlač 71 a 106.
Podprogram 7.2 v hodnotiacej správe na s. 60 a čerpaní na s. 28 má plán
118 996 €, po zmene 109 996 €, skutočnosť 109 847,98 €. Správa explicitne
opisuje splátky za skoršiu rekonštrukciu, úrok 9 851,98 € a istinu 99 996 €.
Na doloženie cieľa 10 km treba identifikátory úsekov a preberacie protokoly.
ME01 (sociálne služby), ME02 (banský areál), FIN01 a MON01 ostávajú otvorené
do prepojenia projektov na rozpočtové kódy, zmluvy a ročné vyhodnotenia.

## Podielové dane 2025 · PARTIAL

Obe vydania MF, s. 1 hlavička a s. 9 obec 513997, zahŕňajú zúčtovanie 2024.
Východiskových **6 251 000 €** sa v júnovej prognóze zmenilo na **6 126 167 €**
(−124 833 €). Mesto na s. 4 vykazuje **6 242 952,33 €**. Aritmetický rozdiel
oproti júnu je +116 785,33 €. Rozsah vyrovnaní treba zosúladiť pred vecným
porovnaním. Vypočítaný nárok a jeho odchýlka sú null.

* Zákon 564/2004, [január až apríl](https://static.slov-lex.sk/static/SK/ZZ/2004/564/20250101.html)
  a [máj až december](https://static.slov-lex.sk/static/SK/ZZ/2004/564/20250501.html),
  § 2 určuje obciam spolu 55,1 % výnosu, § 7c rieši rok 2014, § 7l prvé
  poukázanie v januári 2025. Podľa § 4 údaje do 31. októbra, opravy do
  31. marca nasledujúceho roka, prevod do 20. dňa za predošlý mesiac,
  vyrovnanie rozdielov do 31. marca. Nový § 7m pre obce zaviedol májový
  preddavok 100 mil. € s vysporiadaním do konca decembra 2025.
* [NV 668/2004](https://static.slov-lex.sk/static/SK/ZZ/2004/668/20250101.html)
  počas celého roku 2025, § 2 a prílohy 1–4. Trvalý pobyt k 1. 1. 2024
  (MF 15 608) má váhu 28,8 %, z nej 57 % podľa nadmorskej výšky
  (465 m, koeficient 1,2045). Veľkostná zložka 40 % používa pásmo
  10 001–50 000 s koeficientom 0,94. Školská zložka 24,9 % používa
  prepočítané deti, žiakov a poslucháčov podľa kategórií prílohy 3.
  MF uvádza spolu 14 569,2 a samostatne 864,6 v stĺpci neštátnych ZUŠ
  a zariadení, ktorý znovu nepripočítavame. Trvalo bývajúci vo veku 62+
  k rovnakému dátumu (3 965) majú váhu 6,3 %. Mesačný podiel sa zaokrúhľuje
  na celé eurá. § 4 patrí VÚC a § 4a roku 2013.
* Chýba overený mesačný rozdeľovaný výnos, národné súčty obyvateľov
  bez váhy aj s výškovou a veľkostnou váhou, vážený školský súčet
  s revíziami kategórií, celoslovenský počet 62+, rozpis preddavkov
  a zúčtovaní. Nepočítame zákonnú sumu z prognózy. Slov-Lex HTML sú
  informačné časové verzie. Právne záväzné PDF sme osobitne neoverili.

## Citlivosti roku 2040

[Pripnutá správa fázy 2](PHASE_2_PROJECTION.md) poskytla riadky 2026 a 2040,
fingerprint a SHA-256 projekcie. Pôvodný projection.json nebol v lokálnom
balíku dostupný. Používame hodnoty publikovanej tabuľky bez novej simulácie
kohort. Stav 15 595 k 1. 1. 2026 je hraničný bod po uzavretí rozpočtu 2025.
Zmena počtu osôb meria 14 rokov, cenový stres ročných nákladov 2025 až
2040 používa 15 krokov.

[Predpoklady](../../config/sk-finance.json) sú ilustračné. Bežné príjmy
ostávajú nominálne pevné okrem jednorazového šoku na zvyšok po odpočte
DPFO a bežných grantov mesta. Pri nákladoch násobíme obe časti faktorom
(1 + inflácia v bázických bodoch / 10 000) na pätnástu. Iba variabilnú
časť ďalej násobíme pomerom počtov osôb. Kapitálové výdavky škálujeme
cenami a investičným násobkom samostatne. Každú zložku zaokrúhľujeme
na cent polovicou nahor. Tabuľka ukazuje bežné saldo, investície sú mimo neho.

| Variant · variabilná časť, príjmový šok, ročná inflácia, investičný násobok | 13 467 osôb | 13 285 osôb | 12 837 osôb | Investície v € |
| --- | ---: | ---: | ---: | ---: |
| volume · 30 %, 0 %, 0 %, 1 | 1 351 308,69 | 1 410 488,03 | 1 556 160,26 | 253 444,40 |
| pressure · 30 %, −5 %, 2 %, 1,25 | −4 400 902,06 | −4 321 254,46 | −4 125 198,82 | 426 378,49 |
| flexible · 60 %, +5 %, 2 %, 1 | −3 178 974,30 | −3 019 679,09 | −2 627 567,81 | 341 102,79 |

Pri pevnom nominálnom príjme vedie rast cien k horšiemu saldu. Zlepšenie
pri nižšej populácii plynie priamo z predpokladu nižších variabilných
nákladov. Výsledky negarantujú úspory. Bez kohort a splátkového kalendára
nepredikujeme školstvo, seniorov ani úroky. Sociálne služby, opatrovanie
a SOZA ostávajú kandidátmi osobitného legislatívneho modulu bez vyčíslenia.
Scenáre neposkytujú odporúčanie zadlžiť sa.

## Reprodukcia a technický stav

Python 3.12.14 v samostatnom prostredí s testovacími závislosťami projektu.
Z koreňa repozitára pripravte mimo Git adresár `$CACHE`. Uložte originály
z URL inventára pod presnými kľúčmi bez úpravy bajtov vrátane celých ZIP.
Súbory z Git použite priamo z uvedeného commitu. Dynamické HTML a API
sa môžu zmeniť, na rovnaký výsledok treba archivované vydania. Pri zmene
hashov overte novú verziu a mapovanie pred aktualizáciou pinov.

```sh
python -m pip install .
git show fc97398:docs/sk/PHASE_2_PROJECTION.md > "$CACHE/PHASE_2_PROJECTION.md"
git show fc97398:docs/sk/PHASE_3_STRATEGY_AUDIT.md > "$CACHE/PHASE_3_STRATEGY_AUDIT.md"
municipal-framework --help
municipal-framework audit-finance-sk --help
for out in "$CACHE/run1" "$CACHE/run2"; do
  municipal-framework audit-finance-sk --country SK --code 513997 \
    --config config/sk-finance.json --inputs "$CACHE" --out "$out" || test "$?" -eq 5 || exit 1
done
diff -r "$CACHE/run1" "$CACHE/run2"
ruff check .
python -m pytest -q tests/test_sk_finance.py
python -m pytest -q
```

Kontrakt `sk-finance/v1`, metóda `sk-budget-bridge/v2`, mapa
`handlova-2021-25/v1`. Schémy `sk-finance.schema.json` a
`sk-finance-cells.schema.json` sú v balíku. Každá referencia rok.fáza.kľúč
vedie do cells.csv alebo audit.json. PDF selektor je fyzická a tlačená strana,
neprázdny riadok po normalizácii medzier (pypdf 7.4.0, layout), poradové
číslo peňažnej sumy bez klasifikačného kódu, všetko od 1. Výnimkou je
7. stĺpec MF a 3. rozpočtový stĺpec prílohy čerpania. Záporné texty
chráni CSV export apostrofom. Číselné centy zachovajú znamienko.
Neznámy kód klasifikácie je null. Chýbajúcu povinnú sumu nemožno nahradiť nulou.
Chýbajúci právny zdroj vypína príslušné pravidlá, poškodený pin dáva
kód 6, nedostupný povinný súbor 7. PARTIAL vracia 5.

V residuals je rezíduum cieľ mínus súčet členov so znamienkami, tolerancia
0 centov. Percentá rátame z centov na dve desatinné miesta, pri nekladnom
menovateli null. Menovatele ukazovateľov sa viažu na rovnaký rozsah.
V indikátore capital_out ide v roku 2025 iba o mesto. Ďalšie súbory oddeľujú
inventár, mapu, pokrytie, ukazovatele, DPFO, stratégiu a scenáre.
Manifest obsahuje SHA-256 ostatných 13 súborov. Fingerprint zahŕňa
konfiguráciu, metódu, mapu, finančné bunky, zdroje, právne vydania
a upstream odkazy.

### Overenie metódy v2

Python 3.12.16, nainštalovaný balík. Ruff a CLI help prešli, finančné
testy 29/29 za 1,99 s, úplný pytest 379/379 za 128,62 s (kód 0).
Priebežný beh ostatných modulov v editovateľnej inštalácii mal 15 zlyhaní
z 350 vrátane hľadania licencií v metadátach balíka. Po bežnej inštalácii
bez PYTHONPATH prešla celá sada bez zmien týchto modulov.

Pri obnove vstupov sa 16 z 18 SHA-256 zhodovalo. Aktuálne odpovede
pre `contacts` a `entity.json` sa líšili, do cache preto neboli prijaté.
CLI skončilo kódom 7 pri chýbajúcom `contacts`. Pôvodné piny sa nemenili.
Na overených vstupoch sme dvakrát samostatne spustili výpočtovú časť
`finance_cli.audit` a `outputs` vrátane kontroly SHA-256 členov ZIP.
Všetkých 14 súborov bolo bajtovo zhodných. Úplné overenie identity a replay
cez CLI zostávajú otvorené. Obnovte pôvodné dve vydania alebo pred novým
pripnutím preskúmajte zmeny oboch zdrojov.

### Historické výsledky metódy v1

Nasledujúce hashe výstupov, počty testov a dva replay patria pôvodnej
verzii pred doplnením kontrol RO a ME03. Nepoužívajte ich na overenie v2.

| Objekt | SHA-256 |
| --- | --- |
| Inventár | b12c91bbe148a04c8add8ae0d48da7058c0c398a7ef9eef9d4eb98fa28fbe9e5 |
| Konfigurácia | 5bcb0e948cc3d1deea1bed4ecbe1b4ae6b1b303156eeadb6bae809c6dda8b093 |
| Fingerprint | 4c17eaf7bce67c06ec46772a1af3a09cba5fdebc8a7027811c43f2eead142364 |
| audit.json | 03ead21890ec4120008785300c17f8dbca57c42651dffee41b99b3aed02185b1 |
| manifest.json | 7e1e45098bd97889169c008a4f8dc1c82a5c39279bf0106ba00d38f52fa8db83 |

**Technický stav PASS** na nainštalovanom balíku. Sieť pri testoch a replay
blokoval lokálny Python audit hook pre socket.connect, socket.getaddrinfo
a socket.sendto. Cache a hook boli mimo repozitára.

| Kontrola | Kód | Výsledok | Čas |
| --- | ---: | --- | ---: |
| pip install . | 0 | balík 0.2.0 v site-packages | 3,445 s |
| help / help príkazu | 0 / 0 | dostupné | 0,345 / 0,279 s |
| Ruff check . | 0 | bez nálezov | 0,017 s |
| Cielené testy | 0 | 23 prešlo | 1,46 s |
| Úplný pytest | 0 | 373 prešlo vrátane baseline 350 | 133,93 s |
| Reálny replay 1 a 2 | 5 / 5 | PARTIAL, diff -r kód 0, všetkých 14 súborov zhodných | 3,217 / 3,283 s |

Pri priebežnom behu sa reinštalácia prekryla s čítaním
`cz-spatial-sources.json` v test_spatial.py (FileNotFoundError, kód 1,
371 prešlo, 1 zlyhal, 141,62 s). Po dokončení inštalácie bola schéma prítomná.
Finálny beh vyššie prešiel bez zmeny českého kódu či testov.

# Fáza 7 · trh práce Handlovej

19. 12. 2026 · pracovná vetva phase-7-labour, základ PR #10
(`f10bcd66f307be5b7cb79d29348a48acd8a73722877c9e1d11c7ce628807e709`).
Rozsah prvého modulu je obmedzený na rok 2025 a evidenciu uchádzačov
o zamestnanie. Staré banské diela, rekvalifikácie, zamestnanosť,
dochádzka, pracovné miesta a prognóza nie sú súčasťou tohto modulu.
Údaje z fázy 6 sa nepoužívajú ako vstup.

## Zdroj a kontrola

[ÚPSVaR – mesačné štatistiky miest a obcí 2025](https://www.upsvr.gov.sk/statistiky/mesacne-statistiky-miest-a-obci/2025.html?page_id=1419220).
Všetkých 12 originálnych XLSX je pripnutých SHA-256 v
[manifeste](../../src/municipal_framework/assets/sk-labour-2025.json).
Prvé pokusy o tri mesiace vrátili HTTP 503; opakované stiahnutie uspelo.
Originály ostávajú lokálnymi vstupmi, do GitHubu idú iba odkazy,
odtlačky, selektory a obmedzené faktické výsledky. Práva pre distribúciu
celých tabuliek a verejného portálu neboli posúdené.

Tabuľky Tab01_3 (všetci) a Tab02_zeny_4 (ženy), názov obce Handlová
v skupine okresu Prievidza; kód obce 513997 je mapovanie z fázy 1.
Tabuľky neobsahujú kódy obcí. Kontrola overuje obidve hlavičky, obdobie,
presne 52 unikátnych obcí okresnej skupiny (zoznam z decembrového vydania),
nezáporné celočíselné počty, podmnožiny a zhodu vypočítaného PDU
s publikovanou hodnotou pre všetkých 52 obcí v tabuľkách celkom a ženy.
Celkovo 1 248 kontrol PDU. Chýbajúci mesiac ostáva null, zmena
pripnutého XLSX alebo nekonzistentné údaje vyvolajú chybu.

PDU je podiel disponibilných UoZ vo veku 15–64 na obyvateľoch
v produktívnom veku (OPV na základe registra fyzických osôb),
zaokrúhlený na 2 desatinné miesta. PU uvádzame ako publikovaný
podiel UoZ v produktívnom veku na OPV, bez dosadzovania celkového
počtu UoZ za počet UoZ v produktívnom veku. Metodika je v liste
PojmySkratky_20, riadky 4, 8, 14–38. Údaje sú predbežné,
evidencia môže využívať obvyklý pobyt; menovateľ je podľa trvalého
pobytu. PDU nie je mierou nezamestnanosti podľa VZPS. Súhrn okresu
je vážený súčtom dostupných UoZ v PV a OPV zo všetkých 52 obcí,
vrátane Handlovej; nepredstavuje nezávislú kontrolnú skupinu.

## Výsledok

| Mesiac 2025 | UoZ Handlová | PDU Handlová % | PDU súhrn obcí okresu % |
| --- | ---: | ---: | ---: |
| január | 663 | 5,58 | 4,26 |
| február | 671 | 5,67 | 4,10 |
| marec | 661 | 5,58 | 4,01 |
| apríl | 668 | 5,64 | 3,93 |
| máj | 660 | 5,48 | 3,85 |
| jún | 649 | 5,29 | 3,89 |
| júl | 636 | 5,29 | 3,95 |
| august | 632 | 5,31 | 3,86 |
| september | 689 | 5,82 | 3,94 |
| október | 688 | 5,77 | 3,99 |
| november | 699 | 5,86 | 4,06 |
| december | 727 | 6,17 | 4,28 |

Medzi januárom a decembrom stúpol stav evidencie o 64 osôb
a PDU o 0,59 percentuálneho bodu. Rozdiel voči súhrnu obcí okresu
bol v decembri 1,89 p. b.; PDU žien v Handlovej bol 6,64 %.
Nejde o zmenu medzi dvoma celými rokmi ani o dôkaz účinku
ukončenia ťažby. Okresný súčet 3 977 UoZ, 3 614 disponibilných UoZ a PDU 4,28 % k 31.12.2025 sa zhodujú
s [Regionálnym plánom zamestnanosti na rok 2026](https://www.upsvr.gov.sk/buxus/docs/urady/PD/analyzy/Analyza_a_prognoza_o_vyvoji_trhu_prace_v_uzemnom_obvode_UPSVR_Prievidza_podla_%C2%A7_13_ods._1_pism._y__zakona_o_sluzbach_zamestnanosti._Regionalny_plan_zamestnanosti_na_rok_2026.pdf).

## Offline replay

Z každého URL manifestu uložiť pôvodný súbor pod kľúčom mesiaca
s príponou .xlsx do INPUTS. Inštalácia balíka zahŕňa openpyxl 3.1.5.

```sh
python -m municipal_framework.sk.labour INPUTS > labour-a.json
python -m municipal_framework.sk.labour INPUTS > labour-b.json
cmp labour-a.json labour-b.json
sha256sum labour-a.json
```

Dva zhodné výstupy: `36aee0c3c2b6ceeab0c30153773d678b7894c6403deb7be466c4bae7ae167a1c`.
Stav dát PASS pre konkrétny rozsah 12/12 mesiacov v roku 2025.
Celá fáza 7 zostáva otvorená pre ďalšie špecifické moduly a odborné
posúdenie; nevyriešená účinnosť územného plánu z fázy 6 zostáva PARTIAL.

### Ďalší modul – vstupná rešerš

[ŠGÚDŠ Geofond – sbd_vect MapServer](https://ags.geology.sk/arcgis/rest/services/Geofond/sbd_vect/MapServer)
zverejňuje bodovú a líniovú evidenciu historických banských diel
(vrstvy 0 a 1) a dobývacie priestory z roku 1996 (vrstva 2).
Služba uvádza CRS 5514, limit 1 000 záznamov a požiadavku
na atribúciu ŠGÚDŠ. Pred analytickým modulom treba overiť výrez
a úplnosť dotazu za Handlovú, geometrie, dátumy a pokrytie.
Register popisuje nahlásené a archívne záznamy, preto neprítomnosť
záznamu nepreukazuje bezpečnosť územia. Priestorový prienik sám
nepostačuje ako odborné posúdenie rizika.
Oba pokusy o stiahnutie metadát vrstvy 0 (pjson a json) vrátili HTTP
503. Živý výrez ani počet diel v Handlovej zatiaľ neoverené.

## Testy

Python 3.12.16; 421/421 testov (203,67 s), vrátane 12 nových,
Ruff bez nálezov. Distribučný wheel obsahuje manifest aj pripnutú
závislosť openpyxl; spustenie z wheelu vrátilo totožný JSON.

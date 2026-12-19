# Fáza 7 · banské diela a geologické podmienky Handlovej

19. 12. 2026 · základ main `8c641610d35e2853726eaea798b619f402cf4c57743dd9f68e2d58536cdf3ce5`
po zlúčení PR #10 a #11. Dátový stav PARTIAL. Ide o identifikáciu
zdokumentovaných javov pre ďalšie plánovanie. Modul nevydáva posudok
bezpečnosti, stavebnej vhodnosti pozemku ani právnu dostupnosť výstavby.

## Dokumentárny dôkaz

[Rozhodnutie OÚ Prievidza OU-PD-OSZP-2025/000987-030](https://www.handlova.sk/data/news_files/handlova.sk/113655/rozhodnutie-ou-pd-strategicky-dokument.pdf)
z 29. 7. 2025 k zisťovaciemu konaniu ZaD 4, SHA-256
`f8bd9e02281979bd45d3cc602b4f6b0ef79e60ab16bebcdddf8fe35a79be059e`.
Strana 4 obsahuje skrátené stanovisko MŽP SR č. 63270/2024 z 24.9.2024.
Formulácia rozsahu je katastrálne územie mesta Handlová; z tohto
stanoviska neodvodzujeme úplné pokrytie všetkých troch katastrálnych území.

| Téma | Dokladovaný údaj | Čo zatiaľ nepoznáme |
| --- | --- | --- |
| Banské diela | Stanovisko uvádza evidované staré banské diela a potrebu ich vyznačenia v ÚPD. | Počet, polohy, stav, geometrie, rozsah vplyvu. |
| Ložiská uhlia | Evidované ložiská 26 a 27 s CHLÚ a DP podľa stanoviska 2024. | Aktuálny režim a hranice. |
| Environmentálne záťaže | PD (004) ČS PHM Prievidzká cesta a PD (005) skládka popolovín, vtedy register C. | Aktuálne výsledky sanácie a meraní, ďalšie lokality. |
| Svahové deformácie | Stanovisko uvádza aktívne, potenciálne a stabilizované zosuvy. | Úplný priestorový rozsah, aktuálnosť, prekrývanie s FPB. |
| Radón | Stanovisko uvádza nízke až stredné riziko. | Výsledok meraní konkrétneho miesta. |

Na s. 2 je zdokumentovaná požiadavka posúdenia stabilizovaných a
potenciálnych zosuvov inžinierskogeologickým prieskumom, nevhodnosť
aktívnych deformácií na výstavbu a posúdenie stredného radónového
rizika. Tieto zistenia sa uvádzajú ako obsah rozhodnutia v roku 2025,
bez samostatného právneho verdiktu o dnešnej účinnosti alebo pozemku.
Zisťovacie konanie nedokladá prijatie ZaD 4.

Doplňujúca rešerš 19.12.2026: verejné karty ISEZ
[PD (004), SK/EZ/PD/1405](https://envirozataze.enviroportal.sk/Prirodne-pomery/PD-%28004%29-Handlova-CS-PHM-Prievidzka-cesta-register-C)
a [PD (005), SK/EZ/PD/1406](https://envirozataze.enviroportal.sk/Lokalita-zataze/PD-%28005%29-Handlova-skladka-popolovin-register-C)
zobrazovali register C a zhodné identifikátory. Register C sám o sebe
nepreukazuje bezpečnosť pozemku. [Monitorovacia správa ŠGÚDŠ 2024,
kap. 1.4.16](https://dionysos.geology.sk/web_data/CMSGF_subory/Hodn_monitor_2024/01_Zosuvy_2024.pdf#page=133)
opisuje monitorovanie lokality Handlová-Baňa a svahové pohyby na
južnom okraji mesta v údolí Handlovky. Ide o doplňujúce webové
overenia, nie pripnuté vstupy offline výpočtu.

## Priestorová kontrola

Hranica obce 513997 z fázy 5 (ZBGIS, EPSG:5514) bola znovu
stiahnutá a zodpovedá pripnutému normalizovanému SHA-256
`10e7983750f61cb5402ee964517175aa47fb8a722e889b35c67275a5c83b6c66`.
Plocha geometrie 85 563 696,40 m² je referenčným menovateľom
pre prípadné budúce plošné prieniky. Nejde o výmeru bezpečného územia.

| Vrstvy ŠGÚDŠ | Typ | Výsledok živého dotazu |
| --- | --- | --- |
| [sbd_vect 0](https://ags.geology.sk/arcgis/rest/services/Geofond/sbd_vect/MapServer/0) | body | HTTP 503 |
| [sbd_vect 1](https://ags.geology.sk/arcgis/rest/services/Geofond/sbd_vect/MapServer/1) | línie | HTTP 503 |
| [zosuvy_vect_2021 0](https://ags.geology.sk/arcgis/rest/services/Geofond/zosuvy_vect_2021/MapServer/0) | polygóny, podrobnejšia vrstva | HTTP 503 |
| [zosuvy_vect_2021 1](https://ags.geology.sk/arcgis/rest/services/Geofond/zosuvy_vect_2021/MapServer/1) | polygóny, všeobecná vrstva | HTTP 503 |

Metadáta dostupné cez verejné vyhľadávanie; aj alternatívny
[WebServices/SBD](https://ags.geology.sk/arcgis/rest/services/WebServices/SBD/MapServer)
vrátil 503 pri priamom získavaní metadát. Dátový výrez preto pozostáva
z 0/4 úspešne získaných vrstiev. Všetky počty a prieniky ostávajú
null, nie nula. ŠGÚDŠ popisuje register ako evidenciu zdokumentovaných
javov; ani úspešný dotaz nezaručí úplnosť skutočných javov.

Implementácia vytvorí obálku overenej hranice, načíta inventár
objectid, vyžiada geometriu po dávkach do 200 ID a zopakuje inventár
na konci. Uchová presný URL, telo a SHA-256 každej úspešnej odpovede.
Pripnutý lokálny záznam sa prehráva offline a overuje všetky dávky,
jedinečnosť ID, úplnosť, CRS a platnosť geometrie. Po reprojekcii do
EPSG:5514 sa určí prienik so skutočnou hranicou obce; plocha
polygónových záznamov je zjednotená v rámci jednej vrstvy. Dve mierky
zosuvov sa nesčítavajú. Bodom a líniám sa nepriraďuje fiktívny
ochranný pás. Nula v úspešne zosúladenom výreze je počet záznamov,
nie dôkaz absencie javu. ID inventár zachytáva zmeny členstva počas
získavania, nie všetky prípadné zmeny geometrie v rovnakom ID.

Vstupy a geometrie zostávajú lokálne. GitHub obsahuje kód, selektory,
URL a výsledok auditu, nie pôvodné PDF, geometrie, fotografie alebo
atribútové záznamy. Služby požadujú atribúciu © ŠGÚDŠ, hranica
ZBGIS/ÚGKK SR. Podmienky distribúcie portálu ostávajú na samostatné
overenie.

## Reprodukcia

Nainštalovať balík s doplnkom spatial. Uložiť originálne rozhodnutie
uvedené vyššie ako `INPUTS/decision.pdf`, hranicu z odkazu obec.gml
v [sk-housing.json](../../src/municipal_framework/assets/sk-housing.json)
ako `INPUTS/city.gml`.

```sh
# Online pokus, bez prepisu existujúceho snapshotu
python -m municipal_framework.sk.mining INPUTS --capture capture.json > capture.sha
# Offline, vrátane kontroly SHA-256
python -m municipal_framework.sk.mining INPUTS --snapshot capture.json --snapshot-sha256 "$(cat capture.sha)" > mining-a.json
python -m municipal_framework.sk.mining INPUTS --snapshot capture.json --snapshot-sha256 "$(cat capture.sha)" > mining-b.json
cmp mining-a.json mining-b.json
sha256sum mining-a.json
```

Reálny pokus 19.12.2026 dal záznam so štyrmi null hodnotami
SHA-256 `9e3808d5625e86808b340c64bd57fb1065699d97de7e654fe452b6793b22285d`.
Dva rovnaké offline výpočty z reálneho rozhodnutia a hranice:
`a0f10b3c8c7257bc2f8bd3efbef69e4e93bb7ed78ad5933c2bc943bfeab2d20c`.
Stav zostáva PARTIAL aj pri úspešnom zosúladení registra, pretože
samotná evidencia nepostačuje na kvantifikáciu stavebnej vhodnosti.
Syntetické testy pokrývajú import vrstiev, prieniky a chyby.
Reálny priestorový import zatiaľ neprešiel pre nedostupnosť servera.

## Ďalšie kroky

Opakovať verejný dotaz alebo získať datovaný autorizovaný vektorový výrez
od ŠGÚDŠ. Doplniť aktuálne CHLÚ/DP, stav a rozsah sanácie, geologické
obmedzenia, pokrytie a spôsob používania. Získať odborné posúdenie
pred vyhodnotením prienikov s účinnými FPB; chýbajúce FPB a účinnosť
ZaD 4 z fázy 6 zostávajú otvorené. Pri nedostupnosti je možné pokračovať
v iných nezávislých častiach projektu.

Pri čítaní originálneho PDF pypdf hlási nekonzistentné interné odkazy
na niektoré objekty. Text zvolených strán je čitateľný a bol porovnaný
s pdftotext a webovým zobrazením rozhodnutia. Oba výpočty a replay
z distribučného wheelu majú zhodný výstupný odtlačok.

Pre žiadosť o výrez Geofondu použiť identifikáciu obce 513997 a
územia Handlová, Morovno a Nová Lehota. Požiadať o dátum vydania,
body a línie SBD/BD, polygóny svahových deformácií s aktivitou,
stabilné identifikátory, CRS, presnosť, pokrytie a podmienky použitia.
Osobitne vyžiadať aktuálny stav CHLÚ/DP od príslušného orgánu.
Podklady by mali umožniť rozlíšiť nevyskúmané územia od skutočne
prázdneho výrezu. Žiadosť zatiaľ nebola odoslaná.

## Testy

Python 3.12.16; 438/438 úplných testov (179,31 s), z toho 17 nových
regresných testov, Ruff bez nálezov. Pripnutý reálny dokument a hranica
prešli offline reprodukciou aj z distribučného balíka. Živý priestorový
výrez nedostupný (503); syntetický úspešný import nie je dôkazom
dostupnosti reálneho registra.

# Slovenské dátové zdroje — rešerš a implementačný podklad pre Codex
**Projekt:** Slovak Municipal Development Framework / pilot Handlová 2040  
**Stav k:** 17. 12. 2026  
**Nadväzuje na:** [CODEX_PHASE_0.md](../CODEX_PHASE_0.md)

Rešerš oficiálnych verejných zdrojov. Ide o podklad pre audit 0.4 a budúcu fázu 1, nie o hotovú implementáciu ani výsledok technického testovania. Nezískavali sme celé datasety ani nepristupovali k neveľejným dátam. Odkazy uvedené nižšie identifikujú zdroj a dokumentáciu; presné požiadavky, schémy odpovedí, dostupné obdobia a licencie konkrétnych distribúcií musí Codex overiť pri prvom obmedzenom testovacom stiahnutí.

## Stav overenia
- **D** = oficiálna dokumentácia explicitne opisuje API/vektorovú službu/export, bez úspešne vykonaného stiahnutia dát v tejto rešerši.
- **P** = overený verejný dokument/produkt alebo katalóg, strojový prístup a konkrétna verzia ešte neoverené.
- **K** = relevantný kandidát, chýba overenie presného datasetu, granularity alebo dostupnosti.
- **B** = blokované/neoverené; nesmie sa tváriť ako funkčný adaptér. Licencia neznáma = nepublikovať surový vstup bez preverenia. Všetky položky majú technický stav **not_tested**.

## 1. Kľúčová zmena: STATdata, nie staré DATAcube

ŠÚ SR ukončil aktualizáciu súborov zo starej databázy DATAcube 15. 9. 2026. Staršia API aplikácia ostáva aktívna pre historické súbory, ale nová implementácia nesmie byť závislá od nej pre živé údaje. V novom STATdata sú dostupné exporty XLSX, CSV, JSON a XML.

- [STATdata](https://statdata.statistics.sk/public/ui/dc/domov/data-view)
- [Oficiálny prehľad databáz ŠÚ SR](https://slovak.statistics.sk/wps/portal/ext/Databases/)
- [STATdata príručka (PDF)](https://slovak.statistics.sk/wps/wcm/connect/c908237b-5d30-468b-b959-67fcc7b0d88a/Manual_STATdata.pdf?MOD=AJPERES), najmä strany 8–13 a 24: kód kocky, metadáta, dimenzie a filtrovanie.
- [Oficiálna Swagger dokumentácia](https://statdata.statistics.sk/public/api/dc/swagger-ui/index.html) – jej obsah nebolo možné v rešerši načítať.
- Dokumentované cesty operácií: `/opendata/cube/dataset/download-url` (URL na kompletný dataset) a `/opendata/cube/dataset/{dataCubePublicId}/rows/{rows}/columns/{columns}/context/{context}` (filtrovaný výstup).
- Nepredpokladaj HTTP metódu, base URL, query parametre, hodnoty dimenzií ani formu odpovede len podľa týchto ciest. Over z OpenAPI, pinni konkrétny kontrakt a až potom napíš klienta. Nezamieňaj identifikátor verejnej kocky a ID interného datasetu.

## 2. Matica zdrojov a mapovanie CZ → SK

| ID | Priorita/fáza | Pôvodný český zdroj / doména | Slovenský zdroj, doklad a prístup | Granularita, metriky a obdobie | Stav/obmedzenia |
|---|---|---|---|---|---|
| SK-01 | P0 / 1 | ČSÚ, územné číselníky | ŠÚ SR [RPJ / databázy](https://slovak.statistics.sk/wps/portal/ext/Databases/) – register priestorových jednotiek; doplnkovo [oficiálny zoznam obcí a častí obcí MV SR](https://www.minv.sk/swift_data/source/verejna_sprava/odbor_priestupkov/zoznam_obci_casti_obci.pdf) | Územné kódy, hierarchia kraj/okres/obec a ďalšie územné typy; historická platnosť | P; vyhľadať aktuálny strojový export, nespájať odlišné typy kódov bez crosswalku. |
| SK-02 | P0 / 1–2 | ČSÚ demografické bilancie | ŠÚ SR STATdata, kocka **om7101rr**, ročný počet obyvateľov podľa pohlavia a územia, identifikátor potvrdený v [príručke](https://slovak.statistics.sk/wps/wcm/connect/c908237b-5d30-468b-b959-67fcc7b0d88a/Manual_STATdata.pdf?MOD=AJPERES#page=9) | Obec, okres, kraj, SR; začiatok/koniec obdobia, pohlavie. Vyžiadať 2000–2025; len skutočne dostupné roky. | D; overiť definície, kľúče dimenzií, revízie a pokrytie. |
| SK-03 | P0 / 1–2 | ČSÚ prirodzený pohyb/migrácia | [STATdata, Obyvateľstvo](https://statdata.statistics.sk/public/ui/dc/domov/data-view/c2868864-a90d-47d4-b292-25491e4eacab?lang=sk); kategórie bilancie, narodenia, úmrtia, migrácia | Ročné živonarodenia, úmrtia, prisťahovaní, vysťahovaní; prirodzený a migračný prírastok; cieľ obec | P; konkrétne ID kociek a dostupné okresné/obecné roky objaviť z katalógu. Kocka om2801ms je za SR, nie náhrada obecnej série. |
| SK-04 | P0 / 1–2 | ČSÚ vek/pohlavie a kohorty | STATdata, bilancie podľa veku; historický kandidát om7005rr (nepotvrdený v novom rozhraní) | Vekové skupiny alebo jednotlivý vek, pohlavie, obec/okres podľa reálneho pokrytia; 2000–2025 ako požiadavka | K; pred projekciou overiť lokálnu granularitu, vekové kategórie, posledný vek, vek k referenčnému dátumu; bez detailu iba označené zjednodušené scenáre. |
| SK-05 | P0 / 1–2–5 | SLDB 2011/2021, RSO06 | ŠÚ SR [Štatistický lexikón obcí 2021](https://www.scitanie.sk/statisticky-lexikon-obci), dátové prílohy XLSX/CSV a metodika PDF; [SODB domy](https://www.scitanie.sk/domy/zakladne-vysledky), XLSX/CSV/JSON | ZÚJ/obce, časti obcí, ZSJ k 1. 1. 2021; obyvateľstvo, domácnosti, ekonomická aktivita, dochádzka, domy/byty; historické súhrny za mestá a vyššie úrovne 1970–2021 | D; nepredpokladať historickú sériu za všetky časti; kontrolovať zmeny územia a obývanosť, anonymizáciu. |
| SK-06 | P1 / 4 | MONITOR (obecné príjmy a výdavky) | MF SR [vybrané FIN 1-12](https://opendata.mfsr.sk/opendata/show/vybrane-udaje-z-vykazu-fin-1-12-za-obce-a-ich-rozpoctove-organizacie); [katalóg územnej samosprávy](https://opendata.mfsr.sk/opendata/category/212-statistika-uzemnej-samospravy) | Verejné XLSX distribúcie FIN 1-12 2015–2020 v konkrétnom zobrazenom datasete, ekonomická/funkčná klasifikácia; ďalšie roky vyhľadať | D; katalóg a metadáta môžu mať odlišné dátumy, nie je potvrdená plná aktuálna séria. Podmienka distribúcie označená „CC 4.0 international“ – presný typ overiť. |
| SK-07 | P1 / 4 | MONITOR hospodárenie/dlh | MF SR [dlh a dlhová služba miest a obcí](https://opendata.mfsr.sk/opendata/show/dlh-a-dlhova-sluzba-miest-a-obci-sr-k-ultimu-roka), [bilancia](https://opendata.mfsr.sk/opendata/show/strucna-bilancia-hospodarenia-obci-a-ich-rozpoctovych-organizacii) | XLS/XLSX, ročné; prepočet MF v metodickom rámci zákona 583/2004 Z. z.; identifikácia obce a účtovného rozsahu na overenie | D; zistiť najnovší skutočne dostupný rok pre každý súbor a nezamieňať ukazovatele dlhu s jednoduchým súčtom záväzkov. |
| SK-08 | P1 / 4 | UCJED, účtovné výkazy | [RÚZ Open API](https://www.registeruz.sk/cruz-public/home/api), RÚZ/DataCentrum | Účtovná jednotka (IČO), závierky, výkazy, prílohy, šablóny; JSON/niektoré prílohy PDF; inkrementy | D; zákonná prístupnosť dát, individuálne vs. konsolidované výkazy, účtovný subjekt nie je geografická obec. |
| SK-09 | P1 / 4 | RUD a daňové scenáre | [Zákon 564/2004](https://www.slov-lex.sk/ezbierky/pravne-predpisy/SK/ZZ/2004/564/), [NV 668/2004 – znenie od 1.1.2026](https://www.slov-lex.sk/ezbierky/pravne-predpisy/SK/ZZ/2004/668/20260101), [MF SR východiskové údaje a prognóza DPFO na rok 2026 (september)](https://www.mfsr.sk/files/archiv/89/obce_prognoza-sept2026.pdf) | Pravidlá s účinnosťou, národné menovatele, kritériá, prognóza rozdelenia pre obce; následne oddeliť skutočne prijaté príjmy | P; nikdy nepoužiť český RUD vzorec. Časovú verziu a všetky prílohy overiť pre každý výpočtový rok; prognóza nie je skutočnosť. |
| SK-10 | P1 / 5 | MOS/BVZ dokončené byty | STATdata [st2001rs](https://statdata.statistics.sk/public/ui/dc/domov/data-view/view/st2001rs?lang=sk), ročné dokončené byty, plus SODB SK-05 | Zásoba bytov, obývanosť a výstavba; presné ID série s obecnou granularitou zatiaľ nepotvrdené | D/K; st2001rs je doložený, nemožno mu pripísať obecnú granularitu bez metadát. Od 3. štvrťroka 2025 zmena zdroja Stav 3-04 → ŠRBDB, test porovnateľnosti. |
| SK-11 | P1 / 5 | RÚIAN hranice | GKÚ/ÚGKK [ZBGIS download](https://www.skgeodesy.sk/gku/produkty-sluzby/na-stiahnutie/zbgis.html) a [WFS ZBGIS](https://www.gku.sk/geoportal/sluzby/mapove-sluzby/wfs/wfs-zbgis/) | Administratívne hranice, polygóny, kód/názov; GPKG/SHP/GDB/CSV alebo WFS GML; dátum snapshotu | D; WFS 1.1/2.0, administratívne hranice CC BY 4.0; overiť k. ú./obec/ZSJ, identitu a dátum každej vrstvy. |
| SK-12 | P1 / 5–6 | VFR katastrálne parcely | ÚGKK [INSPIRE ukladacie služby](https://www.skgeodesy.sk/geoportal/inspire/ukladacie-sluzby/), WFS parcely C a E | Parcelné geometrie, dostupné atribúty podľa DescribeFeatureType; CC BY 4.0 označené na portáli | D; C/E odlišné registre, geometrie nemožno sčítať. Bez overeného inventára nehlásiť úplnosť; nezhromažďovať údaje vlastníkov. |
| SK-13 | P2 / 5 | VFR budovy a adresy | ÚGKK ZBGIS a INSPIRE; [katalóg otvorených dát](https://data.slovensko.sk/), register adries (kandidát) | Objekty/obrysy budov, adresy a funkcie podľa dostupných atribútov | K; presná vrstva, atribúty a licenčné podmienky nepotvrdené. Neodvodzovať počet bytov iba z geometrie budov. |
| SK-14 | P2 / 6 | NGÚP a lokálne ÚP | [ÚÚPV SR – portál územného plánovania](https://uupv.sk/portal-pre-uzemne-planovanie), dokumenty príslušnej obce, [Enviroportál EIA/SEA](https://www.enviroportal.sk/) | Územné plány, záväzné regulatívy, zmeny/doplnky, schválenie, rozhodnutia, PDF/mapy | P; procesný portál neznamená otvorené API plánov. Vyžadovať právne účinnú verziu, VZN a presné dátumy; EIA rozhodnutie nie je schválenie územného plánu. |
| SK-15 | P2 / 6 | VÚV povodňové vrstvy | [SVP mapové služby](https://www.svp.sk/povinne-zverejnovanie/), [MŽP metodika povodňových máp](https://minzp.sk/voda/ochrana-pred-povodnami/manazment-povodnovych-rizik/povodnove-mapy.html) | MPO/MPR, WMS a WFS, scenáre periodicity záplav a vybrané rizikové územia | D; chýbajúca mapa mimo mapovaného úseku nie je dôkaz neprítomnosti rizika; overiť licenciu a rozsah. |
| SK-16 | P2 / 6 | AOPK/ÚSES, pôda, ochrana | [ŠOP SR – chránené územia/stupne ochrany](https://data.slovensko.sk/datasety/145d3631-52d2-43ec-bf19-d4f38f77f310), WFS 2.0 katalogizovaný; [NPPC/VÚPOP BPEJ](https://www.vupop.sk/dokumenty/cennik_ps_2024.pdf), BPEJ ako kandidát | Ochranné vrstvy, kvalita pôdy a obmedzenia; BPEJ digitálne vektorové dáta môžu mať podmienky/cenu | D/K; dataset ŠOP výslovne informatívny, nie právny dôkaz; overiť ďalšie relevantné vrstvy a individuálne práva. |
| SK-17 | P2 / 6 | Ochrana pamiatok | [Pamiatkový úrad SR priestorové údaje](https://www.pamiatky.sk/online-sluzby/poskytovanie-udajov) | Vybrané registre WMS/WFS a GPKG; polygón/objekt podľa vrstvy | D; individuálne vrstvy, dátum a práva overiť, absenciu posudzovať len v rámci pokrytia. |
| SK-18 | P2 / 7 | Lokálne analytické moduly | [ŠGÚDŠ – staré banské diela](https://www.geology.sk/geoinfoportal/mapovy-portal/registre-geofondu/stare-banske-diela-a-banske-diela/), [mapa Geofond](https://app.geology.sk/geofond/sbd/) | Banské diela, odkazy na odborné podklady; ďalšie vrstvy zosuvov, environmentálnych záťaží vyhľadať v odborných registroch | P/K; riziko nevyvodzovať z blízkosti jediného bodu, chýbajúci záznam nie je bezpečnosť; overiť WFS/export a atribúty. |
| SK-19 | P2 / 7 | Zamestnanosť | [ÚPSVaR štatistiky](https://www.upsvr.gov.sk/statistiky.html?page_id=1247), [mesačné štatistiky 2026](https://www.upsvr.gov.sk/statistiky/nezamestnanost-mesacne-statistiky/2026.html?page_id=1500349) | XLSX/ZIP HTML; územná granularita v prílohách ešte na overenie, pozorované evidované UoZ | D/K; nezamieňať evidovanú nezamestnanosť s VZPS, meniace sa menovatele a metodika. |
| SK-20 | P2 / 3–4–7 | Audit zmlúv a opatrení | [CRZ](https://www.crz.gov.sk/), [mestské dokumenty Handlová](https://www.handlova.sk/) | Identifikátor zmluvy, dátumy, strany, hodnota a PDF; verejné obstarávania a faktúry samostatne | P; dokumentované verejné API nebolo potvrdené, uprednostni individuálne dokumenty alebo oficiálne distribúcie; zmluvná hodnota nie je výdavok či platba, chrániť osobné údaje. |

## 3. Konkrétne implementačné pokyny

### 3.1 Identita územia (prvá úloha)
- Handlová: obecný kód **513997** potvrdený v [zozname MV SR](https://www.minv.sk/swift_data/source/verejna_sprava/odbor_priestupkov/zoznam_obci_casti_obci.pdf#page=17) a [portáli verejnej správy](https://zastupitelstvo.egov.sk/sk/samosprava/detail/handlova); okres Prievidza, Trenčiansky kraj.
- Handlová, Morovno a Nová Lehota sú v zozname časti obce Handlová. Detailné identifikátory ČO/ZSJ/k. ú. získaj z RPJ a lexikónu 2021, nie z mien ani poradových čísiel v PDF. Nepriraďuj im samostatné ZÚJ kódy.
- **Povinná ochrana pred zámenou názvu Nová Lehota:** používateľ upozornil na reálnu zámenu fotografie s inou rovnomennou lokalitou. Ak názov znie Nová Lehota alebo Morovno, akceptuj záznam pre pilot iba po overení oficiálneho identifikátora daného územného typu a jeho nadradenej obce Handlová (513997), okresu Prievidza a príslušnej časovej platnosti. Samotný názov, podobnosť textu, výsledok vyhľadávania ani fotografia nie sú dôkazom identity. Pri nejednoznačnosti alebo chýbajúcom kóde záznam izoluj ako unresolved, nepouži ho v analýze a vypíš dôvod. Pridaj regresné testy: rovnomenná Nová Lehota s iným nadriadeným územím musí byť odmietnutá; správna časť obce Handlová musí prejsť až po preukázaní jednoznačného oficiálneho kódu. Použi syntetické konfliktné fixture bez vymyslených reálnych kódov.
- Municipality_key = country SK + official_code ako reťazec. Samostatná identita časti obce, ZSJ, katastra, účtovnej jednotky a časová platnosť. Over mapovanie hierarchie a historické zmeny.
- IČO mesta **00318094**, doložené na [archivovanej mestskej stránke](https://archiv.handlova.sk/o-handlovej.phtml?id_kat_for_menu=22541&id_kat_for_open=1774); pred finančnou analýzou revaliduj vo verejnom RÚZ. Nikdy nezamieňaj s kódom obce.

### 3.2 STATdata — prvý funkčný adaptér
- Prvá reálna skúška: om7101rr, Handlová 513997, 2021–2025, oba ukazovatele stavu obyvateľstva a pohlavie podľa metadát. Stiahni len úzky výrez; ak endpoint vracia download URL, validuj doménu a súbor. Over hlavičky, status, formát a presné dimenzie.
- Rozšír po úspechu na 2000–2025 alebo všetky dostupné definitívne roky a ďalšie 2 obce (napr. Prievidza a Bojnice ako technická skúška; nie automaticky porovnateľní peers).
- Vyhľadaj konkrétne kocky pre narodenia, úmrtia, prisťahovaných, vysťahovaných, vek/pohlavie. Vytvor registry datasetov s dokumentovanými dimenziami, jednotkami a granularity. Nepouži nesprávnu agregáciu za SR.
- Zachovaj pôvodné značky buniek: (-) jav nenastal, (D) dôverné, (.) nedostupné/nespoľahlivé, (x) nepoužiteľné; interpretovať podľa legendy konkrétnej kocky, iba preukázaný počet nula možno normalizovať na 0. Nikdy globálny replace všetkých značiek nulou.
- Ročná bilancia: P_end = P_start + narodenia - úmrtia + prisťahovaní - vysťahovaní + prípadné oficiálne zdokumentované korekcie. Rezíduum priznať, nezakrývať. Sčítanie 2021 má samostatný snapshot a prípadný metodický zlom, nie ďalší ročný stav bez overenia.
- Predbežný/incomplete rok 2026 striktne oddeliť od definitívnych ročných dát.

### 3.3 RÚZ — overená dokumentácia, nie ešte testovaná odpoveď
- Prvá skúška: `/api/uctovne-jednotky` s povinným `zmenene-od` a filtrom `ico=00318094` podľa [Open API](https://www.registeruz.sk/cruz-public/home/api). Použi dokumentovaný dátum dostatočne skoro na nájdenie subjektu, over formu reálneho výsledku. Z detail endpointov až potom získaj závierky a výkazy.
- Inkrementálny kurzor: dokumentované `pokracovat-za-id` a `max-zaznamov` (max. 10000). Deduplikuj, zohľadni revízie, príznak konsolidácie, obdobie od/do, menu a škálu, dostupnosť štruktúrovaných dát vs. príloh. Prílohy môžu mať SHA-256 digest.
- RÚZ nie je potvrdený kompletný ekvivalent FIN 1-12. Spoj MF datasety a záverečné účty po overení subjektu a rozpočtového rozsahu. Schválený/upravený/skutočný rozpočet, bežné/kapitálové/finančné operácie sa nesmú zamieňať.

### 3.4 Priestorové služby
Dokumentované endpointy (najprv GetCapabilities, potom DescribeFeatureType, následne malý bbox/test jednej obce, neveriť názvu vrstvy bez schémy):
- hranice: https://zbgisws.skgeodesy.sk/zbgis_administrativne_hranice_wfs/service.svc/get
- C: https://inspirews.skgeodesy.sk/geoserver/cp/ows?service=wfs
- E: https://inspirews.skgeodesy.sk/geoserver/cp_uo/ows?service=wfs
- povodňové ohrozenie WFS: https://mpt.svp.sk/gisserver/services/MPOMPR_III/MPO_III_WFS/MapServer/WFSServer?
- ŠOP stupne ochrany: https://www.sopsr.sk/geoserver/sz/sz_protection_degree/ows?service=WFS&version=2.0.0&request=GetCapabilities

Over CRS, axis order, jednotky plochy, objektové ID, validitu geometrie, stránkovanie, rozsah pokrytia, dátum a licenciu. Zjednotenie na vhodný metrický CRS pre Slovensko musí byť výslovne overené, nie automatické prebratie českého EPSG bez posúdenia. Web GeoJSON EPSG:4326. WMS je obraz, nie dôkaz dostupnosti vektorových údajov. Samostatne zaznamenaj accepted vs raw counts a conflicts. Neprekrývaj C + E pri súčtoch.

## 4. Konkrétne dokumenty pilotu Handlová 2040
| Dokument | Oficiálny odkaz | Účel / ďalšia validácia |
|---|---|---|
| Program rozvoja mesta 2022–2030 | [Mesto – program](https://www.handlova.sk/14480/prm-mesta-handlova-2022-2030), [PDF](https://www.handlova.sk/data/page/handlova.sk/14480/program-rozvoja-mesta-handlova-2022-2030.pdf) | Fáza 3: extrahovať každé overiteľné tvrdenie, rok, číslo, jednotku, zdroj, stranu; porovnať s oficiálnymi dátami rovnakého obdobia. Overiť dodatky a hodnotiace správy. Nehodnotiť presnosť podľa dnešných dát bez pôvodného referenčného roku. |
| Záverečný účet 2025 | [Mesto – záverečný účet](https://www.handlova.sk/zverejnovanie/detail/523730/zaverecny-ucet-mesta-za-rok-2025) | Obsahuje PDF účtu, čerpania k 31.12.2025 a hodnotiacej správy. Mesto uvádza schválenie 28.5.2026 ([oznámenie](https://www.handlova.sk/novinka/134945/zaverecny-ucet-mesta-handlova)). Vhodný krížový benchmark MF/RÚZ. |
| Územný plán | [UPD Handlová](https://www.handlova.sk/9236/uzemny-plan) | Grafická časť osobitne pre Handlovú/Morovno a Novú Lehotu. PDF nie je autoritatívna vektorová vrstva. Overiť aktuálny záväzný text, VZN, grafickú prílohu a dátum účinnosti. |
| Zmeny a doplnky č. 4 | [Enviroportál](https://www.enviroportal.sk/eia/detail/uzemny-plan-mesta-handlova-zmeny-doplnky-c-4), [rozhodnutie OÚ](https://www.handlova.sk/novinka/113655/rozhodnutie-okresneho-uradu-prievidza-strategicky-dokument) | Doklad o procese posudzovania; nepreukazuje schválenie ani účinnosť zmeny. Zatiaľ stav právnej účinnosti neoverený. |
| Územný kontext | [Základné fakty mesta](https://www.handlova.sk/fakty) | Opis urbanistických obvodov Morovno a Nová Lehota; historická/urbanistická charakteristika, nie náhrada štatistiky. |

## 5. Dátový kontrakt a testy (návrh, neprerábať CZ bez auditu)

Každý vstup má source_id, publisher, landing_url, najskôr overený download_url, dataset_id, parameters (bez tajomstiev), retrieved_at UTC, source_updated_at alebo null, reference_date/period, geography_type + official_id, raw_sha256, schema_version, license_label + rights_basis + redistribution_status, status, coverage a cestu v oddelenom cache. Normalizovaný záznam má metric_id, unit, value (null pri nedostupnosti), observation_status, period, definíciu a pointer na raw zdroj. Samostatný analytický manifest a execution.json podľa existujúcich kontraktov.

**Povinné negatívne testy:** chýbajúce a dôverné hodnoty vs. nuly, zmena vstupnej schémy, duplicitný kód a názov, nedostupný server, stránkovanie, čiastočné pokrytie, konflikt časových verzií, zmenené hashe, štatistický zlom, odlišná jednotka, nesprávna územná granularita, nekompatibilita ČO/ZSJ a obce. Použi syntetické fixture explicitne označené ako testovacie. Žiadne citlivé informácie, raw rozsiahle súbory a cache v Gite. Offline opakovanie musí použiť pripnuté vstupy a vrátiť zhodné normalizované dáta.

## 6. Odporúčané poradie (šetriť limit Codex)
1. **Fáza 0:** prečítaj tento podklad pri časti 0.4; technicky validuj len zdroje potrebné pre audit, skontroluj baseline, zdokumentuj nedostatky. Nezačínaj adaptáciu bez povolenia.
2. **Fáza 1A:** resolver SK územných ID (SK-01 a SK-05); Handlová ako regresný fixture, odlišné územné typy.
3. **Fáza 1B:** STATdata discovery a om7101rr (SK-02), obmedzené live overenie a offline replay, testy; zatiaľ bez prognóz.
4. **Fáza 1C:** demografické bilancie a SODB (SK-03 až SK-05), údaje za časti len tam, kde existuje priame pozorovanie.
5. Ostatné moduly podľa pôvodného plánu fáz 2–9; RÚZ/MF, priestor, právne pravidlá a lokálne dokumenty pripravuj po jednotlivých adaptéroch. Nevykonávať all-domain live run pred validáciou závislostí.

**Prompt pre Codex po schválení fázy 1:** „Prečítaj docs/CODEX_PHASE_0.md, docs/sk/SOURCE_RESEARCH_2026-12-17.md a auditné výstupy fázy 0. Implementuj iba prvý schválený SK adaptér (1A). Zachovaj CZ regresie, over oficiálne zdroje, evidenciu, statusy, hash a offline replay; ak zdroj nefunguje, ulož reprodukčný checkpoint a nevymýšľaj dáta. Vo finále uveď testy, commit SHA, pokrytie, blokované položky. Ďalšiu podfázu nezačni.“

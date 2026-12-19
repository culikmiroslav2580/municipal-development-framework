## Fáza 6 · 19. 12. 2026

[Územný plán a kapacita](PHASE_6_CAPACITY.md) · Dátový stav PARTIAL.
VZN 1/2013 a dve lokality s historickým návrhom 142 bytov.
Aktuálna účinnosť celého plánu, priestorové obmedzenia a disponibilné
byty neoverené; porovnanie s celkovým dopytom 2040 nedostupné.
PR #7 a #8 zlúčené. Fáza 7 nezačala.

## Fáza 5 · pracovná vetva z main f240295d · 19. 12. 2026

[Kontrola bývania a priestoru](PHASE_5_HOUSING.md) nad 40 pripnutými
vstupmi. Historické počty, tri katastrálne územia, oddelené registre C/E,
135 podmienených výpočtov. Stav dát PARTIAL. Čaká na potvrdenie ročnej
výstavby za obec, metodických zmien a podmienok šírenia vrstiev.
Fáza 4 ostáva v samostatnom PR. Fáza 6 nezačala.

# Projektový checkpoint · fáza 0

Dátum auditu a uzavretia 17. 12. 2026. **FÁZA 0 UZAVRETÁ S VÝNIMKOU (ACCEPTED_WITH_EXCEPTIONS).** Vlastník schválil pokračovanie do 1A bez historických českých dát: slovenský projekt potrebuje prenositeľné jadro, nie produkčné české vstupy. Pôvodný technický stav auditu bol PARTIAL; neuskutočnené kontroly zostávajú explicitne zaznamenané, neoznačujú sa ako PASS.

| Údaj | Stav |
| --- | --- |
| Fork | `culikmiroslav2580/municipal-development-framework` |
| Pracovná vetva | `phase-0-technical-audit` |
| Východiskové SHA forku | `f7e9276bae00d12d38626aa01c71fa961f62ea23831ef52573846cb6110dbc7b` |
| Spoločný základ | `0083800e1789c33d8b5bf1e4f27a0ad6a8bb495ba0f4c5c7953e9eab85666296` |
| Porovnané SHA upstreamu | `870cf5da79024c7ccebd0af789329dcb6ccc4399c875d5059acd1ae1426ab4d5` |
| Zmeny tejto vetvy | Šesť dokumentov v `docs/sk/`. Existujúci výskumný podklad, atribúcia, licencie, kód, české workflowy a kontrakty sú zachované. |
| Inštalácia a nástroje | **PASS**. Python 3.12.14, pip 25.0.1. Základ, štyri rozšírenia, importy, `pip check`, `municipal-framework --help` a Ruff s kódom 0. |
| Úplné testy | **PASS**. `python -m pytest` → 282 prešlo, 0 zlyhalo, 0 preskočených, kód 0. Trvanie 20 min 59 s. |
| Dokumentované offline overenie | **PASS**. Pripravená šablóna so syntetickými pripnutými vstupmi prešla analýzou, identickým replay aj generovaním lokálneho review kandidáta. Extrakcia z pripnutého syntetického CZ textu potvrdila dve tvrdenia na strane 1. |
| Reálny pôvodný český príklad | **WAIVED (pôvodne BLOCKED)**. Telč offline, kód 2: `Cannot identify municipality: Source has no verified cached object`. Pôvodný archív vstupov Mohelnice chýba. |
| Pilotné územia | ZBGIS doložil Handlovú `513997` a hierarchiu. SODB a mesto doložili Morovno a Novú Lehotu ako časti Handlovej. Detailné kódy a platnosť častí zostávajú otvorené. |
| Dokumentácia | [Audit](PHASE_0_AUDIT.md) · [Dátové zdroje](DATA_SOURCE_MATRIX.md) · [Architektúra](ARCHITECTURE_DECISIONS.md) · [Pilot](HANDLOVA_2040_PILOT.md) · [Plán](ROADMAP.md) |

## Otvorené položky a nasledujúca práca

- Replay pôvodného českého prípadu potrebuje datovaný archív alebo cache od vlastníka historického runu. Presný offline príkaz a chybové hlásenie sú v audite.
- Rozsah fázy 1A je schválený vlastníkom; implementuj návrh kontraktu `territory/1.0.0` podľa [zadania 1A](../CODEX_PHASE_1A.md). Získať datovaný výrez územného registra, kódy a časovú platnosť pre obe časti, zachovať typy a rodiča. Doplniť regresiu rovnomennosti Novej Lehoty (doložený konflikt v lexikóne) a prípad chýbajúceho oficiálneho identifikátora.
- Pred 1B dohľadať povolený verejný prístup k metadátam kocky STATdata a potvrdiť presné dimenzie a coverage. Dokumentovaný dotaz na `om7101rr` vrátil HTTP 403. Po schválení skúsiť iba reprodukovateľný výrez Handlovej 2021–2025.
- Overiť práva pre každú konkrétnu distribúciu, najmä neúplný štítok FIN 1-12, práva pri neskoršom publikovaní vrstiev, PDF výňatkov a obnoviteľných exportov. Pre slovenské podielové dane samostatne preveriť datované právne znenie a národné vstupy.
- Oddelene posúdiť aktualizáciu upstreamu a prípadnú validačnú správu pre nevyplnenú vzorovú šablónu. Prípadné preberanie upstream zmien vyžaduje opakovať baseline.

Fáza 1A je schválená na implementáciu. STATdata HTTP 403 zostáva otvorené pre fázu 1B, nie je podmienkou začatia 1A. Pôvodné české testy a kontrakty sa zachovajú. Fázy 1B a ďalšie čakajú na výslovný pokyn vlastníka. Historický český replay sa nebude vykonávať ako podmienka slovenskej adaptácie.

## Fáza 1A · checkpoint implementácie (PASS)

Implementačná vetva `phase-1a-sk-territory` vychádza z `c38be31cedac7e3fba5c3a19fb9447af62f135b0ab0982274d6290c99aa2b5c2`. Kontrakt je v commite `e8ed527`, prvá integrácia v `34d41ad`, overené adaptéry a regresie v `d5c39b3`.

Cielené kontroly, Ruff, inštalácia, CLI, živý atribútový výrez ZBGIS, pripnutý import REGPJ s lexikónom a offline replay prešli. Úplná regresia nainštalovaného balíka prešla s kódom 0. Prešlo 299 testov, 0 zlyhalo a 0 bolo preskočených. Trvanie 20 min 11 s. Výsledky, vstupné hashe a presná reprodukcia sú v [správe fázy 1A](PHASE_1A_TERRITORY.md).

Pokrytie zdrojov je čiastočné. REGPJ dokladá kódy a nadradenosť obce Handlová a odlišuje katastrálne územia a ZSJ. Lexikón dokladá mená a nadradenosť častí Morovno a Nová Lehota. Ich vlastné oficiálne kódy a historická platnosť sú otvorené. Fáza 1B čaká na schválenie.

## Uzavretie fázy 1A a schválenie fázy 1B · 17. 12. 2026

**FÁZA 1A UZAVRETÁ (ACCEPTED_WITH_LIMITATIONS).** Vlastník schválil zlúčenie implementácie z PR #2. Technický checkpoint PASS (299/299 testov vrátane 17 nových) je zachovaný. Rozsah dát ostáva čiastočný: Handlová 513997 overená; Morovno a Nová Lehota pri Handlovej majú doloženého rodiča, ale kód a platnosť časti obce ostávajú unresolved. Kódy ZSJ a katastrálnych území sa nesmú používať namiesto kódu časti obce. Historické hranice ani celoslovenské aktuálne pokrytie sa tým nepotvrdili. Nejasné práva redistribúcie, karanténa konfliktov ZSJ a nedostupnosť ďalších zdrojov zostávajú v evidencii.

**FÁZA 1B SCHVÁLENÁ NA IMPLEMENTÁCIU.** Postupuj podľa [CODEX_PHASE_1B.md](../CODEX_PHASE_1B.md) z aktuálneho main. Rozsah: STATdata a ročný stav obyvateľstva, pilot Handlová 2021–2025, pozorovací kontrakt a reprodukovateľný import. HTTP 403 zostáva blocker na overenie verejnej cesty, nie dôvod na obchádzanie prístupu. Pohyb, vek a SODB ostávajú pre 1C; prognózy pre 2. Ďalšie fázy vyžadujú samostatné schválenie.

Legislatívny monitoring (financovanie sociálnych služieb, kultúrne licencie a ďalšie zmeny) je kandidát na neskorší modul; nie je rozsahom 1B.

## Fáza 1B · checkpoint implementácie

Vetva `phase-1b-sk-population` vychádza z `596c13ca5f677873bb277afa86cdd9f52b88945acd11f80c2d4cfcc0aca08c99`. Pozorovací kontrakt je v `fa741a5`, import a CLI v `12abd78`, testy v `f35f8f5` a kontrola celkového stavu a vstupného rozsahu v `b1dceae`.

**PARTIAL pre reálne dáta.** ŠÚ SR v rozhraní STATdata potvrdil kocku `om7101rr` a pre obce zobrazil rozsah 2025. Metadátové požiadavky API vrátili HTTP 403 a interakcia s filtrom oficiálneho exportu vypršala. K dispozícii je 0 overených buniek za 0 z 5 požadovaných rokov. Na reálny import treba malý oficiálny export s kódmi, metadáta, legendu a datovaný dôkaz územného mapovania. Pripnutý syntetický import aj byte-identický offline replay prešli.

Inštalácia, Ruff, CLI help a 18 cielených testov prešli. Úplná regresia nainštalovaného balíka skončila s kódom 0. Prešlo 317 testov, 0 zlyhalo a 0 bolo preskočených. Trvanie 25 min 11 s. Presné požiadavky, zdroje, hashe, kontrakt a postup manuálneho exportu uvádza [správa fázy 1B](PHASE_1B_POPULATION.md). Fáza 1C čaká na schválenie.

## Uzavretie technickej fázy 1B a schválenie 1C · 17.12.2026

**FÁZA 1B TECHNICKY UZAVRETÁ (ACCEPTED_WITH_DATA_LIMITATIONS).** Vlastník schválil zlúčenie PR #3. Technická regresia Codexu 317/317 (18 nových testov), syntetický deterministický replay a importný kontrakt ostávajú zachované. Reálne dátové overenie STATdata zostáva PARTIAL, 0/5 rokov a 0 importovaných buniek, HTTP 403. Bez dodatočného dôkazu sa stav nezmení na PASS.

Alternatívne oficiálne publikované mestské údaje sú doložené v [doplňujúcej rešerši](HANDLOVA_DEMOGRAPHY_SOURCES.md): 5/5 ročných stavov 2021–2025 a 1.1.2026, podľa pohlavia, plus úplné mestské bilancie za 2023 a 2025. Ide o manuálne overené publikované hodnoty, nie zatiaľ pripnutý import. Mestská evidencia, ŠÚ SR a SODB sa vedú ako samostatné série. Zistené konflikty 2024 a SODB 2021 sa evidujú; historická identita a práva distribúcie ostávajú podmienkou importu.

**FÁZA 1C SCHVÁLENÁ.** Postupuj podľa [CODEX_PHASE_1C.md](../CODEX_PHASE_1C.md): reálny mestský import, pohyb obyvateľstva, vek, SODB, bilančné kontroly a regresie. Prognózy do 2040 patria fáze 2 a zatiaľ nie sú schválené.

## Fáza 1C · checkpoint implementácie

Vetva `phase-1c-sk-demography` vychádza z `1794f6d5be883be6b30bc454579d2427ec6a62fd3853387370d70866e4f0e79e`. Originály a selektory sú v `cfdafb6`, kontrakty a analytické kontroly v `166155d`, pokrytie regresiami od `140846d`.

**PARTIAL pre plný dátový rozsah.** Reálny mestský import potvrdil 5/5 období 2021–2025 aj stav k 1.1.2026. Úplná porovnateľná bilancia je doložená pre 2023 a 2025 (−197 a −165, rezíduá 0). SODB dokladá tri vekové skupiny 2021 a celok 16 199. Konflikty vydaní sa zachovali, nedostupné roky primárnej série a nejednoznačné vekové bunky zostali explicitné. Štátne kocky toku a podrobného veku sa nepodarilo potvrdiť. Dva reálne offline behy sú byte-identické. Pre fázu 2 chýbajú doložené kohortné vstupy, história hraníc a dlhšia kompatibilná bilancia. Fáza 2 čaká na schválenie. [Správa a reprodukcia](PHASE_1C_DEMOGRAPHY.md)

Inštalácia, Ruff, oba príkazy help, reálny offline smoke a cielené testy prešli. Úplná regresia nainštalovaného balíka skončila s kódom 0. Prešlo 330 testov vrátane 13 nových, 0 zlyhalo a 0 bolo preskočených. Trvanie 20 min 59 s.

## Uzavretie fázy 1C a schválenie fázy 2 · 17.12.2026

**FÁZA 1C UZAVRETÁ (ACCEPTED_WITH_DATA_LIMITATIONS).** Vlastník schválil zlúčenie PR #4. Regresia Codexu 330/330, reálny import a dva byte-identické offline replay ostávajú zachované. 123 pozorovaných buniek vrátane opakovaných meraní, 20 školských vekových buniek v karanténe. Mestská bilancia 2023/2025 má rezíduum 0; roky 2021/2022/2024 zostávajú v hlavnej porovnateľnej sérii nedostupné. SODB 2021 je oddelený od mestského evidenčného stavu. STATdata výrezy, podrobný vek a historická kontinuita hraníc zostávajú otvorené. Kódy častí Morovno 406338 a Nová Lehota 406867 sú doložené iba snapshotom SODB Lexikón IV 2021; nejde o overenie súčasnej alebo historickej platnosti. Nezamieňať s obcou 506311.

**FÁZA 2 SCHVÁLENÁ.** [CODEX_PHASE_2.md](../CODEX_PHASE_2.md). Pilot Handlová 2040: agregátne podmienené scenáre celku, retrospektívny holdout, porovnateľnostné a bilančné kontroly, explicitná neistota a pripravenosť vekových modelov. Navrhovaný otvárací stav 1.1.2026 je 15595 podľa ročnej mestskej správy, iba po overení pripnutého vstupu a s jasnou definíciou. Kohorty a dopyt po službách sa nemodelujú ako skutočné prognózy bez potrebných vstupov. Už existujúci reálny import sa má opakovať alebo reprodukovať z oficiálnych zdrojov, nie nahradiť syntetikou. Fáza 3 a ďalšie vyžadujú osobitné schválenie.

## Fáza 2 · checkpoint D · 18.12.2026

[Handlová 2040, reprodukcia, zdroje, neistota a testy](PHASE_2_PROJECTION.md).
Technické overenie PASS, Python 3.12.14, 334/334, Ruff, dva bajtovo zhodné
offline výstupy aj nezávislá obnova výrezu 1C po zmene troch HTML.
Dátová a metodická pripravenosť PARTIAL. K 1.1.2040 podmienene 13 467,
13 285 alebo 12 837 osôb pri pevnom území. Historické hranice sú neoverené.
Retrospektíva má iba dva ciele. Toky sú ilustračné, kohorty nedostupné.
Odborné posúdenie, práva publikácie a rozhodnutie vlastníka ostávajú otvorené.
Fáza 3 nezačala.

## Uzavretie fázy 2 a schválenie fázy 3 · 18.12.2026

**FÁZA 2 UZAVRETÁ (ACCEPTED_WITH_METHODOLOGICAL_LIMITATIONS).** Vlastník schválil zlúčenie PR #5. Technický checkpoint 334/334 je výsledok hlásený Codexom; dátová a metodická pripravenosť zostáva PARTIAL. Scenáre sú podmienené, nie garantované prognózy; kohortné výsledky nie sú dostupné, územná kontinuita nie je overená a retrospektívna validácia má iba dva ciele. Nezávislé odborné posúdenie a práva publikácie zostávajú otvorené.

**FÁZA 3 SCHVÁLENÁ.** Pokračovať podľa [CODEX_PHASE_3.md](../CODEX_PHASE_3.md), zachovať existujúcu lokálnu prácu a vykonať ohraničený audit strategického dokumentu Handlovej. Fáza 4 nie je schválená.

## Fáza 3 · checkpoint D · 18.12.2026

[Strategický audit Handlovej](PHASE_3_STRATEGY_AUDIT.md) má 17 záznamov a tri
opatrenia zo zverejneného PRM 2022–2030. Správa mesta potvrdzuje schválenie
programu. Presné uznesenie, úplný inventár dodatkov a ročné vyhodnotenia
aktuálneho PRM ostávajú otvorené. Dôkazový stav je PARTIAL. Modul overuje
piny a strany offline. Dva reálne behy sú bajtovo zhodné. Python 3.12.14,
342 testov prešlo vrátane baseline 334, Ruff bez nálezov.

## Uzavretie fázy 3 a schválenie fázy 4 · 19.12.2026

**FÁZA 3 UZAVRETÁ (ACCEPTED_WITH_EVIDENCE_LIMITATIONS).** Vlastník schválil zlúčenie PR #6 vrátane opravy 1868891. Technický checkpoint podľa Codexu: Ruff PASS, 16/16 cielených a 350/350 úplných testov, syntetický deterministický replay; nezávislé spustenie sa nevykonalo. Metóda 1.0.1 oddeľuje aktuálne slovné závery od manual_finding. Pôvodný reálny audit 17 záznamov a troch opatrení, dva identické reálne behy a ich hashe patria metóde 1.0.0; po oprave sa neopakovali. Dôkazový stav ostáva PARTIAL: ide o výberovú vzorku, nie úplný audit; schvaľovacie uznesenie, väzba PDF na schválenú prílohu, dodatky, ročné vyhodnotenia, nezávislá odborná recenzia a práva publikácie zostávajú otvorené.

**FÁZA 4 SCHVÁLENÁ.** Postupuj podľa [CODEX_PHASE_4.md](../CODEX_PHASE_4.md) z aktuálneho main. Pilot Handlová: účtovná identita, reálny rozpočtový import, bilancia a dlh, podielové dane s historicky účinnou metodikou, podmienené finančné scenáre. Priorita: najprv jeden overený uzavretý rok, potom rozšírenie. Nevytvárať právne verdikty ani projekcie z nedoložených údajov. Fáza 5 nie je schválená.

## Fáza 4 · finančný pilot Handlovej · 19. 12. 2026

Vetva `phase-4-sk-finance` od `fc97398`. [Správa a reprodukcia](PHASE_4_FINANCE.md).
**Metóda v2** · Python 3.12.16, nainštalovaný balík, 379/379 testov
vrátane 29 finančných, Ruff bez nálezov. ME03 vyžaduje dve kontroly.
**Dátovo PARTIAL** pre účty 2021–2025. Z 242 peňažných buniek a 70 kontrol
vyplýva jeden rozdiel −14 619 € v schválenom medzisúčte na s. 9 účtu 2025.
Z ôsmich percent sa líšia dve (95,6 % oproti 95,0 % a 100,9 % oproti 100,8 %).
Výpočet overený na 16 vstupoch. Úplný replay vyžaduje pôvodné kontakty
mesta a záznam RÚZ alebo preskúmanie ich nových vydaní.
Overiť u mesta, doplniť nezávislé výkazy MF, výnimky dlhu a podklady
k mesačnému rozdeleniu DPFO. Citlivosti 2040 sú podmienené.
Čaká na posúdenie vlastníkom. Fáza 5 nezačala.

## Fáza 7 · modul trhu práce · 19. 12. 2026

[Správa, zdroje, výsledky a reprodukcia](PHASE_7_LABOUR.md).
12/12 mesiacov 2025, 52 obcí okresu Prievidza, dva zhodné offline
výsledky a kontrola 1 248 PDU v oboch tabuľkách. Handlová v decembri
727 UoZ, 638 disponibilných UoZ v PV, PDU 6,17 %, súhrn obcí
okresu 4,28 %. PASS pre ohraničený modul. Ďalšie domény ostávajú
otvorené a fáza 6 ostáva PARTIAL.

## Fáza 7 · banské diela a geologické podmienky · 19. 12. 2026

PR #10 a #11 zlúčené. [Dokumentárny a priestorový audit](PHASE_7_MINING.md).
Overená hranica a rozhodnutie OÚ z 29.7.2025; MŽP SR v stanovisku
uvádza dve ložiská uhlia, staré banské diela, dve evidované sanované
záťaže, zosuvy a radónové podmienky. Priamy dotaz 0/4 vrstiev
(HTTP 503), dvojitý reprodukovateľný offline beh, priestorové metriky
null. Syntetické kontroly importu a prienikov, bez odvodzovania
bezpečnosti územia. Modul zostáva dátovo PARTIAL.

## Fáza 8 · interaktívny portál · 19. 12. 2026

PR #12 zlúčené. [Správa a reprodukcia portálu](PHASE_8_PORTAL.md).
Statický portál Handlová 2040 pripravený ako PUBLICATION_CANDIDATE.
Dátovo PARTIAL (kapacita, geológia, ďalšie zdrojové medzery).
Vercel konfigurácia pripravená, bez nasadenia. Browser akceptácia
a nezávislá recenzia a schválenie vydania ostávajú otvorené.

## Fáza 8 · produkčné nasadenie · 19. 12. 2026

PR #13 zlúčené. [Handlová 2040](https://handlova-2040.vercel.app/) je
produkčne nasadená. Desktopové zobrazenie všetkých ôsmich stránok a
interaktívne ovládanie overené. Browser akceptácia v CI PASS: 24
vykreslení na mobile/tablete/desktope (390/768/1440), dotyk, offline
bez JS a tlač. Regresné testy: 443 PASS. Fáza 9 zostáva otvorená.

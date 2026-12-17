# Handlová 2040 · šablóna pilotného profilu

Verzia návrhu 0.1.0. Profil patrí do samostatného projektu mesta. Pracuje s cieľovým horizontom 2040 a s identitami, zdrojmi a scenármi, ktoré treba ešte verifikovať.

## Územný rozsah a dôkazy

| Entita | Typ a nadradenosť | Stav overenia |
| --- | --- | --- |
| Handlová | Mesto/obec v okrese Prievidza, Trenčiansky kraj. Obecný kód `513997`. ZBGIS vrátil kód okresu `307` a kód kraja `3` v číselníkoch svojej vrstvy. | Potvrdené mestom aj ZBGIS (objekt aktualizovaný 30. 6. 2026). Aktualizácia objektu nerozhoduje o historickej účinnosti hranice. [Fakty mesta](https://www.handlova.sk/fakty) · [ZBGIS overenie](DATA_SOURCE_MATRIX.md#územná-identita) |
| Nová Lehota | Mestská časť Handlovej v okrese Prievidza podľa mesta. Identita ČO/ZSJ/k. ú. sa eviduje podľa príslušného registra. | Mesto a lexikón SODB potvrdili typ a nadradenosť. Lexikón má pod časťou aj rovnomennú ZSJ. Oficiálny detailný kód, historická platnosť a ročný časový rad `unavailable`. [Mesto](https://www.handlova.sk/9135/mestska-cast-nova-lehota) · [Lexikón IV](https://www.scitanie.sk/statisticky-lexikon-obci) |
| Morovno | Mestská časť Handlovej v okrese Prievidza podľa mesta. Identita ČO/ZSJ/k. ú. sa eviduje podľa príslušného registra. | Mesto a lexikón SODB potvrdili typ a nadradenosť. Lexikón má pod časťou aj rovnomennú ZSJ. Oficiálny detailný kód, historická platnosť a ročný časový rad `unavailable`. [Mesto](https://www.handlova.sk/9134/mestska-cast-morovno) · [Lexikón IV](https://www.scitanie.sk/statisticky-lexikon-obci) |
| Účtovná jednotka mesta | Kandidát IČO `00318094` doložený v podklade. Väzbu na obec doložiť samostatne. | Mestská stránka odkazuje na záznam s týmto IČO. Archív pri audite zobrazil verifikačnú bránu, detail z RÚZ ešte treba potvrdiť. [Mesto](https://www.handlova.sk/fakty) · [RÚZ](https://www.registeruz.sk/cruz-public/home/api) |

Lexikón rozlišuje ZÚJ Handlová a rovnomennú časť obce. Tiež priamo dokladá inú obec Nová Lehota v okrese Nové Mesto nad Váhom. Poradové čísla lexikónu sa využijú iba ako selektory zdroja, zatiaľ v ňom chýba overený crosswalk na kódy častí. Pri Novej Lehote a Morovne vyžadovať oficiálny identifikátor konkrétneho typu územia, zhodnú nadradenú obec, okres a platnosť k referenčnému dátumu. Pri chýbajúcom alebo spornom identifikátore izolovať záznam ako `unresolved` s dôvodom. Meno, fotografia a poradové číslo v dokumente slúžia nanajvýš ako podnet na vyhľadanie. Overiť, či časti tvoria úplný, neprekrývajúci sa rozklad pre konkrétny údaj. Bez priameho pozorovania sa hodnota časti označí `unavailable`. Vo fáze 1 má negatívny test odmietnuť rovnomennú Novú Lehotu s inou nadradenosťou a pozitívny test prijať správnu časť až po overení jednoznačného kódu a platnosti. Syntetické konfliktné fixture musia byť zreteľne označené.

## Polia profilu

| Pole | Navrhovaná hodnota alebo podmienka |
| --- | --- |
| `profile_id`, `country`, `focus` | `handlova-2040`, `SK`, overený objekt obce s krajinou, registrom, typom, kódom, hierarchiou, platnosťou a dôkazom podľa [ADR](ARCHITECTURE_DECISIONS.md). |
| `parts`, `comparison_geographies` | Nová Lehota a Morovno ako samostatné typované entity. Pred výpočtom peers vybrať doložené obce podľa východiskovej veľkosti, administratívnej roly, sídelnej štruktúry, hospodárskeho kontextu a spoločných rokov. Každý člen, vylúčenie, menovateľ a coverage sú doložené. Prievidza a Bojnice sú kandidáti pre technickú skúšku zdroja. |
| `observation_window`, `opening`, `scenario_end` | Žiadané roky 2000–2025. Použiť skutočne dostupné úplné a porovnateľné roky. Otvárací stav z posledného definitívneho overeného roka s kohortami, jeho dátum a mostík k základni doložiť. Predbežný rok 2026 uchovať oddelene. Všetky scenáre do 2040 alebo do kratšieho spoločného overeného horizontu. |
| `scenarios` | Kandidáti sú referenčná reprodukcia zachovania pozorovaných mier, nižšia a vyššia čistá migrácia, nulová čistá migrácia pre citlivosť. Pred spustením dokumentovať samostatné rády príchodov a odchodov, plodnosť, prežívanie, vekové profily, historický interval a zdôvodnenie. Podmienené scenáre držať oddelene od rozhodnutí a pozorovaní. |
| `source_inventory`, `evidence` | Zdroj/dataset, definícia, jednotka, dátum a verzia, platnosť územia, presný selektor, SHA-256, práva distribúcie, transformácia/výpočet a dôkazové ID. Evidence register, výstupný inventár, analytický checkpoint a execution metadáta podľa verzie. |
| `validation` | Overiť úplnosť a jedinečnosť identity, jednotku, menovateľ, školskú/účtovnú a územnú granularitu, bilanciu a zhodu rokov. Priznať rezíduá, chýbajúce roky, potlačené bunky a metodické zlomy. Nepublikovať neoverené hodnoty. Validačný a publikačný stav sledovať oddelene. |

## Požadované dáta a dokumenty

- Pre demografiu treba ročný stav na začiatku a konci, narodenia, úmrtia, príchody, odchody, oficiálne korekcie, vek a pohlavie, kohortový otvárací stav, sčítacie snapshoty a predpoklady modelu. [SK-01 až SK-05](DATA_SOURCE_MATRIX.md)
- Pre financie treba schválené, upravené a skutočné príjmy a výdavky, finančné operácie, záväzky a metodický dlh, účtovný rozsah, euro a cenová báza. Právna verzia predpisov a DPFO osobitne. [Záverečný účet 2025](https://www.handlova.sk/zverejnovanie/detail/523730/zaverecny-ucet-mesta-za-rok-2025)
- Pre bývanie a priestor treba obývané a celkové byty, domácnosti, dokončenia a úbytky, geometrie hraníc, kataster, budovy, plán a regulatívy, ochranné a povodňové vrstvy. Plánová mapa, text, schválenie a VZN sa pinujú samostatne. [Územný plán](https://www.handlova.sk/9236/uzemny-plan) · [Proces ZaD č. 4](https://www.enviroportal.sk/eia/detail/uzemny-plan-mesta-handlova-zmeny-doplnky-c-4)
- Pre audit stratégie treba program 2022–2030, dodatky, hodnotiace správy, rozpočtové podklady a súvisiace zmluvy. Pre každé tvrdenie alebo opatrenie uchovať stranu, verziu, obdobie, indikátor, podklady a nezávislé overenie. [Program rozvoja](https://www.handlova.sk/14480/prm-mesta-handlova-2022-2030)

## Umiestnenie a preberanie

V consuming workspace `handlova-2040/` držať profil a schválené konfigurácie vedľa `sources/` (inventár a práva), `inputs/` (pripnuté normalizované vstupy), `runs/` (deterministické výstupy), `review/` (reprodukcie, nezávislé posúdenie, AI interpretácie a ľudské verdikty) a lokálnej cache originálov. Uchovať private materiály mimo verejnej distribúcie. Pri schvaľovaní scenára alebo publikácie preukázať presné identity a verzie, rozsah platnej evidencie a zdrojové práva jednotlivých reprezentácií.

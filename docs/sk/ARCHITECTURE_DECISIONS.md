# Návrh slovenskej vrstvy

Verzia návrhu 0.1.0, fáza 0, na schválenie pred implementáciou. Východiskové kontrakty a testy sú v [technickom audite](PHASE_0_AUDIT.md).

## ADR-01 · Krajinné adaptéry

Navrhované umiestnenie je `municipal_framework/sk/` vedľa `cz/`. Slovenský resolver území, klienti, mapovanie zdrojových formátov a validačné pravidlá jednotlivých sád patria do SK vrstvy. Prvé rozhranie fázy 1 bude pracovať s explicitne zvolenou krajinou. Jeho presný vstup a spôsob sprístupnenia sa schvália pred vývojom. Existujúce CZ príkazy, argumenty, profil 1.0.0, katalógy, reporty, fingerprinty a uložené checkpointy zachovajú dnešnú cestu. Prípadný dispatch na hranici CLI pribudne až po regresnom overení nainštalovaného balíka.

Alternatíva – podmienky `if SK` vo všetkých CZ workflowoch – rozširuje počet kombinácií a vnáša riziko použitia českých implicitných predvolieb. Samostatný fork výpočetných jadier by vyžadoval dvojitú údržbu. Prevezmú sa iba preukázateľne prenosné aritmetické funkcie, integrita a evidenčné mechanizmy, s testami na porovnateľných definíciách.

## ADR-02 · Identita a dátový kontrakt

Návrh `territory/1.0.0` a `observation/1.0.0` verziuje normalizovanú výmenu pre nové SK runy. Schéma a presné enumerácie sa schvália vo fáze 1.

| Záznam | Povinné údaje | Validačná hranica |
| --- | --- | --- |
| Územie | `country` ISO 3166-1 alpha-2, `registry`, `territory_type`, `official_id` ako reťazec, názov, typovaná nadradená identita, `valid_from`/`valid_to`, verzia registra a dôkaz | Kľúč obsahuje krajinu, register, typ, kód a verziu/platnosť. Rodič musí existovať pre dané obdobie. Samostatné číselníky pre obec, okres, kraj, časť obce, ZSJ, katastrálne územie a účtovný subjekt. Pomocný názov neslúži na join. Nejednoznačné, chýbajúce a konfliktné identity sa izolujú. |
| Zdroj a vydanie | `source_id`, vlastník, dataset/distribúcia, URL, bezpečné parametre, čas získania UTC, dátum/verzia vydania, platnosť, pokrytie, MIME/encoding, SHA-256 originálu, verzia adaptéra, doklad a status práv | Overiť schému, formát, povolený host presmerovania, archívne cesty, checksum, politiku revízií a verziu číselníkov. Právny stav a overenie integrity majú vlastné polia. |
| Pozorovanie | Identita územia, `metric_id`, definícia a jej revízia, jednotka/mena/škála, referenčný dátum alebo interval, jednotlivé dimenzie, hodnota alebo interval hraníc, status, pokrytie a dôvod, zdrojový hash a selektor | Kontrola jedinečnosti, rozmerov, rozsahov, obdobia, územnej úrovne a kompatibility menovateľov. `observed` má hodnotu vrátane nuly, `bounded` má doložené hranice, `unavailable`, `suppressed`, `not_applicable` a `rejected` nemajú spotrebiteľskú hodnotu. Zachovať pôvodný flag. `preliminary` a `revised` sú stav vydania, nemajú sa automaticky zaradiť medzi definitívne roky. |
| Výpočet a výstup | Verzia metodiky, vstupné hashe, identita územia, skutočný aj požadovaný rozsah, scenár a predpoklady, verzie knižnice a kontraktu, dôkazové ID a prepočtový predpis, inventory artefaktov/SHA-256 | Deterministický fingerprint zahŕňa údaje ovplyvňujúce výsledok vrátane normalizovaných stavov chýb. Čas a lokálne cesty patria do execution metadát. Pri zmene dôkazu, obdobia, územia alebo hashu overiť checkpoint nanovo. |

Explicitné verziovanie pripúšťa aditívne polia v novej minor verzii pri zachovanej sémantike. Zmena identity, významu či jednotky vyžaduje nový major kontrakt alebo verziu metriky. Čítačka musí poznať major verziu. Staré CZ runy sa používajú cez pôvodnú CZ cestu. SK závislosť sa proti CZ checkpointu odmietne aj pri zhodnom kóde. Priestorový kontrakt vyžaduje autoritatívny CRS, transformačný postup a jednotku plochy. Pre web GeoJSON sa overí poradie osí a EPSG:4326/CRS84. Analytický CRS sa vyberie po kontrole slovenských zdrojových vrstiev a presnosti.

## ADR-03 · Metodika, evidencia a publikovanie

- Kohortové prechody a bytové stock-flow jadro podmieniť zhodou veku, dátumu, pokrytia a definícií. Predpoklady scenára, pozorovanie, odhad, hranice a hypotézu evidovať samostatne.
- Pre financie zaviesť datovaný crosswalk slovenských rozpočtových položiek a účtovných jednotiek. Slovenská metodika podielových daní má vlastný právny zdroj a testy pre každý režim účinnosti. Rozpočtová prognóza, odhad podielu a prijatá suma majú samostatné metriky.
- V kompozícii zachovať kontrolu kontaminácie závislostí, presného inventára, kompatibilných jednotiek, obdobia, scenára a efektívneho horizontu. Neoverená plánovacia vrstva neposkytuje nulovú výmeru obmedzenia. Spotrebiteľské výstupy smú zobraziť iba prípustné validované hodnoty a doložené hranice.
- Pre slovenské texty validovať extraktory na dokumentoch a slovenských jazykových vzorkách. Lokalizovať štítky, slovník, formát meny a dátumu. Zachovať lokálnu tlač, prístupné tabuľky bez JavaScriptu a väzbu každého tvrdenia na nález. AI interpretácia má vlastný pôvod a verziu, schválenie človekom samostatný záznam.

## ADR-04 · Licencie a pracovný priestor

Kód, testy a pôvodný JS/CSS podliehajú AGPL-3.0-only. Pôvodná dokumentácia, metodika a textové skills vrátane tohto auditu podliehajú CC BY-SA 4.0. Zachovať históriu, pôvodnú atribúciu a licenčné oznámenia. Pri distribuovaní prostredia preveriť oznámenia závislostí vrátane natívnych knižníc. Pri distribúcii kódu alebo sieťovej prevádzke modifikovaného softvéru posúdiť príslušné povinnosti sprístupnenia zdrojov. [Komponentové práva](../../LICENSES/COMPONENTS.md) · [Oznámenia](../../THIRD-PARTY-NOTICES.md)

Dáta, odvodené ukazovatele, výňatky, mapové vrstvy, grafy a dokumenty evidovať ako konkrétne reprezentácie. K rozhodnutiu pripojiť vlastníka, verziu, licenčný alebo zákonný základ, atribúciu, povolený rozsah, posúdenie databázových a tretích práv a prípadnú ochranu osobných údajov. Pri podstatnej neistote dávať do verejnej distribúcie iba položky s doloženým rozhodnutím. Zdrojový inventár, raw cache, kontrolné protokoly a súkromné dokumenty patria do pracovného priestoru mesta. [Postup pre práva verejných údajov](../../.agents/shared/public-sector-information-rights.md)

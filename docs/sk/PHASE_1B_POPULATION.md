# Fáza 1B · ročný stav obyvateľstva

**Dátové overenie je PARTIAL.** Adaptér a testy pracujú s pripnutými distribúciami. Pre pilot Handlová (`SK`, obec `513997`) sa nezískal použiteľný oficiálny dátový výrez. Reálne pokrytie je **0 z 5 rokov a 0 overených buniek**. Výsledky syntetických scenárov sú označené `synthetic: true`.

Práca vychádza z `main` na `596c13ca5f677873bb277afa86cdd9f52b88945acd11f80c2d4cfcc0aca08c99` a [zadania](../CODEX_PHASE_1B.md). Vetva `phase-1b-sk-population` zachováva kontrakt [territory/1.0.0](PHASE_1A_TERRITORY.md) a české pracovné postupy.

## Oficiálny zdroj a výsledok kontroly

17. 12. 2026 boli vykonané nasledujúce požiadavky cez nakonfigurovanú sieť. Reprodukcia HTTP kontroly nevyžaduje prihlásenie ani token.

| Požiadavka alebo zobrazenie | Výsledok |
| --- | --- |
| `GET https://statdata.statistics.sk/public/api/dc/v3/api-docs` | HTTP 200, `application/json`, 93 884 bajtov, SHA-256 `5bdea800351c334baabf48a824ea655f1510583a643ba5238a586a9726fdd6ea`. OpenAPI v0 dokumentuje filtrovanú trasu s `dataCubePublicId`, `rows`, `columns`, `context` a voliteľnými `lang`, `type`. |
| `GET https://statdata.statistics.sk/public/api/dc/opendata/cube/meta/om7101rr` | HTTP 403, `application/json`, 179 bajtov. `User does not have access rights for the endpoint. UserId = null.` SHA-256 `63ee285f837a9ce4080dfb748d567cbfa23a978dd72cd1e0252fedcdf78b8bd8`. |
| `GET https://statdata.statistics.sk/public/api/dc/opendata/cubes/all` | HTTP 403, `application/json`, 163 bajtov, rovnaké odmietnutie, SHA-256 `40920eb5f6afb0900268d8f531fa01e402bc388030a787906e8c9fc8d2baa117`. |
| Verejná karta `om7101rr` a detail tabuľky | Rozhranie ŠÚ SR uviedlo „Počet obyvateľov podľa pohlavia - SR-oblasť-kraj-okres-obec, m-v (ročne)“, úroveň Obce, obdobie 01.01.2025–31.12.2025, aktualizáciu údajov 31.03.2026 a štruktúry 15.06.2026. UUID v URL stránky nemá potvrdený význam API `dataCubePublicId`. Pokus o otvorenie formulára vlastného datasetu vypršal bez výrezu alebo exportovaného súboru. [Oficiálna tabuľka](https://statdata.statistics.sk/public/ui/dc/domov/data-view/view/a9b4a4bd-4faa-4754-b29c-40ced91c289d/om7101rr?lang=sk) |
| `GET https://data.statistics.sk/api/` z odkazu ŠÚ SR | HTTP 503, `text/plain`. Historický DATAcube zostáva neoverený pre definíciu a pokrytie pilotu. |

Rozsah uvedený na karte potvrdzuje dostupnosť metadát pre rok 2025, zatiaľ bez dokladu, že sa dajú získať jednotlivé bunky Handlovej alebo roky 2021–2024. Pre toto vydanie chýba overený výrez s kódmi dimenzií, presná definícia populácie, konkrétna legenda a doklad časovej jednoznačnosti územného mapovania. Preto sa nevykonalo porovnanie reálnej hodnoty s publikovanou bunkou rovnakého vydania ani nezávislé overenie hodnoty. Podmienky redistribúcie sa posudzujú pre získaný export. Práva pre nezískané vydanie sú otvorené. [Príručka ŠÚ SR](https://slovak.statistics.sk/wps/wcm/connect/c908237b-5d30-468b-b959-67fcc7b0d88a/Manual_STATdata.pdf?MOD=AJPERES)

## Ako získať a pripnúť malý oficiálny export

1. V STATdata vyhľadaj overený ročný stav podľa názvu a kódu. Na karte skontroluj metadáta, poslednú aktualizáciu, úroveň obce, definíciu a časové obdobie. Viditeľný rozsah `om7101rr` pri audite pokrýval len rok 2025. Ďalšie roky vyžadujú dostupné a porovnateľné oficiálne vydanie.
2. Cez **Vytvoriť vlastný dataset** vyber výhradne obec Handlová, doložený zdrojový kód, požadované dostupné roky a stav k 1. januáru alebo 31. decembru. Vyber celok a muži/ženy iba pri doložených kódoch. Cez **Export** ulož malý CSV alebo JSON. Pri uložení zachovaj zdrojové kódy a hodnoty buniek. Zaznamenaj presnú URL alebo postup, filtre, vydanie, referenčné dátumy a čas získania UTC.
3. Ulož originál exportu, metadáta vydania, legendu a oficiálny doklad krížového mapovania do samostatného mestského workspace. Vypočítaj `sha256sum` každého dokumentu. Tri evidenčné súbory ulož do zvoleného priečinka pod samotným názvom SHA-256. Jeden oficiálny dokument môže pokrývať viac rolí s rôznymi selektormi.
4. Vytvor lokálny záznam `population-input/1.0.0` podľa [vstupnej schémy](../../src/municipal_framework/schemas/population-input.schema.json). Názvy a dimenzie prevezmi z originálu. Ak export nemá zdrojový kód alebo sa jeho štruktúra nedá doložiť, vyžiadaj vhodnú oficiálnu reprezentáciu. Na väzbu použi datovaný dôkaz typu a kódu. Samotná zhoda názvu alebo číslic s REGPJ nestačí.

Rozhranie importuje UTF-8/UTF-8 BOM alebo CP1250 CSV s deklarovanou hlavičkou a oddeľovačom, prípadne JSON v UTF-8 ako pole plochých záznamov s rovnakou deklarovanou sadou polí. Prehodená štruktúra, viacrozmerná matica, HTML alebo archív sa odmietne. Ak poskytovateľ ponúkne len takú reprezentáciu, na jej podporu treba doložený deterministický parser nad pôvodnými bajtmi. [Bezpečný parser](../../src/municipal_framework/sk/population_input.py)

### Vstupný záznam

| Pole | Požadovaný obsah |
| --- | --- |
| Identita vydania | `version`, `synthetic: false`, `publisher: "Štatistický úrad SR"`, `dataset`, overené `public_id` alebo null, `url`, `release`, `release_date`, `revision`, `rights`, `data_sha256`. |
| Význam | `definition` doslovne alebo verne podľa dokumentácie (napríklad špecifikácia trvalého pobytu, ak ju uvádza vydavateľ), `definition_id` viazaná na vydanie/metodiku, `unit: "person"`. `comparable_sex_totals` zapni iba pri preukázanej porovnateľnosti. |
| `layout` | `format`, `encoding`, pri CSV `delimiter`, doslovný zoznam `header`, `columns` z roly na zdrojové pole, `constants` pre doložené fixné hodnoty výrezu. Kód obce, rok a hodnota musia byť prítomné v dátach. `sex` mapuje doložené zdrojové kódy na total/male/female a musí obsahovať celok. `reference` mapuje zdrojové kódy na start/end. Voliteľné roly sú flag, revision, unit, definition, release a date. |
| `legend` a `quality_flags` | Doslovný symbol z vydania a normalizovaný význam. `(.)` je unavailable, `(D)` suppressed, `(x)` not_applicable. `(-)` sa uchová podľa doloženej legendy bez implicitnej nuly. `(0)` je kladná podjednotková hodnota. Ak je doložená najmenšia zobrazovaná jednotka jedna osoba, môže byť bounded s výlučnými hranicami 0 a 1. Inak zostáva unavailable. Kvalitové značky oddeľujú preliminary, revised, method_break a low_reliability. |
| `mapping` | `source_registry`, `source_code`, presný typovaný objekt `territory` z kontraktu fázy 1A a interval `valid_from`/`valid_to`. `continuity_confirmed` vyžaduje doloženú väzbu a porovnateľnosť hraníc pre uvedený úsek. Prázdny interval alebo nepotvrdená kontinuita odloží hodnoty do karantény. |
| `evidence` | `metadata`, `legend` a `crosswalk`, každé s `sha256`, oficiálnou `url` a presným `selector`. Manuálne čítanie oficiálneho dôkazu predchádza vytvoreniu záznamu. SHA-256 potom garantuje rovnaké bajty pri opakovaní. |

### Príkaz

```sh
python -m pip install .
municipal-framework fetch-population --help

metadata_pin=$(sha256sum inputs/population-input.json | cut -d' ' -f1)
territory_pin=$(sha256sum inputs/territory/manifest.json | cut -d' ' -f1)
municipal-framework fetch-population --country SK --registry REGPJ --code 513997 \
  --from-year 2021 --to-year 2025 --territory-snapshot inputs/territory \
  --territory-sha256 "$territory_pin" --metadata inputs/population-input.json \
  --metadata-sha256 "$metadata_pin" --evidence-dir inputs/evidence \
  --import-file downloads/population.csv --cache inputs/population-cache --out results
```

Doplnenie `--retrieved-at` zaznamená známy čas získania pôvodných bajtov UTC. Pri offline opakovaní použi rovnaké piny, `--offline` namiesto importu a vynechaj `--evidence-dir`. Príkaz číta objekty pripnuté v cache. `--refresh` je explicitný, vyžaduje overený verejný identifikátor a zodpovedajúce filtrované `refresh_url` v zázname pripnutom pomocou SHA-256, ktorý už určuje očakávané bajty. Nevykonáva objavovanie identifikátorov. Povolený je len dokumentovaný filtrovaný HTTPS endpoint STATdata. Presmerovania mimo hosta sa odmietajú, timeout je 16 s, limit 2 MB, najviac jeden ďalší pokus pri prechodnej chybe. Odmietnutie HTTP 403 sa neopakuje.

| Kód | Stav |
| --- | --- |
| 0 | `resolved` · požadovaný rozsah má použiteľné bunky v doloženom oficiálnom vydaní |
| 2 | argparse · neplatná syntax |
| 5 | `partial` · medzery, karanténa alebo výslovne syntetický vstup |
| 6 | `invalid` · neplatný formát, nesúlad identity, hashov alebo kontraktu |
| 7 | `source_unavailable` · chýbajúci lokálny objekt alebo nedostupný oficiálny zdroj |

## Výstup a validačné hranice

- `results/<fingerprint>/observations.json` používa [observation/1.0.0](../../src/municipal_framework/schemas/observation.schema.json). Zachováva zdrojový selektor a dôkaz ku krížovému mapovaniu, dátum a jednotku, verziu, revíziu, pôvodný symbol, kvalitu, požadovaný/skutočný rozsah a dôvody nedostupnosti. CSV obsahuje rovnaké základné polia a prázdnu hodnotu pre chýbajúcu bunku. Stavy k 1.1. a 31.12. majú vlastné metriky. Priemer za rok nie je v tomto kontrakte stav k dátumu.
- Platnosť je polootvorená `[od, do)`. Overená snapshot identita z fázy 1A sama osebe nedokladá historické hranice. Slovenská obec s odlišným kódom, ZSJ a časti nemôžu prevziať hodnotu Handlovej. Nepriraditeľný záznam má `rejected`, dôvod a žiadnu spotrebiteľskú hodnotu. Neznámy symbol alebo príznak sa nezmení na nulu.
- Súčet pohlaví sa kontroluje iba pri doloženej porovnateľnosti, zhodnom dátume/revízii a troch pozorovaných hodnotách bez kvalitatívnych príznakov. Konflikt sa izoluje. Potlačené bunky sa nereprodukujú odčítaním. Revízie sa uchovajú a konfliktné duplikáty v rámci jednej revízie sa odmietnu. Počet pokrytých buniek ráta jedinečné použiteľné kombinácie roka, referencie a pohlavia.
- Originály zostávajú v cache `objects/<sha256>`. Atómový analytický adresár obsahuje stabilné JSON a CSV. Čas a lokálne cesty patria do samostatného `execution.json`. Odtlačok zahŕňa verziovaný kontrakt, adaptér, pripnuté zdrojové bajty, metadáta, normalizovanú identitu a rozsah. Zmena zdroja, výberu alebo metodiky vyžaduje nový odtlačok.

## Overenia

| Kontrola | Výsledok |
| --- | --- |
| `python -m pip install .`, Python 3.12.14 / pip 25.0.1 | 0 |
| `python -m ruff check .` | 0 |
| `municipal-framework --help` a `municipal-framework fetch-population --help` | 0 pre oba príkazy. |
| Pilotný smoke CLI bez oficiálneho vstupu | 7, `source_unavailable` a `Missing or inaccessible local input: unavailable-original.json`. Overený ZBGIS snapshot pre Handlovú bol načítaný, analytický výstup nevznikol. |
| `python -m pytest -q tests/test_sk_population.py` | 0, 18 prešlo (15,83 s) vrátane offline CLI a byte-identického JSON/CSV výstupu. |
| `python -m pytest` v nainštalovanom balíku | 0. Prešlo 317 testov, 0 zlyhalo, 0 preskočených. Trvanie 1 511,11 s (25 min 11 s). |
| Porovnanie s reálnym výrezom ŠÚ SR a presná reálna hodnota | BLOCKED, použiteľný oficiálny výrez chýba. |

Dva samostatné príkazy `--offline --synthetic` nad identickými pripnutými vstupmi v dvoch samostatných pracovných priestoroch vrátili kód 5 a rovnaký fingerprint `cc9bdcbdccc7797cc17928621860f2721a030de7e9b985a43d09522cc532a4bf`. SHA-256 analytického JSON bol `da19fbbf8b7a462461d9440206d4d72204f12e915d284336a834cdb729396439` a CSV `fe55633073a882800ec8619fa979c7abe81ac605bc8a1f615539130e4e25646f`. Obidva súbory sa zhodovali po bajtoch.

Súbory [normalizácia](../../src/municipal_framework/sk/population.py), [zdrojový import](../../src/municipal_framework/sk/population_input.py), [CLI](../../src/municipal_framework/sk/population_cli.py) a [testy](../../tests/test_sk_population.py) tvoria samostatnú SK vrstvu. Fáza 1C čaká na schválenie.

# Fáza 1A · slovenský resolver územných entít

Východisko je `main` forku na `c38be31cedac7e3fba5c3a19fb9447af62f135b0ab0982274d6290c99aa2b5c2`. Implementácia je na `phase-1a-sk-territory`. Rozsah vychádza zo [zadania](../CODEX_PHASE_1A.md) a [ADR-01/02](ARCHITECTURE_DECISIONS.md).

## Použitie

Spustiť po `python -m pip install .` v izolovanom Pythone 3.12. Cache a prípadný stiahnutý archív uložiť do samostatného projektu alebo iného priestoru mimo checkoutu.

```sh
# Jeden atribútový WFS výrez pre obec a jej doložených predkov
municipal-framework resolve-territory --country SK --code 513997 \
  --type municipality --snapshot ./inputs/territory-zbgis --refresh zbgis

# Načítať oficiálny archív REGPJ a voliteľný rozsah lexikónu SODB
municipal-framework resolve-territory --country SK --code 513997 \
  --type municipality --snapshot ./inputs/territory-regpj --refresh regpj --include-lexicon

# Pri použití už stiahnutého oficiálneho archívu overiť zaznamenaný SHA-256
municipal-framework resolve-territory --country SK --code 513997 \
  --type municipality --snapshot ./inputs/territory-regpj --refresh regpj \
  --regpj-file ./downloads/REGPJ2020.zip \
  --regpj-sha256 445cd5698c8173b0afbc0004c16045bdf4596a678e0a50bba0fff3297b44cab5

# Opakovanie s doloženým rodičovským kódom a typom
municipal-framework resolve-territory --country SK --name "Nová Lehota" \
  --type municipality_part --municipality 513997 --snapshot ./inputs/territory-regpj --offline
```

Doplnenie lexikónu pri importe sa vyžiada cez `--include-lexicon`. Import môže zaznamenať pôvodný čas získania cez `--regpj-retrieved-at 2026-12-17T12:36:02Z`. Čas treba prevziať z vlastného záznamu získania. Zachovaj celý adresár snapshotu a zaznamenaj hash manifestu cez `sha256sum ./inputs/territory-regpj/manifest.json`. Pri opakovaní ho možno skontrolovať pomocou `--manifest-sha256 HASH`. Predvolený režim je lokálny a rovnaký ako `--offline`.

`--code` a `--name` sa vzájomne vylučujú. Voliteľné `--registry`, `--type`, `--municipality` a `--district` zužujú výsledok. Kódy rodičov sa čítajú v tom istom registri ako entita. `--as-of YYYY-MM-DD` vyžaduje doloženú platnosť. Pri obnove ZBGIS sa odošle presný zdrojový názov alebo kód vo vrstve obcí. Názvová normalizácia prebieha pri lokálnom rozpoznávaní.

| Kód | JSON stav | Význam |
| --- | --- | --- |
| 0 | `resolved` | Jedna doložená identita v rozsahu snapshotu a dotazu |
| 2 | argparse | Chybné použitie argumentov, nápoveda/chyba na stderr |
| 3 | `ambiguous` | Viacero doložených zodpovedajúcich identít |
| 4 | `not_found` | Absencia potvrdená pre úplný rozsah daného typu v normalizovanom kontrakte |
| 5 | `unresolved` | Neúplné pokrytie, konflikt evidencie, neúplná identita alebo nedoložená platnosť |
| 6 | `invalid` | Nekonzistentná konfigurácia, poškodený vstup, nezhodný hash alebo neplatný kontrakt |
| 7 | `source_unavailable` | Nedostupný server alebo chýbajúci pripnutý lokálny súbor |

JSON obsahuje kontrakt, stav, dôvod, pokrytie, kandidátov, vybrané územie pri úspechu, analytický odtlačok `fingerprint` a metadáta zdrojov kandidátov. Každý kandidát má dôkazové ID a presný selektor. Napríklad `REGPJ!J1607:K1607` označuje bunky identifikátora a názvu, `IV:PČ=2509` označuje len riadok lexikónu.

## Rozhodnutia k schéme a integrite

- Identita v `territory/1.0.0` zahŕňa `SK`, register, typ, kód ako reťazec, vydanie a `valid_from`/`valid_to`. Typovaný rodič nesie rovnaký identitný kľúč. Zdrojové kódy vrátane núl ostávajú bez číselných konverzií. Kód IČO sa nepoužíva.
- Platnosť je polootvorený interval `[valid_from, valid_to)`. Doložený začiatok a prázdny koniec umožňujú otvorený interval. Dve nulové polia znamenajú neznámu platnosť. Dátum aktualizácie objektu, čas získania a názov vydania ostávajú samostatné. Čas a lokálne cesty neovplyvňujú analytický fingerprint.
- Kontroly pokrývajú typy, krajinu, existenciu a časový rozsah rodiča, zakázané prepojenia medzi registrami alebo vydaniami, neplatný graf, duplicity a konfliktné verzie. Názvy sa vyhľadávajú cez NFC, casefold a medzery. Názov nemôže založiť identitu ani crosswalk. Lexikón môže doložiť kandidáta s hierarchiou bez identifikačného kódu. Pri zhode viacerých identít sa rozhodnutie odloží.
- Cache `manifest.json` a `objects/<sha256>` zachováva zdrojové bajty, parametre, deklarované pokrytie a časy získania. Adaptér z nich znovu zostaví analytický snapshot. Čas importu je záznam vykonania. Prepísanie manifestu je atómové po kontrole obsahu. Offline čítanie overuje každý hash. Zmena zdroja, výberu alebo parametrov mení fingerprint.
- Požiadavky používajú HTTPS a pevnú sadu hostov. Presmerovania mimo pôvodného hosta sa odmietajú. Sieť má timeout 16 s, najviac dve pokusy pri prechodných chybách a limit odpovede 2 MB. WFS má najviac 20 strán po 25 záznamov, kontroluje offset, deklarované počty a duplicitné ID. Bez konzistentného úplného dopytu sa snapshot nezapíše. Prevádzka nevytvára celoslovenský aktuálny inventár.

## Oficiálne vstupy a výsledky pilotu

| Vstup | Získanie, rozsah a práva |
| --- | --- |
| ŠÚ SR REGPJ | REGPJ2020.zip, 722 009 bajtov, SHA-256 `445cd5698c8173b0afbc0004c16045bdf4596a678e0a50bba0fff3297b44cab5`, získané 17. 12. 2026 o 12:36:02 UTC štandardným `curl` z odkazu vydavateľa. Priamy dopyt Python klientom vrátil HTTP 403 s telom `error code: 1010`. Pripnutý import prešiel. Použitá schéma hárka REGPJ v ODS: KRJ, OKS, ICZUJ (LŠÚJ2), ICUTJ (k. ú.) a ICZSJ (ZSJ) s názvami a väzbami v riadkoch. Presný referenčný dátum, intervaly platnosti a práva redistribúcie nie sú v dostupnom vydaní doložené. [REGPJ](https://slovak.statistics.sk/wps/portal?urile=wcm:path:/obsah-sk/static-content/databazy/register-priestorovych-jednotiek) |
| ŠÚ SR SODB Lexikón IV | HTTP 206 pre `bytes=0-900000`, 900 001 bajtov, SHA-256 `47de42cc55fab4cc7f1d4bac8a6388b7d9fa295c3ed5b412f84516a7e38e4993`. Referencia 1. 1. 2021, CP1250/CSV. Z načítaného rozsahu sa používajú len názvy častí a ich hierarchia. Práva redistribúcie treba overiť pre konkrétnu reprezentáciu. [Lexikón IV](https://www.scitanie.sk/statisticky-lexikon-obci) |
| GKÚ/ÚGKK SR ZBGIS | WFS 2.0.0, `DescribeFeatureType` vrstvy `obec` a `GetFeature` s filtrom `Číslo_obce = 513997`. Požiadavka na `sortBy` vrátila HTTP 400 `parameter 'sortBy' not supported`. Úspešný atribútový výrez bez geometrie vrátil jediný záznam (SHA-256 `ee890f969c63e11329d062bd944e199dbc2c7b1cc544630bd58b6199d6c8e52e`). Kódy regiónu a okresu pochádzajú z atribútov toho istého záznamu. Záznam bol aktualizovaný 30. 6. 2026. Administratívne hranice sú podľa dokumentácie CC BY 4.0 s atribúciou GKÚ/ÚGKK SR. [Dokumentácia WFS](https://www.gku.sk/geoportal/sluzby/mapove-sluzby/wfs/wfs-zbgis/) |

REGPJ obsahoval 7 189 neprázdnych dátových riadkov. Jeden identický riadok sa zlúčil a 128 kódov ZSJ s rozporným rodičom alebo názvom sa izolovalo. Po validácii zostalo 8 krajov, 79 okresov, 2 927 LŠÚJ2, 3 532 katastrálnych území a 6 905 ZSJ. Karanténa obsahuje 262 kandidátov ZSJ a lexikón doložil 903 kandidátov častí bez kódu. Pokrytie je `partial`. LŠÚJ2 zahŕňa podľa vydavateľa aj mestské časti Bratislavy a Košíc a vojenské obvody. Typ `municipality` v tomto adaptéri predstavuje túto obecnú úroveň a nepoužíva sa pre handlovské časti.

| Dotaz / typ | Pozorovanie a stav |
| --- | --- |
| Handlová, obec | REGPJ aj ZBGIS potvrdili `513997`, okres Prievidza `307` a kraj Trenčiansky `3` vo vlastných číselníkoch. Medziregistrový crosswalk sa nepredpokladá. |
| Morovno, časť obce Handlová | SODB IV PČ 2507 potvrdzuje názov a nadradenosť. Detailný kód časti a jeho platnosť sú `unresolved`. |
| Nová Lehota, časť obce Handlová | SODB IV PČ 2509 potvrdzuje názov a nadradenosť. Detailný kód časti a jeho platnosť sú `unresolved`. |
| Samostatná obec Nová Lehota | REGPJ uvádza `506311` v okrese Nové Mesto nad Váhom `304`. Nešpecifikovaný názov má viac významov. Rodič `513997` vylučuje rovnomennú obec. |
| Rovnomenné ZSJ a k. ú. | REGPJ v riadkoch 1614–1615 uvádza pre Morovno ZSJ `23850`, k. ú. `838501` a pre Novú Lehotu ZSJ `24180`, k. ú. `841803`. Kódy sú viazané na uvedené typy a vydanie. |
| Historický dopyt `--as-of 2021-01-01` | REGPJ a ZBGIS nedodávajú interval účinnosti. SODB dokladá stav k danému okamihu bez kódov častí. Dopyt preto nemá dôkaz platnosti požadovanej identity. |

## Kontroly a súbory

| Kontrola | Výsledok |
| --- | --- |
| `python -m pip install .` | 0 v Pythone 3.12.14, pip 25.0.1 |
| `python -m ruff check .` | 0 |
| `municipal-framework --help` a `municipal-framework resolve-territory --help` | 0 |
| `python -m pytest -q tests/test_sk_territory.py` | 0, 17 prešlo |
| Živý ZBGIS a import pripnutého REGPJ s výrezom SODB | 0 pre obec Handlová. Diagnostické HTTP odpovede a rozsah sú uvedené pri zdrojoch. |
| Offline replay | 0. Dve samostatné cesty k pripnutému WFS snapshotu vrátili byte-identický JSON. Fingerprint `0b02dbfc131b20faa0fc4ffd3ad05fc14ab67feff1c39e54ca8a11c67560ca88`. |
| `python -m pytest` v nainštalovanom balíku | 0. Prešlo 299 testov, 0 zlyhalo, 0 preskočených. Trvanie 1 211,78 s (20 min 11 s). |

Prvý pokus regresie s `PYTHONPATH=src` zvolil lokálne `.egg-info` bez inventára licencií wheelu. Publikačné kontroly skončili na `StopIteration` pri hľadaní licenčného súboru. Tento beh bol ukončený a nahradený skúškou riadne nainštalovaného balíka.

Implementácia je v [resolveri](../../src/municipal_framework/sk/territory.py), [zdrojových klientoch a cache](../../src/municipal_framework/sk/sources.py), [SK CLI](../../src/municipal_framework/sk/cli.py) a [registrácii podpríkazu](../../src/municipal_framework/cli.py). Normalizovaný tvar určuje [JSON schéma](../../src/municipal_framework/schemas/territory.schema.json). [Syntetické testy](../../tests/test_sk_territory.py) pokrývajú aj rovnomennosť, nuly v kódoch, poškodené cache a stránkovanie. Pôvodný audit a checkpoint fázy 0 ostávajú súčasťou histórie.

Oficiálny zoznam obcí a častí obcí MV SR pri opakovanej kontrole vrátil HTTP 503 a portál samosprávy HTTP 403. Publikované REGPJ obsahuje k. ú. a ZSJ. Lexikón IV dokladá názvy a nadradenosť častí, bez samostatného kódu ČO. [MV SR](https://www.minv.sk/swift_data/source/verejna_sprava/odbor_priestupkov/zoznam_obci_casti_obci.pdf) · [Portál samosprávy](https://zastupitelstvo.egov.sk/sk/samosprava/detail/handlova)

Pre ďalšie využitie treba doložiť časovo verziovaný číselník častí obcí a rozhodnúť o právach každej distribúcie. Pri viacnásobných väzbách ZSJ treba pred ďalším spracovaním overiť ich oficiálnu sémantiku. Fáza 1B čaká na schválenie.

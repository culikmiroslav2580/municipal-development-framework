# Handlová 2040 · podmienené scenáre

## A · rozhodnutie pred výpočtom

Vetva phase-2-sk-projections, main 3eb3294. Pôvodný lokálny CHECKPOINT.md
(44fe1c206883c9a8dd76d6099d435abb75a1eae0dfae1d75642175cbed5de5b2)
ostal mimo Git. [Inventár 1C vrátane starých pinov, URL a konfliktov](PHASE_1C_DEMOGRAPHY.md).
Kontrola 18.12.2026 nad uloženými originálmi. Nové SHA-256 v poradí tabuľky 1C

| HTML | pôvodný prefix | nové bajty |
|---|---|---|
| Fakty, úprava 2.3.2026 | 61ad2594 | d927a0fe781d0d797cf7321eceb3d3ae7c0e21b43f8af833d89422a23886dcfc |
| správa 16.1.2024 | 69ac38bb | e58490cd87fd03e1a34835a98dfc9240145e85b8ac1fe78fea630b648f7ca584 |
| správa 15.1.2026 | dfd3139c | 0213d66c7cf262b6d32d99dc11e67fa9074c7acaa580fd0949051331f428a766 |

Zmeny mimo kontrolovaných buniek nemožno lokalizovať bez starých HTML.
Kontrolné hodnoty [rešerše](HANDLOVA_DEMOGRAPHY_SOURCES.md) sedia.
Oba PDF a rozsah Lexikónu IV sú bajtovo zhodné podľa SHA-256.
Nový ZBGIS (obec.21527, aktualizácia 30.6.2026, okres 307) má nový pin.
Historická kontinuita hraníc je neoverená, vo všetkých výpočtoch predpokladáme stále územie.

Rekonštrukcia 1C cielene pokrýva 60 pozorovaní, 33 stavov vrátane opakovaní a pohlaví,
24 tokov a tri veky. Príkaz import-demography vrátil partial. PDF do výrezu nevstupujú.
Ostáva karanténa 20 školských vekov, rozdiel školy +66 v roku 2024, neporovnateľný
komunitný plán a rozdiel +3 mužov v próze oproti úplnej tabuľke 2023.
Nepoužívať na dopĺňanie tokov ani výber revízie. STATdata ostáva blokované.
Všetky originály, manifest a výsledky sú len na lokálnu analýzu. Redistribúcia
mesta, ŠÚ SR aj ZBGIS a odborná validácia ostávajú na samostatné posúdenie.

Použijeme evidovaný trvalý pobyt podľa dvoch mestských tabuliek a kontrolu zhody
s webom. Zhodná obec, januárový okamih a definícia umožňujú podmienené porovnanie.
Roky 2021–22 iba kontext pre slabšiu definíciu. SODB má inú metodiku.
Tréning 1.1.2023–1.1.2024 (jediný rozdiel), stále tempo v osobách/rok,
perzistencia a konštantný pomer. Dva kroky bez aktualizácie, hodnotenie 1.1.2025
a 1.1.2026. Ani toky 2025 nevstupujú do odhadu. Po validácii samostatný fit
2023–26, tri rozdiely stavov. Maximum, medián a minimum ako konštantné zmeny
pre nižší, referenčný a vyšší úbytok. Rok 2024 má iba rozdiel stavov.
Ilustrácia tokov zopakuje poslednú úplnú bilanciu a alternatívne vyrovná odchody
na úroveň príchodov. Predpoklad C=0. České jadro cz/demography_model.py vyžaduje
kohorty a regionálne miery, preto sa jeho kalibrácia nepoužije.

## B · model a retrospektíva

Všetky výsledky sú za obec SK/ZBGIS/municipality/513997 pri predpoklade nezmeneného
územia. Kontrolná séria Fakty (tabuľka 2, riadky 2–7, stĺpce 2–4) uvádza k 1.1.
2021–26 postupne 16 532, 16 342, 16 109, 15 912, 15 760 a 15 595 osôb.
Tréningové stavy sú v správe za 2023, tabuľka 1, riadky 1 a 6, stĺpec 4.
Odhady z 1.1.2024 sú 15 912 + h × (−197), 15 912 a
15 912 × (15 912 / 16 109)^h pre h = 1, 2. Pri dlhšom tréningu sa používa
medián ročných zmien a geometrický priemer rastových faktorov z kladných stavov.
Skutočnosti sú z rovnakých pozícií správy za 2025, vydanej až v januári 2026.
Ide o retrospektívu z neskoršie overeného vydania.

| Model | 1.1. | Skutočnosť | Odhad | Odhad − stav | Absolútna chyba | Chyba / stav |
|---|---:|---:|---:|---:|---:|---:|
| Lineárny | 2025 | 15760 | 15715 | −45 | 45 | −0,286 % |
| Lineárny | 2026 | 15595 | 15518 | −77 | 77 | −0,494 % |
| Bez zmeny | 2025 | 15760 | 15912 | +152 | 152 | +0,964 % |
| Bez zmeny | 2026 | 15595 | 15912 | +317 | 317 | +2,033 % |
| Relatívny | 2025 | 15760 | 15717,41 | −42,59 | 42,59 | −0,270 % |
| Relatívny | 2026 | 15595 | 15525,20 | −69,80 | 69,80 | −0,448 % |

MAE a RMSE v osobách z nezaokrúhlených chýb vyšli pre lineárny model
61,00 a 63,06, pre perzistenciu 234,50 a 248,59 a pre relatívny model
56,20 a 57,82. Pri nulovom stave je relatívna chyba null. Dva horizonty
z jedného východiska majú veľmi nízku výpovednú hodnotu. Neumožňujú spoľahlivo
vybrať model ani overiť 14-ročný horizont. Validačná chyba nebola kritériom výberu
finálnych scenárov.

## C · finálny fit a citlivosť

Stav k 1. januáru v osobách podľa mestskej evidencie trvalého pobytu.
Prvý riadok je pozorovaný (správa za 2025, tabuľka 1/6/4). Ďalšie sú podmienené
scenáre na stálom území. Tri pozorované zmeny sú −197, −152 a −165.
Od otvorenia sa pripočíta počet uplynulých rokov krát zvolená zmena.
Výpočet používa Decimal s 36 platnými číslicami, stav sa zaokrúhli až pri
zobrazení na celé osoby, pri polovici nahor. Záporný stav ukončí beh chybou.

| Rok | Nižší úbytok (max −152) | Referenčný (median −165) | Vyšší úbytok (min −197) |
|---|---:|---:|---:|
| 2026 | 15595 | 15595 | 15595 |
| 2027 | 15443 | 15430 | 15398 |
| 2028 | 15291 | 15265 | 15201 |
| 2029 | 15139 | 15100 | 15004 |
| 2030 | 14987 | 14935 | 14807 |
| 2031 | 14835 | 14770 | 14610 |
| 2032 | 14683 | 14605 | 14413 |
| 2033 | 14531 | 14440 | 14216 |
| 2034 | 14379 | 14275 | 14019 |
| 2035 | 14227 | 14110 | 13822 |
| 2036 | 14075 | 13945 | 13625 |
| 2037 | 13923 | 13780 | 13428 |
| 2038 | 13771 | 13615 | 13231 |
| 2039 | 13619 | 13450 | 13034 |
| 2040 | 13467 | 13285 | 12837 |

Rozpätie 630 osôb zachytáva iba voľbu troch parametrov. Výsledok môže byť aj
mimo neho. Nemožno mu priradiť pravdepodobnosť alebo hladinu spoľahlivosti.
Pri rovnakom tempe zmena otvorenia o +100 posúva každý stav o +100.
O 10 osôb vyšší každoročný úbytok zníži koniec o 140. Skrátenie po 2035
zvýši referenčný konečný stav o 825. Trend neurčuje príčinu poklesu.

Bilancie z riadkov 1–6 oboch správ používajú rovnaký typ evidencie a ročný
interval. V poradí B, D, I, O máme v roku 2023 hodnoty 93, 228, 191, 253
a v roku 2025 hodnoty 79, 201, 197, 240. Rezíduá sú nulové, zdrojové korekcie
nezistené (null). V rokoch 2021, 2022 a 2024 chýba úplná porovnateľná bilancia.
Pre každý kalendárny rok t od 2026 po 2039 ilustrácia používa osoby za
[1.1.t, 1.1.(t+1)) a vzťah P(t+1) = P(t) + B − D + I − O + C.
Opakovanie 2025 s hypotetickým C=0 dá 13 285. Pri I=O=197 vyjde 13 887
(+43 ročne, spolu +602). Tento variant nahrádza migračný predpoklad v bilancii.
Pripočítanie celého salda k trendu by migráciu započítalo dvakrát.
Dve bilancie nestačia na kalibráciu dlhodobých mier.

**Vek iba pozorovaný.** SODB 1.1.2021, Lexikón IV, CSV záznam 2498 (PČ 2496),
stĺpce 10–15. Z 16 199 osôb pripadá na 0–14 rokov 2 138, na 15–64 rokov
10 965 a na 65+ rokov 3 096. Mestský stav je vyšší o 333. Sčítanie ostáva
samostatné. Chýba kompatibilný vek podľa pohlavia k otvoreniu, veková plodnosť,
prežívanie a migračné profily. Projekcie veku, žiakov, seniorov, služieb
a starostlivosti sú unavailable. Časti obce sa neprojektujú.

## D · reprodukcia

V izolovanom Python 3.12 použi z koreňa repozitára nasledujúci postup.
Pre úplnú regresiu doinštaluj aj piny z dev, audit a spatial.
WORK je samostatný lokálny adresár so súbormi stocks.html, balance2023.html,
balance2025.html a lexicon.csv podľa vyššie uvedených pinov a s adresárom
territory z 1A. Nový snapshot bol získaný samostatne cez
`municipal-framework resolve-territory --country SK --code 513997 --registry ZBGIS --type municipality --snapshot territory --refresh zbgis`.
Pri zmene bajtov vyžaduje postup nový audit selektorov, práv, vydania a
kompatibility aj nové piny. Premenlivá webová stránka nemusí vrátiť tú istú verziu.
Skript zostavuje lokálny výrez z určených buniek a odmietne odlišný manifest.

```sh
python -m pip install .
repo=$(pwd)
cd "${WORK:?}"
python "$repo/docs/sk/rebuild_handlova.py" || exit 1
cfg="$repo/docs/sk/handlova-2040.json"
municipal-framework import-demography --country SK --code 513997 --registry ZBGIS \
  --manifest manifest.json --originals objects --territory-snapshot territory \
  --manifest-sha256 9e0e5d6d6bcc44349cfc7ef6ca3f4508e834fa08a629a83eee67d55c6ac437fd \
  --territory-sha256 ffe9085ff68cb50ae1cc8398941907b57dfd144e57d3c5d0112a49e374821a77 \
  --offline --out out || test "$?" = 5 || exit 1
for dest in a b
do
  municipal-framework project-demography --country SK --code 513997 \
    --input out/41f949b55d7ac13b0eed4a9e7a65c08624023488434971046371c38c10113f95 \
    --manifest manifest.json --originals objects --territory-snapshot territory \
    --scenario-config "$cfg" --end-year 2040 --offline --out "$dest" \
    || test "$?" = 5 || exit 1
done
diff -r a b
```

[Konfigurácia](handlova-2040.json) je dôveryhodný záznam kontroly vstupov.
[Schéma konfigurácie](../../src/municipal_framework/schemas/projection-config.schema.json)
určuje štyri povinné SHA-256 (manifest, snapshot, observations.json a checks.json),
register, obec, vydavateľa, definíciu, série, začiatok, posledný tréningový
a otvárací rok, poradie zmien, komponenty (repeat_latest alebo off) a hranice.
Iná obec potrebuje vlastnú overenú konfiguráciu s úplným ročným radom
neprekrývajúcich sa stavov zo správ, zhodnou webovou kontrolou a samostatným
cenzovým profilom troch tried. Samotný hash nepotvrdzuje autoritu zdroja.
Syntetický manifest vyžaduje --synthetic. Žiadny sieťový režim projekcií.

Opätovná normalizácia 1C overuje schému, územie, dokumenty, dôkazy a selektory.
Vyžaduje sa bajtová zhoda oboch JSON vrátane analytického odtlačku, pokrytia
a všetkých 30 kontrol (19 súčtov pohlaví, šesť bilancií, tri medzery, vek
a rozdiel mesto/SODB). Kontrola nepoužíva execution.json ani odvodené CSV ako vstup.
[Schéma výsledku](../../src/municipal_framework/schemas/demography-projection.schema.json)
používa demography-projection/1.0.0. Väzba vedie od evidence.stock_cells,
balance_checks a profile cez ID kontrol a pozorovaní po evidence.id, selektor
a zdrojový SHA-256 v observations.json. V CSV je spoločným kľúčom fingerprint.
Hodnoty relative sú bezrozmerné podiely. Zvyšné chyby a stavy sú v osobách.

Kódy sú 2 pre syntax, 6 invalid pre chybu integrity alebo neplatný výpočet,
7 source_unavailable pre nedostupný vstup a 5 partial pre tento kontrakt.
Celok môže mať stav resolved, kód 0 pre úplné vyriešenie je rezervovaný.
Celý pilot ostáva PARTIAL aj pri úspechu technických kontrol.
Použitie celku iba na podmienené porovnania so všetkými obmedzeniami.

Identita je SHA-256 kanonického JSON z kontraktu, metódy annual-differences/1.0.0,
konfigurácie, horizontu, odtlačku 1C a príznaku synthetic.
Atómové premenovanie publikuje adresár pod odtlačkom. Rozdiel existujúceho
výsledku zastaví zápis. Časy ani cesty do identity nevstupujú.

| Výstup | SHA-256 |
|---|---|
| fingerprint | b83887845a5d9d74166aee21a2ef944f9a05acdab625ec03637bcca55ff5053a |
| manifest.json | adf6b0eea8d4e17f3756c52920fa41dc479fe9bd8d67b5ed5f9b2d0e4560e2d5 |
| projection.json | 0a9d97046a18b379b5d9c06a688e3bb849021aaa1bd205bf648c77189ef81e24 |
| annual.csv | e6e2a0db76f35a45d00d51dc01a4779fdb2ee0024fd8424aadb48af9022e323a |
| components.csv | 7f5d3592626d210aefe802a35d64c8b3df21e49e036ca07fb6111aa119be2aee |
| holdout.csv | 4590c81c6cf3c3a6188707498382cfa8695dbf3acc140e505df02fd359e001a2 |
| observations.csv | bbd87daddebc610c5ac85d54bb6c0e80bb9ccc9241949c5c2dbecac4b6601a62 |
| observations.json | fbac59f631af1819e7db90a0ce6b9c44128e361bc38265f7b89ff042061e751f |
| checks.json | ce36b4aa4a15aca1fe317301af8b6b95b693cf7b6b22e04f20cc3ff6ebab4ff4 |

### Overenia v Python 3.12.14

| Úkon | Kód | Výsledok |
|---|---:|---|
| python -m pip install . | 0 | 3,587 s, izolovaný wheel |
| municipal-framework --help | 0 | 0,335 s |
| municipal-framework project-demography --help | 0 | 0,367 s |
| Rekonštrukcia a import 1C | 5 | 0,859 s, partial, synthetic=false |
| Dva offline behy | 5, 5 | 0,473 a 0,444 s, diff -r 0, osem zhodných súborov |
| Nezávislá obnova manifestu a opakovaný import aj projekcia | 0, 5, 5 | cmp a diff -r 0 |
| python -m pytest -q tests/test_sk_projection.py | 0 | 4 prešli za 0,58 s vrátane blokovanej siete, kódov 6 a 7 |
| python -m ruff check . | 0 | 0,152 s |
| python -m pytest | 0 | 334 prešlo, 0 preskočených, 0 zlyhalo za 124,53 s |

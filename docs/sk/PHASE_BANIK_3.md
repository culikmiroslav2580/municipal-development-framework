# BANÍK 3 – súkromné analýzy eGov (SQL prototyp)

Stav 23.12.2026. Nadväzuje na 2C. Bez UI, modelu, platených API a nasadenia.
Vlastný autorizovaný lokálny snapshot z EGOV 1 (22.12.2026), 35 283
unikátnych dokumentov, od 23.4.2020 do 22.12.2026. Portál pri importe
uvádzal 35 294, rozdiel 11 nie je vysvetlený. Import neobsahuje
potvrdenie, že sumy predstavujú skutočné výdavky. RSS je len signál.
Zdroj: https://zmluvy.egov.sk/Egov/contracts/place:337 .

## Čo modul vie
- Počet zverejnených dokladov a uvedená suma v centoch (integer SQLite),
  oddelene faktúra, objednávka, zmluva, dodatok alebo výpoveď. Nedochádza
  k sčítaniu rôznych typov. Záporné hodnoty, nuly a chýbajúce sumy zvlášť.
- Čas: dátum zverejnenia (vrátane koncového dňa), nie dátum podpisu,
  úhrady alebo plnenia. Pre obdobie mimo rozsahu explicitný príznak.
  Základný ročný filter sa odvodí len pri jednoznačnom roku; relatívny
  mesiac, viac rokov a komplexné dátumy vyžadujú vstupné hranice.
- Sumy podľa jednotlivých režimov DPH; bez spoločnej sumy pri rozdielnych
  režimoch alebo neznámom DPH. Nulový počet nie je nulová suma. Aj suma
  jednej skupiny s chýbajúcimi hodnotami je iba suma známych dokladov.
- Mesačné rozdelenie podľa DPH, najnovších max. 10 odkazov na detail
  podľa publikovania, max. 5 ukážkových zdrojových odkazov pre súhrn.
- Témy: Nová Lehota, Morovno, fara (nezamieňať s Farňa/Farná),
  brigády pri fare, komunikácie/údržba ciest, MHD. Ide o zhodu slov
  v poli predmet, nie geografické priradenie, účtovnú klasifikáciu,
  dôkaz rekonštrukcie ani úplný súčet všetkých výdavkov na projekt.
  Nenájdená zhoda neznamená neexistenciu výdavku.
- Súkromný rebríček max. 10 kandidátov firiem podľa počtu záznamov
  zvoleného typu. Heuristika korporátnej koncovky názvu + 8-miestne IČO,
  zoskupenie podľa IČO a aspoň 3 doklady. Neoverené v registri právnických
  osôb; nepokrýva všetky právne formy ani živnostníkov; počet dokladov
  neznamená počet verejných obstarávaní ani objem vyhratých zákaziek.
  Nevracia IČO, DIČ, adresy, poznámky, podpisujúce osoby alebo raw_json.

## Bezpečnosť
- Predvolene route finance stále vracia private_data_review_required.
  Iba dôveryhodná lokálna konfigurácia explicitne odovzdá snapshot.
  Cesta k súboru nesmie byť parameter verejného HTTP/LLM nástroja.
- SQLite mode=ro, query_only, trusted_schema OFF; fixné SQL šablóny,
  viazané parametre, allowlist typov, tém a metrík, 3660-dňový limit,
  500 MB limit snapshotu, 10 s SQLite progress budget, 1 s busy timeout.
  Nejde o kompletný production sandbox; iba dôveryhodný importovaný súbor.
- Kontrola metadát, počtov typov, hraníc dátumov a meny/súm. Kontrola
  zhody metadát sama osebe nedokazuje autenticitu alebo úplnosť exportu.
- Žiadne LLM API, posielanie snapshotu ani surového JSON tretím stranám.
  Výstup vždy označený private_snapshot_only a public_release_approved=false.
  Verejná publikácia vyžaduje samostatný audit práv, ochrany súkromia,
  finančnej metodiky a datasetu; nepripájať do verejného chatu v 4 bez neho.

## Použitie (iba privátne)
```bash
python tools/banik.py "Koľko mesto investovalo do Novej Lehoty?" \
  --private-egov /private/handlova.sqlite --document-type invoice \
  --metric summary --period-start 2026-01-01 --period-end 2026-12-22
python tools/banik.py "Aké zmluvy mesto zverejnilo?" \
  --private-egov /private/handlova.sqlite --document-type contract \
  --metric latest --topic all --period-start 2026-12-01 --period-end 2026-12-22
python tools/banik.py "Ktorí dodávatelia majú najviac objednávok?" \
  --private-egov /private/handlova.sqlite --document-type order \
  --metric supplier_count --topic all --period-start 2026-01-01 --period-end 2026-12-22
python -m unittest discover -s tests -p 'test_banik*.py' -v
```
Modul vyžaduje explicitnú metriku, typ dokladu, obdobie a tému (alebo all).
Otázky na skutočne zaplatené prostriedky zatiaľ dostanú iba upozornenie a
po explicitnom výbere výpočet publikovaných dokladov, nikdy potvrdené platby.

## Akceptácia
19 nových + 76 predchádzajúcich dostupných metód = 95/95 PASS.
compileall PASS. Na skutočnom 46 MB snapshote: PRAGMA quick_check OK;
nezávislé SQL počty všetkých 5 typov a sumy režimov DPH zhodné
s adaptérom pre všetkých 35 283 záznamov; mesačné/témové/zdrojové/
dodávateľské dotazy úspešné. SHA256 originálu pred a po nezmenené.
Syntetické testy bez súkromných údajov; GitHub workflow len offline testy.
Surové dáta, konkrétne súkromné výsledky, export ani SQLite nie sú v PR.
Úplný checkout, globálna regresia a lint, Actions beh a UI neoverené.

## Ďalej
BANÍK 4: chat UI, deterministické nástroje, citácie a rozpočet LLM.
Finančná verejná vetva ostáva blokovaná až do schválenia metodiky,
práv distribúcie, datasetu a bezpečnostnej kontroly; najprv privátny pilot.

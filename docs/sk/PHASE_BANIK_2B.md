# BANÍK 2B – regionálna doprava

Stav 23.12.2026. Nadväzuje na BANÍK 2A. Bez LLM, bez UI, bez nasadenia
a bez plateného API. Odpovede predstavujú plánovaný cestovný poriadok,
nie potvrdenie aktuálnej jazdy.

## Overené zdroje, distribučné práva
- ŽSR: pôvodný katalóg `ca4cb74c-7192-4198-b074-34acd9d295e7` mal
  licenciu CC0, ale odkaz na ZIP presmeroval na HTML informačnej stránky.
  Nový oficiálny dataset:
  https://data.slovensko.sk/datasety/ebeeedf1-aca2-451a-bdc0-35d536714888 .
  Dotaz do https://data.slovensko.sk/api/sparql potvrdil distribúciu
  `14dd62d5-ea7c-487f-b392-6158b103eb60`, download URL a
  licenciu CC-BY-1.0 pre autorské dielo, databázu a osobitné právo.
  Zdroj: Železnice Slovenskej republiky, iTranSys, s.r.o.;
  https://creativecommons.org/licenses/by/1.0/ .
  Transformácia: výber, normalizácia, výpočet trás (Baník).
  Stiahnutý originálny ZIP: https://data.slovensko.sk/download?id=65f12583-ddfc-4363-a82f-371cf62dd4ec .
  SHA-256 `c6a018aadbe32b8d301c7830e3ac2849dbc4c291d7dba2117981301d6cf8da66`;
  feed_version 20261218; platnosť 13.12.2026–11.12.2027.
  Nie je to licencia na používanie PDF ŽSR, ktoré majú vlastné podmienky.
- SAD Prievidza: oficiálny zoznam liniek
  https://www.sadpd.sk/primestska-doprava-cestovne-poriadky/ ,
  307426 a 307427. Kandidát GTFS cez Transitous/Transiq bol dostupný
  23.12.: 603 zastávok, 61 trás, 1813 záznamov spojov, 10553 stop_times,
  kalendár 22.8.2026–11.12.2027. Repozitár
  https://github.com/public-transport/transitous/blob/main/feeds/sk.json
  neuvádza pre tento zdroj licenciu; dáta preto nie sú publikované,
  ani používané na odpovede. Audit bez raw dát, hash v registri.
  Získať explicitné podmienky/licenciu od poskytovateľa alebo dohodnúť
  autorizovanú API integráciu. Nezamieňať kódovú licenciu Transiq
  za licenciu dát.
- CP: dokumentované bezplatné predvyplnené URL
  https://www.inprop.sk/files/products/tt/CP_API.pdf . Žiadne
  scrapovanie, iframe, vkladanie externých výsledkov alebo auto-submit.
  Reálny GET test ukážkového verejného odkazu vrátil HTTP 200 s oboma
  názvami zastávok vo formulári; výsledky neboli preberané.
- Poloha vlakov: odkaz na oficiálnu stránku ŽSR. Živé GTFS-RT API
  nie je schválené ani nakonfigurované; neuvádzať žiadne odhadované
  meškanie, zrušenie ani výluku.

## Implementácia
- Lokálny GTFS ZIP importér, kontrola limitov, SHA-256, verzie, platnosti,
  jedinečnosti, kalendárov a sekvencií. Neextrahuje ZIP na disk.
  Ukladá len identifikátory a názvy verejných staníc, časy, označenia
  vlakov, kalendár a výnimky; bez údajov z agency.txt, bez celého ZIP.
- Originál obsahuje 907 stop záznamov, 2293 routes, 2459 trips,
  31268 stop_times. Vybraný výrez pre uzly Handlová, Prievidza,
  Horná Štubňa, Vrútky: 153 staníc, 240 záznamov vlakov
  (21 prechádza Handlovou), 4584 stop_times, 30 kalendárov, 669 výnimiek.
  Dátový súbor nie je celoslovenský plánovač.
- Priame vlaky alebo najviac jeden prestup na rovnakom ID stanice;
  konzervatívne 10–120 min na prestup, do 12 h od odchodu alebo pred
  požadovaným príchodom. Žiadne implicitné prepojenie iných zastávok
  podľa podobnosti názvu; lokálny čas Europe/Bratislava, časy nad 24:00
  zachované na správny deň; plánované časy nie sú časové odhady GPS.
  Sviatky a výnimky majú prednosť pred pravidelným kalendárom.
  Nie je optimalizácia pešieho presunu, výluk, cien, dostupnosti miest,
  viac ako jedného prestupu či zmeny hodín DST ako presné trvanie.
- Pri neznámych staniciach, chýbajúcich dátach, mimo platnosti a
  autobusoch: predvyplnený CP. Pri kombinácii MHD/vlak/autobus:
  offline len vlaky, kompletný multimodálny výpočet cez CP po kliknutí.
  Žiadny automatický prenos otázok na tretie strany.
- V meste avizovaná zmena grafikonu vo februári 2027:
  https://www.handlova.sk/novinka/146575/pracovne-stretnutie-ku-zeleznicnym-grafikonom-prinesie-riesenie .
  Pred cestou overiť aktuálny rozpis u dopravcu. Pinned verziu je
  nutné aktualizovať a znova overiť; automatický plánovaný refresh
  nie je nakonfigurovaný.

## Reprodukcia
```bash
python tools/banik_gtfs.py rail_official.zip --output config/banik_rail_2027.json
python tools/banik_gtfs.py bus_candidate.zip --source bus --audit-only
python tools/banik.py "Kedy ide vlak?" --date 2027-01-14 --time 08:00 --from-stop Handlová --to-stop Prievidza
python tools/banik.py "Kedy ide vlak?" --date 2027-01-14 --time 11:00 --from-stop Handlová --to-stop Prievidza --arrive-by
python tools/banik.py "Kedy ide autobus?" --date 2027-01-14 --time 08:00 --from-stop Handlová --to-stop "Žiar nad Hronom"
python tests/test_banik_transport.py -v
```
Oficiálny archív sa dá opätovne importovať len pri zhode pripnutého
SHA; nový archív vyžaduje prehodnotiť zdrojové metadáta.
Výstup opakovaného importu bol byte-identický (SHA-256
`6e77dc6183816708c3885d4f3855334ddb561c12f140f9925142ccf8c334d25b`).

Príklad regresie: 14.1.2027 po 8:00 Handlová 09:59 → Prievidza
10:32 (Os 7509). Manuálna kontrola s traťovou tabuľkou ŽSR 145.
Druhý príklad: Handlová 10:11 → Vrútky 11:35, Ex 610
12:09 → Bratislava hl.st. 14:18. Zmena grafikonov či výluka možná.
Testy: 18 nových + 16 BANÍK 2A + 8 BANÍK 1 + 17 EGOV = 59/59
cielených metód PASS. compileall PASS. Full checkout, globálna
regresia a lint nie sú dostupné. Ani verejné nasadenie nebolo vykonané.

## Ďalej
Pred verejnou prevádzkou: potvrdiť licenciu SAD/NAP a GTFS-RT,
validovať dátové spoje medzi MHD a vlakom/autobusom, nové MHD 2027,
automatické aktualizácie a monitor čerstvosti. BANÍK 2C – prevádzky,
reštaurácie, obchody a otváracie hodiny s overenými zdrojmi.

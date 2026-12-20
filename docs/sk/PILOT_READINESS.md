# Handlová 2040 – stav pripravenosti po audite

**Dátum kontroly: 20. 12. 2026.** Projekt je výskumný, nezávislý pilot pre rozhodovanie samospráv. Nie je oficiálnym systémom Handlovej, poradenským stanoviskom ani garantovanou platenou službou.

| Nedostatok z externého auditu | Stav a dôkaz |
|---|---|
| P0.1 – DPFO a rozpočtový simulátor | PR #26; oddelené príjmy, výdavky a scenárové predpoklady; nezávislá odborná recenzia stále potrebná. |
| P0.2 – šum v legislatívnom radare | PR #25; prioritizované signály, oddelený archív a RSS. |
| P0.3 – zber výziev | PR #27; overený ITMS21+, kalendár, oddelenie preskúmaných prípadov a automatického výberu. |
| Trh práce | Týždenný zberač automatických validovaných aktualizácií, zdroj ÚPSVaR; prvý úplný dostupný výrez január–november 2026. |
| Demografická neistota | Samostatná citlivosť na najhorší doložený ročný úbytok, nie štatistický interval; kohortný model stále chýba. |
| Nezávislá recenzia | Otvorené; automatické testy a kontrola zdrojov ju nenahrádzajú. |
| Prevádzkovateľ, kontakt, doména, zmluva, ochrana údajov a SLA | Otvorené; pilot jasne uvádza obmedzenia. Nevymýšľať právnickú osobu ani záväzky. |
| Pôvod a licencia | README explicitne uvádza český upstream a licencie. Obchodnú stratégiu musí schváliť vlastník. |
| Prenositeľnosť | Otvorené; konfigurácia iba Handlová. Druhé mesto a meranie času ešte neprebehli. |
| ŠÚ SR, bývanie a priestorové vrstvy | Otvorené; nedostupnosť údajov sa nepovažuje za nulu. |

## Trh práce 2026 a následné aktualizácie

[ÚPSVaR – mesačné štatistiky miest a obcí](https://www.upsvr.gov.sk/statistiky/mesacne-statistiky-miest-a-obci.html?page_id=1009850).
Dňa 20.12.2026 bolo úspešne stiahnutých všetkých 11 zverejnených mesačných XLSX
z [ročníka 2026](https://www.upsvr.gov.sk/statistiky/mesacne-statistiky-miest-a-obci/2026.html?page_id=1500350).
Existujúci validátor kontroloval obdobie, hlavičky, set 52 obcí, konzistentnosť
počtov a PDU, vrátane tabuliek žien; 1144 kontrol PDU. V novembri Handlová
667 UoZ, 597 disponibilných v PV, OPV 10191, PDU 5,86 %; vážený okresný
súhrn 4,13 %. Údaje sú predbežné a nevyjadrujú mieru nezamestnanosti VZPS.
December nebol zverejnený; nie je nula.

Zberač `portal/collect_labour.py` objavuje oficiálne ročníky a XLSX, zachováva
dátum kontroly, URL a SHA-256 každého originálu. Ak chýba predtým publikovaný
mesiac, zmení sa štruktúra alebo zlyhá stiahnutie, zachová celý posledný overený
snapshot a označí chybu. Každý týždeň sa kontroluje aktuálny ročník; na prelome
rokov aj nedokončený predošlý. Bez zmeny hashu sa existujúce validované hodnoty
znovu použijú. Originály sa nezverejňujú. Vlastník 20.12.2026 schválil automatickú publikáciu overených údajov o trhu práce. Zber má iba právo čítať repozitár a ukladá 30-dňový audítorský artefakt. Samostatná publikačná úloha po úspešnej validácii preberie iba dátový JSON z toho istého behu, kontroluje zachovanie histórie, znovu zostaví portál, spustí testy interakcií a povoľuje zmenu iba snapshotu, jeho verejnej kópie a dvoch odvodených stránok. Pri chybe sa produkcia nemení. Pri súbežnej zmene main sa push bez force odmietne. Použiť `python3 portal/collect_labour.py`
(po inštalácii openpyxl 3.1.5) a `python3 portal/build.py`.
Offline replay s explicitne uloženými originálmi: `--local-index`,
`--local-year`, `--local-workbooks`.

## Register kalkulačiek a zmeny sadzieb

| Nástroj | Verzia predpokladov | Zdrojová kontrola | Nezávislý odborník |
|---|---|---|---|
| SOZA | 2026 platný sadzobník / 2027 návrh, rozsah podľa kalkulačky | 19.12.2026, [SOZA](https://www.soza.sk/pouzivatelia-hudby/sadzobniky-a-tlaciva-organizujem-podujatie) | čaká |
| PPO | časová verzia 406/2025 od 1.1.2027, mesačné stropy | právny podklad 19.12.2026; oficiálne sumy porovnané 20.12.2026, [MPSVR](https://employment.gov.sk/sk/rodina-socialna-pomoc/prispevok-pomoc-pri-odkazanosti/vyska-prispevku.html) | čaká |
| Rozpočet | P0.1, kotvy MF a scenáre po PR #26 | [metodika P0.1](P0_1_ROZPOCTOVY_SIMULATOR.md) | čaká |

Kontrola PPO 20.12.2026: oficiálne formálne stropy I–V sú 236,50; 473;
617; 858,50; 1038,50 EUR; kombinovaný režim IV/V 90/270 EUR. Zhodujú sa
s aktuálnymi konštantami kalkulačky, takže neboli zmenené. Rozpor s nižšími
sumami v tlačovom zdroji auditu sa nerieši preberaním tlačového údaja.
Výpočet nie je nárok jednotlivca ani právny záver.

Pri zmene parametrov: nový primárny zdroj a časová verzia, rozdiel stará/nová
hodnota a rozsah, nezávislý prepočet hraničných prípadov, regresné testy,
záznam kontroly, explicitná akceptácia človekom. Radar nesmie automaticky
prepísať sadzby. Bez recenzie nesmie byť nástroj označený ako právne alebo
odborne schválený.

## Pred pilotnými rozhovormi a pred predajom

Pred rozhovorom: zrozumiteľne uviesť, že ide o prototyp; získať spätnú väzbu
od prednostu a ekonóma na konkrétne pracovné úlohy. Pri nezávislej recenzii
zaznamenať meno a kvalifikáciu recenzenta so súhlasom, verziu nástroja,
rozsah, zistenia a výsledok (schválené / s výhradami / neschválené).
Nezávisle posúdiť najmä demografiu (úplnosť, scenáre), financie (DPFO,
základňa), PPO (režimy a neúplné údaje) a SOZA (tarifné kategórie a status).

Pred komerčnou službou: vlastník musí určiť zmluvný subjekt, fakturačné údaje,
oficiálnu doménu a kontakt, právne posúdené podmienky a ochranu údajov, realistické
SLA, proces aktualizácie, hlásenia chyby a opravy, schválenie licenčnej stratégie.
Druhý pilot zvoliť podľa dátovej dostupnosti a záujmu mesta, zmerať skutočné
hodiny od získania zdrojov cez validáciu po akceptáciu; cieľ auditu pod 40 h
je hypotéza, nie dosiahnutý výsledok. Žiadny záväzok ani partnerstvo sa nepredpokladá.

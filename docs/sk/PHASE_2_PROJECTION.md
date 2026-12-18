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

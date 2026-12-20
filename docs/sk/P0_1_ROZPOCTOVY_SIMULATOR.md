# Handlová 2040 · P0.1 Rozpočtový simulátor

Overenie 20. 12. 2026. Finančný rok 2025 je účtovná základňa. Simulátor na stránke kalkulačiek vracia ročné nominálne toky 2026–2040 a zostatky istín na konci roka. Používa eurá vo formulári a centy v účtovných identitách.

## Diagnóza

V revízii a27021b sa pri úplne nulových tempách a citlivostiach opakovalo saldo 2025 aj v roku 2040. Aritmetika odčítania bola správna. Zapnutím variability výdavkov pri pôvodnom nulovom podiele DPFO citlivom na populáciu však bolo možné zmenšiť iba náklady. Rovnaký smer bol zabudovaný aj v samostatnej tabuľke fázy 4: nominálny príjmový šok bol spoločný pre všetky populačné dráhy. Kalkulačka navyše používala populáciu rovnakého roku aj pre DPFO. P0.1 nahrádza aktuálnu tabuľku na stránke financií odkazom na spoločný simulátor. Historická správa a pôvodné pripnuté výsledky zostávajú reprodukovateľné.

## Podklady a hranice použitia

- **Účtovná skutočnosť.** Záverečný účet 2025, bežné príjmy vrátane RO 17 562 330,07 €, bežné výdavky 16 902 964,47 €, DPFO 6 242 952,33 €, identifikované bežné granty/transfery samotného mesta 8 412 743,10 €. Prípadné ďalšie transfery RO sú v reziduálnej zložke. Historické granty 93 529,31 € sú kapitálové. Úroky podľa prehľadu dlhovej služby sú 46 664,73 € a vykázané bankové úvery a výpomoci 542 700,89 €. [Účet mesta](https://www.handlova.sk/zverejnovanie/detail/523730/zaverecny-ucet-mesta-za-rok-2025) a [rekonštrukcia jednotlivých riadkov](PHASE_4_FINANCE.md).
- **Zákon.** § 2 zákona 564/2004 určuje obciam spolu 53 % (výhrada § 7c súvisí s rokom 2014). § 4 upravuje podklady, čas prevodov a vyrovnanie. Národnú percentuálnu sadzbu už druhýkrát nenásobíme sumou MF priradenou mestu. [Znenie od 1. 5. 2026](https://static.slov-lex.sk/static/SK/ZZ/2004/564/20260501.print.html), [od 1. 1. 2027](https://static.slov-lex.sk/static/SK/ZZ/2004/564/20270101.print.html).
- **Rozdelenie medzi obce.** § 2 NV 668/2004 a prílohy 1–4 používajú populáciu (28 %, z tejto časti 57 % s korekciou nadmorskej výšky), veľkostne upravenú populáciu (38,9 %), školské jednotky (27 %) a počet obyvateľov 62+ (6,1 %). Pri populačných kritériách je rozhodný 1. január predošlého roka. Zákonný mesačný výsledok sa zaokrúhľuje na eurá. [Rok 2026](https://static.slov-lex.sk/static/SK/ZZ/2004/668/20260101.print.html), [od roku 2027](https://static.slov-lex.sk/static/SK/ZZ/2004/668/20270101.print.html).
- **Oficiálny rozpočtový podklad.** MF SR, obec 513997, v oboch PDF s. 9. Rok 2026 obsahuje zúčtovanie 2025 a rok 2027 zúčtovanie 2026. Zmena medzi rokmi preto nevyjadruje čistú demografickú elasticitu. [Register MF SR](https://www.mfsr.sk/sk/financie/verejne-financie/fiskalna-decentralizacia/).

| Vydanie MF | Počet obyvateľov | Prepočítané školské jednotky spolu | 62+ | Ročný podiel vrátane zúčtovania | SHA-256 PDF |
|---|---:|---:|---:|---:|---|
| [September 2026](https://www.mfsr.sk/files/archiv/89/obce_prognoza-sept2026.pdf) | 15 457 | 14 725,4 | 4 047 | 6 870 231 € | f6fe5de962d6df6a2867035737e1a02650b62ac1af5a7d508a0476f1c1df93f7 |
| [Rozpočet 2027](https://www.mfsr.sk/files/archiv/98/Obce_rozpocet_2027.pdf) | 15 289 | 13 920,6 | 4 085 | 7 121 526 € | 6b69d91059e7db28cbbe57c221ec28079680b66cb93f3b837a75b2f2b4ec6604 |

## Scenárové výpočty

Pre roky 2026/27 sa použije zverejnená suma MF. Pre ďalšie roky je DPFO = podiel MF 2027 × (1 + g)^(t−2027) × [1 + e × (P(t−1)/P(2026) − 1)]. Rast g zastupuje nominálny vývoj spoločného výnosu pri inak stabilnom rozdelení. Hodnota e je nastaviteľný podiel citlivý na demografiu. Referenčných 0,669 sa opiera o súčet dvoch národných populačných váh. Skutočná lokálna elasticita závisí od zložiek pridelených Handlovej a od celoštátnych menovateľov. Konštantná časť zastupuje ostatné kritériá. Možno vyskúšať hraničné hodnoty od 0 do 1.

Populačný index používa mestskú sériu (15 595 k 1. 1. 2026) v čitateli aj menovateli. Rozdiel voči evidencii MF sa teda nepremietne do úrovne príjmov už v prvom kroku. Po roku 2027 predpokladáme stabilný režim a používame celý ročný podiel vrátane zúčtovania ako aproximáciu základne. Samostatnú výšku jednorazového vyrovnania, budúci národný výnos, školské zbery, počty seniorov, zákonné zmeny ani budúce menovatele nemáme. Dlhodobý výsledok je podmienený odhad.

Od roku 2025 sa samostatne indexujú bežné granty mesta a zvyšné príjmy po odpočítaní grantov aj DPFO. Prevádzková základňa je bežný výdavok bez historického úroku. Rozdelí sa na mzdy, energie a zvyšok. Podiely miezd a energií sú **predpoklady**, spolu najviac 100 %. Centový zvyšok dostane posledná zložka. Každý kôš má práve jeden nominálny index vrátane cenového rastu. Inflácia zvyšných nákladov sa nepripočíta k rastu miezd alebo energií. Nákladový faktor je 1 + v × (P(t)/P(2026) − 1). Predpoklad rovnakého variabilného podielu v každom koši možno stresovať.

| Predvoľba | Populačná dráha | Ročný rast DPFO / zvyšku príjmov / bežných grantov | Mzdy / energie / ostatné náklady | Kapitálový grant za rok |
|---|---|---|---|---:|
| Optimistická | nižší úbytok | 3 / 3 / 3 % | 3 / 2 / 2 % | 93 529,31 € |
| Referenčná | referenčná | 2 / 2 / 2 % | 3 / 2 / 2 % | 93 529,31 € |
| Pesimistická | vyšší úbytok | 1 / 1 / 1 % | 4 / 4 / 3 % | 93 529,31 € |
| Stresová | vyšší úbytok | 0 / 0 / 0 % | 5 / 7 / 4 % | 0 € |

Ide o ilustračné kombinácie bez priradenej pravdepodobnosti. Spoločné nastavenia sú 45 % mzdy, 8 % energie, 10 % variabilné výdavky a ročná nominálna investícia 253 444,40 € podľa kapitálových výdavkov vrátane RO v roku 2025. Nulové nové úvery, splátky a dodatočný úrok sú predpoklady pri chýbajúcom budúcom harmonograme.

## Dlhová služba a kontrolné identity

Pôvodný úrok sa prenáša podľa pomeru otvorenej istiny k vykázanej istine ku koncu 2025. Je to citlivostná aproximácia bez kalibrácie zmluvnej sadzby. Dodatočný úrok označuje výdavok nad túto základňu. Nový úver má vlastný splátkový kalendár. Predbežný zákonný test § 17 zákona 583/2004 vyžaduje samostatné doložené základne. [Znenie 2026](https://static.slov-lex.sk/static/SK/ZZ/2004/583/20260101.print.html).

- Bežné saldo = DPFO + identifikované bežné transfery + zvyšné príjmy − prevádzka − pôvodný, dodatočný a nový úrok.
- Peňažné saldo = bežné saldo + kapitálový grant − investícia + čerpanie úveru − splátky oboch istín.
- Kumulovaný nedostatok sčíta iba záporné ročné peňažné saldá bez použitia rezerv. Položky sú v bežných cenách príslušného roka. Model nepokrýva všetky finančné operácie mesta.

## Reprodukcia a regresia

Spustiť `node portal/check-budget-impact.cjs`, `python -m pytest -q` a browser workflow. Nezávislá kniha v `tests/test_budget_reference.py` počíta z podkladových súm s Decimal, ročným reťazením a zaokrúhlením HALF_UP. Porovnáva ročné príjmy, výdavky, obe saldá a kumulované nedostatky vo všetkých 60 riadkoch. Demografická regresia pri inak referenčných predpokladoch dáva v roku 2040 pri nižšom úbytku bežné saldo −344 417,87 € a pri vyššom −477 462,69 €. Používateľ môže nastaviť vyššiu schopnosť znižovať výdavky alebo slabšiu príjmovú citlivosť a dostať iný smer výsledku.

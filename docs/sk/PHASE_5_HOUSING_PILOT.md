# Handlová · lokálny pilot bývania 2021

Pracovný návrh z main f240295d. Rozsah celej fázy a práva na šírenie
mapových vrstiev zostávajú otvorené. Zdrojom je ŠÚ SR, SODB 2021,
[Štatistický lexikón obcí, IV](https://www.scitanie.sk/statisticky-lexikon-obci),
overený 19. 12. 2026. V samostatnom pracovnom adresári s nainštalovaným
balíkom z tejto vetvy spustite:

```sh
curl -fLO https://www.scitanie.sk/storage/app/media/dokumenty/SLO2021IV.csv
python -m municipal_framework.sk.housing SLO2021IV.csv > housing.json
```

SHA-256 vstupu je v module a vo výstupe. Zmenené vydanie vyžaduje kontrolu.
CP1250, bodkočiarka, PČ 2496, 2497, 2507, 2509. Stĺpce 21, 22 a 27 od 1.
Samostatné súčty troch častí súhlasia s obcou 513997 pre 1 929 trvalo
obývaných domov, 6 032 trvalo obývaných bytov a 7 630 cenzových domácností
podľa súčasného pobytu. ZSJ sú nižšou úrovňou a nesmú sa znovu pripočítať.
Rozdiel medzi domácnosťami a bytmi neurčuje počet chýbajúcich bytov.
Výsledok je historický, bez odhadu voľných bytov alebo aktuálnej výstavby.

Dva lokálne behy dali identický SHA-256 výstupu
0976422f93fe847aae407b795bb7bd3af1f04ece72ca107de862aa460d3c2667.
Ďalej preveriť obecné údaje výstavby SK-10 a zmenu metodiky v roku 2025
pred kombinovaním rokov. Priestorové vrstvy, súradnicový systém,
prekryvy a podmienky distribúcie zatiaľ neboli overené.

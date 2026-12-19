# Handlová · územný plán a kapacita

19. 12. 2026 · základ main f96626e6 po PR #7 a #8. Stav PARTIAL.
Lokálny audit verejných podkladov, nie územnoplánovacia informácia mesta.
Fáza nepoužíva mapu na právne rozhodovanie ani na posudzovanie pozemku.

## Platnosť a vydania

[Mesto](https://www.handlova.sk/9236/uzemny-plan) uvádza VZN 1/2013,
schválené 31. 1. 2013 a účinné od 4. 3. 2013. Zverejnené dokumenty
zahŕňajú zmeny 1–3. Odkaz na [VZN 1/2013](https://www.handlova.sk/zverejnovanie/detail/84504/12013-vzn-o-uzemnom-plane-mesta-handlova-akt2012-zmeny-a-doplnky-c3)
bol nájdený aj v mestskom katalógu VZN. Stiahli sme originál vzn.pdf,
strana 1, § 1 a § 3, ktorý potvrdzuje schválenie a účinnosť ZaD 3.
Aktuálne úplné znenie s doložkou účinnosti všetkých neskorších zmien
zostáva na potvrdenie mestom. Hanpark FPB 11-1-1 bol v roku 2013
neschválenou zmenou, do výpočtu nevstupuje.

[Enviroportál k ZaD 4](https://www.enviroportal.sk/eia/detail/uzemny-plan-mesta-handlova-zmeny-doplnky-c-4)
uvádza ukončený proces SEA. Z toho nevyplýva schválenie územného plánu.
Nenašli sme doložený účinný schvaľovací akt pre ZaD 4. V3 nevyhlasujeme
za dnes úplné a účinné znenie. Aktuálna hrubá/čistá kapacita ostáva null.

## Dve doložené rozvojové lokality, návrhový horizont 2020

Zdroj b3.pdf, fyzická strana 24, tabuľka 1 (záväzná časť), a tab3.pdf,
fyzická strana 1, tabuľka 1 (smerné údaje). Tabuľku sme vizuálne čítali
a oproti záväznej časti overili výmery, podiel zastavanej plochy a podlažnosť.
Piny PDF sú v [inventári](../../src/municipal_framework/assets/sk-capacity.json).
Manuálne prepísané hodnoty sú viazané na tieto konkrétne vydania.

| FPB | Lokalita | Obytná plocha ha | Podiel zastavania | Podlažia | Navrhované byty | Osoby |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 3-2-1 | Malá Hôrka | 0,30 | 40 % | 4 | 14 | 54 |
| 5-2-5 | Pstruháre | 14,68 | 40 % | 2 | 128 | 514 |
| Spolu | | 14,98 | | | 142 | 568 |

Malá Hôrka má celkovú výmeru FPB 0,60 ha, bytová časť je 0,30 ha.
Hrubá teoretická podlažná plocha pri výpočte obytná výmera × podiel × podlažia
je 4 800 a 117 440 m², spolu 122 240 m². Pri smernom priemernom podiele
24 % je 2 880 a 70 464 m², spolu 73 344 m². Zhoda s tabuľkou 1, smerné
počty 142 bytov a 568 osôb. Nejde o nový záväzný počet bytov, ani o zostávajúcu
kapacitu roku 2026 či 2040. Nie je známe, koľko bolo realizovaných.

## Pokrytie obmedzení

Oficiálny funkčný výkres map.pdf je pripnutý, ale bez spoľahlivo overených
georeferencovaných hraníc FPB. Z katastrálnych výmer fázy 5 neodvodzujeme
plochy funkčných blokov. Územný plán výslovne rieši vodu, energiu,
plyn a telekomunikácie pre FPB 5-2-5. Nad 520 m n. m. požaduje riešenie
dodávky vody dotláčacou stanicou (b3.pdf, fyzická strana 19).
Neoverená realizácia znamená neznámu obslúžiteľnosť.

| Vrstva | Pokrytie FPB |
| --- | --- |
| Povodne, ochrana prírody, pôda, pamiatky, zosuvy | Neoverené |
| Technická infraštruktúra | Textové požiadavky, plošné pokrytie neoverené |
| Existujúce budovy | WFS nedostupné vo fáze 5 |
| Regulačné bloky | PDF, bez overenej vektorovej vrstvy |

Žiadna neoverená vrstva sa nepovažuje za prázdnu. Čistá výmera ani kapacita
reálneho pozemku sa nevyčísluje. Podmienky ďalšieho šírenia originálov a
geometrií nie sú potvrdené, preto sa do Git ukladajú iba selektory a súhrny.

Voliteľný lokálny JSON doplnok (nie právne overený) vyžaduje SHA-256,
územie 513997, CRS EPSG:5514, source, edition, selector, zones (id, geometry),
layers (všetkých sedem kľúčov v capacity.CONSTRAINTS) a buildings (id, geometry).
Vrstva má status unavailable alebo reviewed, pri reviewed aj source,
selector, coverage polygon a excluded[] polygóny. Doložené pokrytie sa
pretína, obmedzenia sa zjednocujú. Prekrývajúce sa FPB, duplicitné ID,
neplatné geometrie a obmedzenie mimo deklarovaného pokrytia sú odmietnuté.
Každá budova je alokovaná najviac raz podľa najväčšieho prieniku, rovnaké
prieniky ostávajú nealokované. Dolná hranica je plocha bez doloženého
obmedzenia v rámci spoločného pokrytia, horná aj mimo neho. Obe sú
ilustračné geometrické hranice podľa dodaných údajov, nie stavebné právo.
Neoverené vstupy nemenia stav výrobnej analýzy.

## Väzba na fázu 5

Fáza 5 obsahuje deväť podmienených celkových potrieb bývania v roku 2040.
Pripnutie housing.json zachováva presný výsledok. Historický návrh
prírastku bytov (2020) a celková potreba bytov (2040) majú rôzne horizonty
a ukazovatele. Deficit ani prebytok nemožno vypočítať. Program vracia null.

## Reprodukcia

Python 3.12, nainštalovaný balík. Uložte originály pod názvami inventára
mimo Git. `housing.json` vytvorte podľa fázy 5 presne na pripnutých dátach.
HTML je viazané na konkrétne stiahnuté vydania, nové bajty treba preskúmať.
Dva offline behy z cache:

```sh
municipal-framework audit-capacity-sk --inputs "$CACHE" --out "$CACHE/a.json" || test "$?" -eq 5
municipal-framework audit-capacity-sk --inputs "$CACHE" --out "$CACHE/b.json" || test "$?" -eq 5
cmp "$CACHE/a.json" "$CACHE/b.json"
ruff check .
python -m pytest -q
```

Kód 5 PARTIAL, 6 neplatný vstup, 7 nedostupné dáta. Pre obe reálne
spustenia kód 5 a identický sha256
afc2b2fa5bd3b1b2cab8b69d7d47dc66f95632cc07569798579f26a3cdb34d98.

Ďalší krok: potvrdenie úplného účinného znenia od mesta, vektorové FPB,
pokrytie jednotlivých obmedzení, stav sietí a budov, kompatibilná
použiteľná ponuka bývania. Až potom výpočet disponibilných jednotiek.

## Testy

Python 3.12.16, nainštalovaný balík, 404/404 testov za 135,43 s.
Prvé spustenie sa prekrylo s opätovnou inštaláciou a skončilo chybou
importu. Po dokončení inštalácie úplná sada prešla. Po doplnení pinu
VZN sme zopakovali 10/10 cielených testov, Ruff a oba reálne výpočty.

## Kontrola návrhu ZaD 4

[Mestská správa za rok 2025](https://www.handlova.sk/data/news_files/handlova.sk/133159/hodnotiaca-sprava-pr-mesta-handlova-k-31122025-automaticky-obnovene.pdf)
na s. 7 uvádza plán schválenia na 3. štvrťrok 2026. Účinnosť sa nepodarilo
overiť v [registri VZN](https://www.handlova.sk/zverejnovanie/647/vzn).
[Návrh na prerokovanie](https://www.handlova.sk/novinka/93499/navrh-upn-mesta-handlova-zmeny-a-doplnky-c-4-k-verejnemu-pripomienkovaniu-a-prerokovaniu)
preto vyhodnocujeme zvlášť. Výsledky sa nepripočítavajú k 142 historickým bytom.

* Sprievodná správa, s. 16, pridáva 16 FPB pre rodinné domy.
  Ide o 6-2-24 a v Novej Lehote 9-1-52 až 59 a 9-1-61 až 67.
* Na s. 21 a 23 má len 15 z nich údaje pre dimenzovanie sietí.
  Súčet je 588 obyvateľov pre vodu a 196 bytov pre elektrinu
  (196 × 11 kW × 0,3 = 646,8 kW). V každom z 15 riadkov vychádzajú
  traja obyvatelia na byt. Obe tabuľky vynechávajú 9-1-66.
  Neznámy počet zostáva null. Súčet nevyjadruje disponibilné bývanie.
* Opis ÚPC 6-2 na s. 18 spomína násyp, komunikácie a rekreáciu.
  Treba preveriť vzťah k IBV 6-2-24. Pre 5-2-5 treba overiť tlak vody
  nad 520 m n. m. (s. 22). V [rozhodnutí OÚ, s. 8](https://www.handlova.sk/data/news_files/handlova.sk/113655/rozhodnutie-ou-pd-strategicky-dokument.pdf)
  sa líšia stanoviská k budúcej kanalizácii v Morovne a Novej Lehote.

### Reprodukcia

V prostredí s doplnkom spatial uložiť archív z poľa archive v
[src/municipal_framework/assets/sk-zad4.json](../../src/municipal_framework/assets/sk-zad4.json)
ako zad.zip a odpoveď z obec.gml → url v
[sk-housing.json](../../src/municipal_framework/assets/sk-housing.json) ako city.gml.
Originály ponechať lokálne. Ďalšie kroky fungujú offline.

```sh
python -m municipal_framework.sk.plan_review zad.zip city.gml > review.json
sha256sum review.json
```

Dve zhodné spustenia dali SHA-256
`b07d0eb073ecbf2e5b1de3e0864184b439e87f68ba49de46fbb11cd2167f7fee`.
Kontrola overí odtlačky 21 PDF a normalizovanej hranice mesta.
Z každého z 19 regulačných listov vezme rohy najväčšieho mapového rámu
(GPTS), prevedie ich z EPSG 4326 do 5514 a zjednotí plochy.
Prienik rámov s obcou tvorí približne 99,96 % jej plochy. Rámy môžu
zahŕňať aj prázdne miesta. Pokrytie regulatívmi ostáva neznáme.
Úspešný beh kontroly znamená úspešné načítanie návrhu. Stav kapacity
v JSON aj v samostatnom audite ostáva PARTIAL.

### Žiadosť mestu

**Predmet – Handlová, aktuálny územný plán a kapacita bývania**

Dobrý deň,

prosíme o odkazy alebo dostupné podklady k aktuálnemu stavu územného plánu Handlovej.

1. Ktoré znenie je účinné? Prosíme o úplné znenie, uznesenie, VZN a dátum účinnosti posledných zmien vrátane informácie o stave ZaD 4.
2. Máte k dispozícii vektorové hranice FPB, regulatívy a vrstvy obmedzení s údajmi o pokrytí, dátume, súradnicovom systéme a podmienkach použitia?
3. Pre FPB 3-2-1, 5-2-5, 6-2-24 a 9-1-52 až 59 a 9-1-61 až 67 prosíme o dostupné súhrnné počty existujúcich, povolených, rozostavaných a zostávajúcich realizovateľných bytov k rovnakému dátumu. Ak evidujete voľné obývateľné byty, prosíme uviesť ich samostatne.
4. Prosíme o vysvetlenie chýbajúceho FPB 9-1-66 v bilanciách vody a elektriny a o potvrdenie funkcie 6-2-24. Aká je dostupná kapacita sietí vrátane zásobovania vodou nad 520 m v 5-2-5 a kanalizácie v Morovne a Novej Lehote?

Ďakujeme za pomoc.

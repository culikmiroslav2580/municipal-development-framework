# BANÍK 2C – prevádzky a praktický nákup

Stav 23.12.2026. Nadväzuje na 2B, bez LLM, UI, platených API a nasadenia.
Prvý ručne kurátorovaný výrez: 9 prevádzok (5 potraviny, 2 lekárne,
1 pizzeria, 1 kaviareň). Zdroje sú URL priamo u prevádzkovateľov
alebo verejný register TSK. Dátum kontroly označuje kontrolu
zverejneného obsahu, nie overenie fyzickej prevádzky na mieste
ani dátum aktualizácie webu. Neukladá sa celý cudzí katalóg,
jedálne lístky, fotografie, hodnotenia ani údaje z mapovej databázy.

## Vyhľadávanie a čas

- Podľa názvu alebo kategórie: pizza, donáška, jedlo so sebou,
  káva, raňajky, obed, dezert, potraviny, lieky. Bežné skloňovanie
  a diakritika; explicitné parametre --place, --need, --locality.
- Hľadá v meste Handlová; explicitné mestské časti Nová Lehota
  a Morovno zatiaľ nemajú pokrytie. Nevyhľadáva polohu používateľa.
  Iné mestá musí klient odovzdať cez --locality; voľný text nie
  je plnohodnotný geografický parser.
- Pri zhodách viacerých pobočiek žiada výber konkrétnej pobočky.
  Žiadne tvrdenia o najbližšej, najlepšej, najlacnejšej či
  aktuálne otvorenej prevádzke. Poradie nie je hodnotenie.
- Zdroj, dátum kontroly, adresa a odkaz na mapu v každom zázname.
  Odkaz na mapu je obyčajná navigácia po kliknutí, nie API integrácia.
  Žiadne odosielanie používateľských otázok na tretie strany.
- Časový test používa explicitné lokálne --date a --time
  (Europe/Bratislava); bez nich nevydáva odpoveď o aktuálnom otvorení.
  Časové pásmo s offsetom sa neinterpretuje ako lokálny čas.
  Dátum musí byť od kontroly najviac 14 dní, alebo kratšie podľa
  platnosti dočasného rozpisu. Konzervatívne sviatočné dni bez
  publikovanej výnimky nemajú vyhodnotené hodiny. Dátum 31.12.
  je podobne chránený; nejde o výklad zákona o maloobchode.
- Bežné hodiny, explicitná výnimka, neznáme hodiny a chýbajúci
  dátum sú odlišné stavy. Interval [otvorenie, zatvorenie).
  Pri Mellow Café oddelene hodiny kaviarne a kuchyne.
  Pri COOP Okružná len hodiny s obsluhou, režim 24/7 podmienený
  registráciou a overením identity. Pri lekárni nejde o potvrdenie
  pohotovosti a dostupnosť konkrétneho lieku sa neoveruje.
- Katalóg nie je úplný, nemá živé zásoby, ceny, denné menu,
  čakanie, dnešné mimoriadne zatvorenia ani automatický refresh.
  Pri neznámych kategóriách ostáva pôvodné smerovanie na zdroje.

## Reprodukcia
```bash
python tools/banik.py "Mám chuť na pizzu"
python tools/banik.py "Kde kúpim chlieb?"
python tools/banik.py "Dokedy je otvorený Kaufland?" --date 2026-12-24 --time 10:00
python tools/banik.py "Kde si dám kávu?" --date 2026-12-27 --time 18:00
python tools/banik.py "Kde kúpim lieky?" --date 2026-12-23
python -m unittest discover -s tests -q
```
17 nových testov + 59 predchádzajúcich dostupných metód = 76/76 PASS.
compileall PASS. Bez úplného checkoutu, bez globálneho lint/build a
bez UI testu. Výstup má stále kontrakt 1.0.0, nové voliteľné detaily.

## Ďalej
1. Rozšíriť ručne overené záznamy aj mimo centra a pridať bezpečný
   administrátorský refresh s kontrolou zdroja, odchýlok a čerstvosti.
2. Vybrať licencovaný live provider (API, cena, podmienky ukladania,
   atribúcia, limity, ochrana súkromia). V tejto fáze objednaný nebol.
3. BANÍK 3: otázky nad interným eGov SQL s read-only prístupom,
   agregovanými verejnými výsledkami a zdrojmi.
4. BANÍK 4: chat UI a LLM nad týmito nástrojmi, testy faktickosti,
   bezpečnostné limity, rozpočet, zdrojové odkazy a stav čerstvosti.

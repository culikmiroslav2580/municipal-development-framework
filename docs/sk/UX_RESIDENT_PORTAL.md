# Handlová 2040 – UX/UI pre obyvateľov

Zápis z 29. 12. 2026. Cieľom je použiteľnosť aj pre človeka, ktorý nikdy
nepracoval s analytickým systémom, nie zmena matematických modelov ani
potvrdenie neúplných údajov.

## Zmeny

- Verejná horná navigácia s piatimi zrozumiteľnými oblasťami a viditeľnými
  odkazmi na mobile; všetkých 11 pôvodných URL zostáva funkčných.
- Úvod s deviatimi skratkami podľa otázok obyvateľov, rýchlym prístupom
  k štyrom ukazovateľom a pôvodným grafom, bez zahltenia úplným registrom
  upozornení (všetky prípady ostávajú na samostatnej stránke).
- Typografická identita, prirodzené farby, archívna fotografia skutočnej
  Handlovej s dátumom, autorom a licenciou. Bez umelej fotografie,
  oficiálneho erbu, externých fontov, nových trackerov a runtime služieb.
- Laické vysvetlenia v témach; slovník v metodike odlišuje záznam,
  scenár, neoverenú hodnotu a signál na preverenie.
- Tlačidlo „Väčšie písmo“ (125 % základnej veľkosti), zreteľný fokus,
  preskočenie na obsah, hlavné dotykové ciele aspoň 44 px, kontrastná
  paleta a tabuľky/grafy v samostatných posuvných oblastiach.
- V dotačnom radare, investíciách a kalendári: nápoveda pri nulovom
  výsledku a spoločné zrušenie filtrov. Kalendár po zrušení filtrov
  ukáže všetky evidované termíny, nielen nadchádzajúce.
- Tlač A4: bezpečné okraje, identita nezávislého portálu a delenie
  tabuliek a sekcií; finančný prehľad bol vizuálne skontrolovaný ako 2 strany.
- Mapa: bežné rolovanie nezoomuje nefokusovanú mapu, tlačidlá a
  klávesnica ostávajú funkčné; zvislé potiahnutie na dotykovej obrazovke
  umožňuje rolovať obsah. Pinch a posun sú súčasťou browser testu.
- Pri rozpočte priamy odkaz na simulátor a rýchla voľba scenára + roka
  so skokom na výsledok; pri plánoch a legislatíve
  priame odkazy na dlhšie časti stránky a kalendár.

## Čo sa nemení

Vstupné dáta, výpočty a právne/odborné obmedzenia. Archívne surové
záznamy všetkých radarov, zdroje, termíny, kalendárny export a metodika.
Projekt nie je oficiálna stránka mesta ani právne potvrdenie povinnosti,
nároku na dotáciu alebo disponibilnej stavebnej kapacity. Ostáva PARTIAL.

## Akceptácia

- Opakovateľný statický build a kompletná existujúca Python regresia.
- Existujúce JS testy výpočtov, filtrov a interakcií.
- Chromium: 33 renderov (11 URL × 390/768/1440 px), ďalšie testy
  reflow pri 320 px, 125 % a 200 % písme, vynútených systémových farbách
  a otvorených kalkulačkách, lokálne odkazy/skratky, klávesnica,
  myš, dotyk, tlač A4 a offline bez JS. Zachované všetky pôvodné testy
  správania na radare, kalendári, mape a kalkulačkách.
- axe-core (dev-only, bez runtime v portáli): smoke test pravidiel
  WCAG 2.1 A/AA na 11 stránkach, troch otvorených kalkulačkách a
  zväčšenom úvode na mobile a desktope. Nejednoznačné automatické
  nálezy vyžadujú manuálne posúdenie; nejde o certifikát súladu.
- Vizuálne posúdenie prvého zobrazenia, zrozumiteľnosti navigácie,
  hierarchie, čitateľnosti a odhalených stavov.

Ďalší krok: nezávislé používateľské testovanie s obyvateľmi a manuálny
audit so screen readerom (NVDA, VoiceOver), najmä hustých tabuliek a
interaktívnych grafov. Bez takého testovania netvrdíme plnú prístupnosť.

# BANÍK 5 – kontext, rozšírený adresár a verejné oznamy (preview)

Testovací pilot na existujúcej vetve PR #38. Bez merge do main, bez zmeny produkčného webu.

## Rozhovor
- Doplňujúce otázky po jednotlivých položkách (napr. Kedy ide vlak? / Z Handlovej / Do Prievidze / Zajtra / O 8), jednoduché formy času, dve mestá oddelené pomlčkou, presné názvy MHD z existujúceho rozpisu. Nejednoznačná mestská časť nie je automaticky zastávka.
- Zmena jedla („A čo kebab?“) zachová explicitný termín, nie pôvodný názov prevádzky. „A ktoré sú otvorené teraz?“ používa Europe/Bratislava a radí známe zverejnené hodiny pred neznámymi; nikdy nepotvrdzuje živý stav. Nová nezávislá otázka nepreberá filtre. Kontext iba v otvorenej karte. Tlačidlá ponúknu ďalšiu otázku, neposielajú ju automaticky.
- Generické jedlo/obchod/služby môžu vrátiť známe kategórie; neznámy tovar, iné okresy a neoverené hodiny neznamenajú potvrdenú neprítomnosť.

## Katalóg miest
9 -> 16 verejných záznamov. Prírastky: Doner Kebab, STORY Restaurant & Pub, Slovenská pošta, Lekáreň BARBORA, Lekáreň sv. Kataríny, BILLA, Teta drogéria. Orientačný katalóg, nie kompletný zoznam mesta. Žiadne potvrdenie zásob, aktuálneho menu ani živého otvorenia.
- Prevádzkovatelia: https://www.donerkebabhandlova.sk/kontakt (hodiny prevádzky), https://www.donerkebabhandlova.sk/restauracja/doner-kebab-handlova (ponuka), https://storyrestaurant.eatbu.com/?lang=en (adresa, kuchyňa; denný rozpis nepotvrdený).
- Mesto: https://www.handlova.sk/novinka/120673/trvala-zmena-otvaracich-hodin-na-poste-v-handlovej (staršie oznámenie; novšie hodiny neoverené), https://www.posta.sk/ (overenie).
- e-VÚC: https://www.e-vuc.sk/tsk/zdravotnictvo/lekarne-a-vydajne-zdravotnickych-pomocok/prievidza/lekaren-barbora.html?page_id=310 (rozpis), https://www.e-vuc.sk/buxus/generate_page.php?page_id=337 (adresa).
- Verejný katalóg, slabší dôkaz než prevádzkovateľ: https://www.lifezone.sk/otvaracie-hodiny/predajna/billa-handlova-namestie-banikov-19-a-84-231/ a https://www.lifezone.sk/otvaracie-hodiny/predajna/teta-handlova-namestie-banikov-12-166/ (adresy; hodiny pre rozpory/nepotvrdenie nezaradené). Záznamy nesú pôvod aj dátum kontroly 2026-12-23. Pri sviatku bez výnimky neuvádzame pravidelné hodiny. Existujúca 14-dňová platnosť rozpisov ostáva.

## RSS
Preview API povoľuje iba existujúci fixný mestský RSS endpoint https://www.handlova.sk/rss pre otázky o praktických oznamoch. Neodosiela otázku ani kontext mestu, nečítajú sa telá článkov, filtrované sú titulky a odkazy, nie osobné doručovacie oznamy. Bez redirectov, 512 kB limit, 4s socket timeout, 5 min cache na proces. Cache uvádza pôvodný čas získania; ak vyprší a nový fetch zlyhá, nevracia sa starý obsah ako živý. Živé spojenie z Vercelu zatiaľ neoverené; testy používajú fixture a simulované zlyhanie; web nástroj samotné XML neotvoril. Súkromný eGov ostáva mimo bundle, verejný register cez odkazy.

## Jazykový model – pripravené, nie aktivované
Existujúci OpenAI Responses planner s JSON schema je pripojiteľný aj v preview. Vyžaduje VERCEL_ENV=preview, oba explicitné príznaky BANIK_PREVIEW_MODEL_ENABLED=1 a BANIK_OPENAI_ENABLED=1, OPENAI_API_KEY a BANIK_OPENAI_MODEL (podporujúci Structured Outputs), súhlas pri konkrétnej otázke. Bez týchto podmienok sa nevolá. Model pomáha iba interpretovať parametre; fakty čerpá deterministický router z dôkazov. Bez API kľúča alebo schváleného modelu a rozpočtu nie je platený model aktívny; žiadne platené volanie v tejto fáze. Preview 5s socket timeout; max 400 output tokens, 20 pokusov na proces a bez retry. Limit procesu nie je globálny finančný limit pri serverless škálovaní. Pred aktivovaním overiť ochranu preview, serverové globálne limity a rozpočtové opatrenia projektu. Nepoužívať kľúč v JS, repozitári ani chate. Dokumentácia https://developers.openai.com/api/docs/guides/structured-outputs.

## Overenie
141/141 lokálne unittest, 5/5 samostatné portal kontroly (pinned extract vyžaduje kompletný checkout), syntaktická kontrola JS a Python; deterministický verejný runtime. Nové integračné testy (16) pre kontext, MHD, adresár, hodiny, RSS, bezpečnostný model gate. Browser acceptance rozšírený o výber jedla a interakciu s následnou otázkou na 390/768/1440. CI a Vercel overiť na PR. Manuálny živý test vyžaduje prihlásenie do Vercelu.

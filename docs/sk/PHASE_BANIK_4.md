# BANÍK 4A – konverzačný pilot

Prvý funkčný konverzačný prototyp, nie produkčné nasadenie.
PR #34–37 zlúčené postupne do main (posledný merge
eeb86bc31bd0edf1c2d5dc18e6d36f11fe566bb2134b46e3cb1da3f9f6bee3af).
Ich pôvodné PR mali Vercel success a portal-browser success; #37 aj
Banik offline regression success. Lokálne 95/95 pred integráciou.

## Spustenie
Z koreňa checkoutu:
```bash
python portal/build.py
python tools/serve_banik.py --port 8766
```
Otvoriť http://127.0.0.1:8766/banik.html alebo odkaz Baník na prehľade.
Server iba 127.0.0.1, nie na internete. Statický Vercel portál má root
portal a output public; neobsahuje runtime Python API. Bez backendu
je tlačidlo odoslania vypnuté, vysvetlenie a zdrojové odkazy fungujú.
Nemení sa Vercel konfigurácia ani existujúce produkčné nastavenia.

## Konverzácia
- Slovenská otázka, vstup dátumu (ISO, d.m.yyyy, dnes/zajtra/pozajtra
  v Europe/Bratislava), čas HH:mm, niekoľko presných aliasov miest pre
  trasu, doplňujúce explicitné polia pre ostatné zastávky/prevádzky.
- Použije existujúci router a adaptéry BANÍK 1–3. Obmedzené následné
  otázky (A zajtra? A 25.12.2026? A o 18:00?) preberú predchádzajúci
  príslušný kontext; nová otázka ho nepoužíva. Vonkajší kontext je
  nedôveryhodný; validuje sa, pamäť je len v otvorenej karte.
- Odpovede s dátovým stavom, zdrojmi, mapovými odkazmi, kartami spojov,
  informáciou o obmedzeniach, možnosťou resetu a mobilným rozhraním.
  Rozpis ≠ živá situácia. Bez geolokácie, histórie na disku a analytiky.
- Oficiálny praktický RSS možno povoliť cez --live-notices, bez poslania
  textu otázky do mesta. Predvolene offline. eGov verejný register iba
  odkaz, žiadny súkromný SQL v public chat, aj pri prompt injection.

## Voliteľný jazykový model (neaktivovaný)
OpenAI Responses API, dokumentácia:
https://developers.openai.com/api/docs/quickstart
https://developers.openai.com/api/docs/guides/structured-outputs
Jedno volanie iba po explicitnom súhlase pri otázke a povolení správcu.
Model extrahuje parametre zo známeho zámeru, nie fakty alebo SQL.
JSON schema, kontrola hodnôt, dátumy/čas iba deterministicky; odmieta
doplnenie názvu, ktorý sa v otázke nenachádza. Pri chybe sa použije
lokálny režim; prikladá sa interpretácia vstupov. Bez modelových
nástrojov, bez raw HTML, bez odovzdávania dôkazov a súkromných údajov,
bez predošlej konverzácie; iba aktuálna otázka so súhlasom.
store=false nie je garancia nulovej retencie u poskytovateľa.
Nevkladať citlivé údaje. Žiaden kľúč v repozitári. Na schválenom
privátnom počítači správca nastaví OPENAI_API_KEY, BANIK_OPENAI_MODEL
(model s Structured Outputs), BANIK_OPENAI_ENABLED=1. Bez nich offline.
20 pokusov na proces, 400 max_output_tokens, bez retry, 15 s timeout;
nejde o peňažný limit ani o ochranu verejného servera. API je samostatne
účtované, konkrétny model a finančný rozpočet sa ešte neschválili.
Skutočné platené volanie sa nevykonalo; transport testovaný mockom.

## Bezpečnosť a overenie
Fixný HTTP endpoint, iba same-origin a localhost host header;
8 KiB telo, max 1000 znakov otázky, allowlist filtrov, žiadne
arbitrárne cesty/SQL/URL. Verejný server je zakázaný v tejto fáze,
nepridáva sa CORS. Statické súbory iba z portal/public, neexponuje
snapshot. Bez logovania otázok. DOM textContent, https odkazy iba.
118/118 dostupných testov PASS (23 nových: chat a HTTP loopback).
Node syntax a compileall OK. Lokálny build z aktuálnych zdrojov portálu;
nové výstupy byte-identické s generátorom. Chromium lokálne nefunkčné
(chýba binárka), browser test 390/768/1440, chat, followup, zdroje, reset,
no-JS a nedostupný API pripravený v portal/check-banik.cjs a CI.
Celý checkout/globálny lint, browser acceptance a live OpenAI čakajú
na overenie. Nespúšťať verejný endpoint bez ďalšieho schválenia.

## BANÍK 4B
Rozhodnúť hosting (oddelený backend alebo serverless), skutočný model a
rozpočet, privátny API kľúč, globálne limity/rate limit, ochrana pred
zneužitím, monitoring bez citlivého textu, bezpečnostné posúdenie,
evaly, browser a produkčné schválenie. LLM prirodzená formulácia nad
schválenými dôkazmi, mapové zobrazenie a grafy sú ďalšie rozšírenia.
Finančná verejná analytika ostáva blokovaná pred auditom práv/metodiky.

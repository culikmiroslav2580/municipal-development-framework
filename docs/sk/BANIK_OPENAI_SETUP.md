# BANÍK – aktivácia OpenAI v testovacom prostredí

Odporúčaný model: `gpt-6-luna` (Responses API + Structured Outputs, reasoning effort none). Prvé testovanie nech je len na chránenej preview vetve. Model extrahuje explicitné parametre, nie faktické odpovede. Neprenáša sa eGov ani predošlý rozhovor; iba aktuálna otázka po súhlase.

## OpenAI
1. V https://platform.openai.com/settings/organization/projects vytvor oddelený projekt BANIK-preview.
2. V Limits povoľ iba GPT-6 Luna, nastav nízky rate limit, dohodnutý mesačný spend limit, **Enforce a hard limit** a upozornenia. Vynucovanie môže mať oneskorenie, preto limit nie je absolútna garancia. Ak treba, pridaj fakturáciu/počiatočný kredit na https://platform.openai.com/settings/organization/billing/overview. Vypni automatické dobíjanie, ak ho nechceš.
3. V rámci projektu vytvor výhradne projektový service account/API kľúč s oprávnením pre Responses API. Nikdy nepoužívaj organizačný admin kľúč, nedávaj kľúč do chatu, repozitára ani klientského JS.

## Vercel
Projekt handlova-2040 → Settings → Environment Variables:
https://vercel.com/miroslav-s-projects8/handlova-2040/settings/environment-variables

Len Preview, branch `phase-banik-4a-chat-pilot` (nie Production, ani všetky ostatné vetvy):
- OPENAI_API_KEY: Secret, hodnota z projektu, zadať bezpečne priamo vo Verceli.
- BANIK_OPENAI_MODEL: Config, `gpt-6-luna`.
- BANIK_OPENAI_ENABLED: Config, `1`.
- BANIK_PREVIEW_MODEL_ENABLED: Config, `1`, až po kontrole ochrany preview, kľúča a vynucovaného rozpočtu.

Redeploy iba preview. Skontroluj GET /api/banik na preview: model_available=true; produkcia je vypnutá. V chate zaškrtni súhlas pred jednou otázkou napr. „Vlak Handlová smer Prievidza 14.1.2027 o 8:00“. Očakávaj stav AI spracovala/pomohla alebo pri zlyhaní lokálny fallback; skontroluj Usage v OpenAI. Nepoužívaj citlivé údaje v testovacej otázke.

## Bezpečnosť
Bez oboch príznakov a kľúča model nie je aktívny. Kľúč zostáva na serveri, store=false, bez externých nástrojov, 400 tokenov výstupu, limit pokusov na proces (nie globálne), krátky timeout, bez retry. Rozpočtovú ochranu poskytuje samostatný OpenAI projekt a jeho vynucovaný spend limit. Vypnutie: zmeň BANIK_PREVIEW_MODEL_ENABLED na 0 a redeploy preview; pri kompromitácii zruš kľúč priamo v OpenAI.

Oficiálne zdroje:
- https://developers.openai.com/api/docs/models/gpt-6-luna
- https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform
- https://developers.openai.com/api/docs/guides/api-keys
- https://vercel.com/docs/environment-variables/manage-across-environments
- https://vercel.com/docs/environment-variables/sensitive-environment-variables

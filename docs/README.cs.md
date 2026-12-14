# Municipal Development Framework

[English README](../README.md)

Municipal Development Framework je sada nástrojů pro analytiky a týmy, které připravují
rozvojové strategie českých měst a obcí. Pomáhá například zjistit, jakou část změny
počtu obyvatel vysvětluje stěhování, jak si obec vede ve srovnání s podobnými obcemi
a jak by se její věková struktura mohla vyvíjet při různých předpokladech.

Z připravených vstupů program vytvoří tabulky, podmíněné populační scénáře a přehled,
ze kterého lze dohledat vstupy a konkrétní hodnoty ve výstupech. Umí z nich sestavit
český web k připomínkám. Pro širší studie nabízí také výpočty pro bydlení, obecní
finance a územní analýzy nebo kontrolu vazeb mezi zjištěními, cíli a opatřeními.
Rozhodnutí o strategii a zveřejnění patří obci nebo odpovědnému týmu.

## Začněte názvem obce a otázkou

V projektu s nainstalovaným skillem [`municipal-analysis`](skills.md#install-in-a-municipality-project)
můžete agentovi zadat například tento úkol.

> Podívej se, jak se v Mohelnici za posledních deset úplných let měnil počet obyvatel
> a kolik z toho připadá na stěhování. Uveď zdroje a přilož tabulku po letech.

Agent může dohledat dostupné zdroje, ověřit obec a období, připravit tabulky a předat
výsledek se zdroji. Pokud použije příkaz `analyse`, může za vás připravit i vstupy
a profil `municipality.yaml`. Profil pak slouží jako záznam nastavení pro opakování
výpočtu. U místních nebo neveřejných podkladů může agent potřebovat soubor či přístup
od vás. Pokud data pro část zadání chybějí, může zpracovat dostupnou část a popsat
mezery. Pro otázku o minulém vývoji stačí pozorované údaje. Zadání výhledu navíc
vyžaduje předpoklady scénářů.

## Odkud se berou data

Repozitář frameworku obsahuje kód, metodiku a vzor profilu. Datové soubory si vede
každý projekt obce. Typickými podklady jsou statistiky ČSÚ nebo místní dokumenty,
například rozpočty a územní plány. Podle zadání může analytik nebo agent zdroje
dohledat, získat a připravit. Skill `municipal-analysis` vede agenta k ověření
definic, období a územní srovnatelnosti a k uložení přesné verze podkladů.
Pro stahování z předem určených adres nabízí knihovna funkci
[`ingest.download`](../src/municipal_framework/ingest.py). Výběr zdrojů a jejich
konfigurace jsou součástí konkrétního projektu obce.

Příkaz `analyse` začíná až po přípravě vstupů a čte tři místní soubory.

| Soubor | Obsah |
| --- | --- |
| Roční tabulka (Parquet) | Pozorované údaje za analyzovanou obec a případné srovnávací obce, například počet obyvatel, přistěhovalí a vystěhovalí |
| Výchozí populace (CSV) | Rekonstruované počty obyvatel podle jednotlivých věků a pohlaví k poslednímu úplnému roku |
| Parametry scénářů (JSON) | Předpoklady o porodnosti, úmrtnosti a stěhování pro jednotlivé varianty vývoje |

Profil `municipality.yaml` určuje obec, období, srovnávací skupiny a cesty k souborům.
U každého vstupu obsahuje také odkaz na zdroj, definici a kontrolní otisk SHA-256.
Program při běhu kontroluje otisky místních souborů a do `evidence.json` zapíše otisky
vstupů i výstupů. Díky tomu lze dohledat, z jaké verze podkladů číslo vzniklo.
Věcnou správnost a vhodnost zdroje posuzuje analytik.
Vzorový profil obsahuje fiktivní hodnoty. Strukturu dat pro tento příkaz popisuje
[technický průvodce](workflow.md#1-prepare-the-analysis).

## K čemu slouží skills

Skills jsou metodické návody pro agenta v Codexu nebo Claude Code. Říkají mu, jaké
podklady si vyžádat, kdy použít výpočty frameworku, co ověřit a jak zdokumentovat
výsledek. Když například dvě obce evidují stěhování podle různých definic, analytický
skill vede agenta k prověření srovnatelnosti před interpretací výsledku.

| Skill | Úloha |
| --- | --- |
| [`municipal-analysis`](../.agents/skills/municipal-analysis/SKILL.md) | Připravit analýzu, ověřit srovnatelnost dat, formulovat scénáře nebo sestavit návrh strategie z dostupných zjištění |
| [`municipal-evidence-review`](../.agents/skills/municipal-evidence-review/SKILL.md) | Nezávisle prověřit tvrzení, dohledat podklady a protidůkazy, posoudit obecní strategii nebo porovnat dokumenty |
| [`municipal-publication`](../.agents/skills/municipal-publication/SKILL.md) | Připravit a zkontrolovat zveřejňovanou verzi včetně zdrojů, dostupnosti výstupů a podmínek vydání |

Výpočty provádí Python podle zadaných dat a parametrů. Agent může pomocí skills
podklady připravit, příkazy spustit a výsledek zkontrolovat. Stejné příkazy může
analytik spustit přímo bez agenta. Skills se instalují zvlášť do projektu obce podle
[návodu pro Codex a Claude Code](skills.md).

## Přímé spuštění z příkazové řádky

1. [Nainstalujte framework](../README.md#start-here-with-the-cli) do prostředí s Pythonem 3.12–3.14.
2. Zkopírujte [vzorový profil](../examples/municipality.example.yaml), upravte ho a
   připravte vstupy podle [průvodce spuštěním](workflow.md).
3. V adresáři projektu obce spusťte `municipal-framework analyse municipality.yaml`.
   Pro místní web k připomínkám spusťte
   `municipal-framework publish municipality.yaml --analysis analysis --out local-site`
   a otevřete `local-site/index.html`. Tím vznikne lokální verze k připomínkám.

Další informace najdete v [mapě architektury](architecture.md),
[přehledu ověřených součástí](extraction-status.md) a
[licencích jednotlivých součástí](../LICENSES/COMPONENTS.md).

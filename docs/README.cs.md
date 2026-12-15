# Municipal Development Framework

[English README](../README.md)

Municipal Development Framework je sada nástrojů pro analytiky a týmy, které připravují
rozvojové strategie českých měst a obcí. Pomáhá například zjistit, jakou část změny
počtu obyvatel vysvětluje stěhování, jak si obec vede ve srovnání s podobnými obcemi
a jak by se její věková struktura mohla vyvíjet při různých předpokladech.

## Začněte názvem obce a otázkou

Otevřete Codex nebo Claude Code v adresáři naklonovaného frameworku a zadejte:

> Analyzuj vývoj obyvatelstva Telče a vytvoř projekci do roku 2040.
> Vysvětli předpoklady a dolož zdroje.

Agent vyhledá obec podle číselníku, získá veřejné údaje ČSÚ, spustí výpočet a
vyloží výsledky s odkazy na evidenci. Přípravu profilu ani vstupních souborů
uživatel nepotřebuje. Pro otázku jen o minulosti agent vynechá projekci.
Při nejednoznačném názvu obce pomůže okres nebo kód obce.

Stejný výpočet lze po [instalaci balíčku](../README.md#start-here-with-the-cli)
spustit přímo z pracovní složky obce mimo checkout frameworku:

```sh
municipal-framework demography Telč --to 2040 --out runs/telc
```

Checkpoint ukáže výstupní adresář s analýzou, ročními tabulkami, evidencí,
zdroji, předpoklady a validací. Opakování použije ověřené podklady z cache.
Při výpadku zdroje postup zachová dostupnou část a uvede, co chybí.
Výpočet, interpretace agenta a schválení zveřejnění jsou samostatné kroky.

## Odkud se berou data

Pro běžnou demografii nabízí framework [katalog veřejných zdrojů ČSÚ](../src/municipal_framework/schemas/cz-demography-sources.json).
Stažené soubory ukládá podle kontrolního součtu. Věková data a úmrtnostní tabulky jsou při
prvním běhu větší, proto je vhodné cache ponechat pro další obce. Pro jiné domény a
nestandardní místní zdroje zůstává získávání podkladů součástí konkrétního projektu.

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

## Reprodukce existující analýzy a místní web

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

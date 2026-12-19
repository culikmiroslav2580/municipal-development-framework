# Fáza 8 · Handlová 2040

19. 12. 2026 · základ po zlúčení PR #12. Implementácia statického portálu
v [portal](../../portal/README.md). Osem stránok s interaktívnymi scenármi
populácie do roku 2040, nominálnymi rozpočtami a citlivosťami,
obsadenosťou bytov, hranicou obce, trhom práce, výberom PRM a metodikou.

- Deterministický výrez z ôsmich SHA-256 pripnutých správ a pripnutá
  normalizovaná administratívna hranica (CC BY 4.0, GKÚ/ÚGKK, 25 m).
- Pôvodné kontrolné čísla a rezíduá rozpočtu, oddelený historický plán
  a navrhovaná bilancia, null pre aktuálnu kapacitu aj geologické metriky.
- Tabuľky s presnými údajmi, lokálne zdroje, tlačový štýl, navigácia,
  klávesové ovládanie a postupné vylepšenia JavaScriptom.
- Manifest práv, dostupnosti a schválenia; technický kandidát na vydanie,
  žiadny deployment. Nezávislé odborné overenie patrí do fázy 9.
- Dátový stav **PARTIAL**. Neúplné a nepotvrdené údaje sa nepremieňajú na
  nuly alebo závery. Zahrnutá výhradne administratívna hranica; FPB,
  C/E a geologické vrstvy sú z distribúcie vylúčené.
- Automatické testy generátora a JS event logiky; kompletný browser
  akceptačný skript pripravený. V tejto relácii Chromium binárka chýba
  a cloudový prehliadač blokuje lokálne file URL; vizuálna, dotyková
  a tlačová akceptácia zostáva otvorená pred nasadením. Stav technického
  vydania je preto **PUBLICATION_CANDIDATE**, nie schválená publikácia.

Vercel je pripravený pomocou `portal/vercel.json`, koreň projektu
`portal`. Po produkčnom schválení zaznamenať verziu, výsledok akceptácie
a identifikátor schvaľovateľa. Zdroje/práva sú v `portal/release.json`.

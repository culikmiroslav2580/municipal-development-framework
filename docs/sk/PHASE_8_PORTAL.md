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

## Produkčné nasadenie a kontrola · 19. 12. 2026

PR #13 zlúčené do main (`7a19037c`).
[Handlová 2040](https://handlova-2040.vercel.app/) je nasadená vo Vercel,
produkčný deployment READY. V živom desktopovom prehliadači bolo
vizuálne overených všetkých osem stránok. Prešli zmena scenára a roka,
obsadenosť bytov, zmena rozpočtového roka, výber mesiaca, priblíženie a
reset mapy, vypnutie vrstvy, vyhľadávanie obce a posun klávesnicou.
V konzole neboli zistené chyby samotného portálu.

Úpravy po kontrole: slovensky formátovaná plocha, zbaliteľné rozloženie
navigácie na menších obrazovkách, posúvateľné grafy a nápoveda k tabuľkám,
aktualizovaná evidencia nasadenia. Oddelený staging na kontrolu
responzívnosti je chránený prihlasovaním; do produkcie sa neposúva.
[Browser akceptácia v CI](https://github.com/culikmiroslav2580/municipal-development-framework/actions/runs/50533987199) prešla: 24 vykreslení pri šírkach 390/768/1440 px,
interakcie, dotyková mapa, osem stránok bez JS offline, odkazy a tlač A4.
Snímky boli vizuálne skontrolované; na mobiloch sa širšie tabuľky posúvajú.
Regresné testy: 443 PASS, Ruff a JS PASS. Dátový stav PARTIAL a nezávislá recenzia
fázy 9 sa nasadením nemenia.

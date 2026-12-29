# Dotačný radar Handlovej · overenie 20. 12. 2026

V snímkach 86fd28a a 08e268f zber Programu Slovensko skončil chybou bez posledného úspechu. Starý parser čakal odkazy na detail výzvy v HTML rozcestníka. Prehľad zároveň zobrazoval 128 surových odkazov zo siedmich zdrojov, vrátane 82 odkazov športového zdroja, spolu so šiestimi kontrolovanými záznamami.

[Oficiálny Swagger](https://api.itms21.sk/) odkazuje na [verejnú špecifikáciu](https://api.itms21.sk/public/v1/openapi.json). Adaptér používa GET /vyzva, program 401000, ajUkoncene=true, expression=KOD, ascending=true a offset/limit. Skutočná snímka má 450 unikátnych ID na 23 stranách po najviac 20 záznamov. Posledná strana má 10. Celkový počet, postup offsetu, program a jedinečnosť ID sa kontrolujú pred nahradením stavu. Zmena rozsahu počas stránkovania alebo chybná strana zachová poslednú úplnú snímku. API negarantuje transakčný pohľad naprieč stránkami.

Dátumy z milisekúnd prevádzame do Europe/Bratislava. Do otvoreného stavu vstupujú explicitné príznaky vyhlásenia, uzavretia, zrušenia, pozastavenia a vylúčenia. Uplynutý termín sa posudzuje podľa dňa. Typ OTVORENA sám osebe nepotvrdzuje prebiehajúce podávanie. Pripravované prípady čerpáme z preskúmaných oznámení a harmonogramu. Register nepokrýva každý plánovaný zámer ITMS.

Denná úloha o 05:45 UTC archivuje odpovede strán aj pri čiastočnom výpadku (artefakt na 30 dní). Prvá snímka obsahuje pôvodné stránky API a šesť HTML vstupov v [auditnom archíve](../../audit/grants/2026-12-20.tar.gz). Normalizované snímky a história zmien zostávajú v Gite. HTML signály nikdy automaticky nedostávajú termín ani potvrdenú oprávnenosť. Pri chybe API sa pracovné prípady označia ako neoverené. Kontrola celého zdroja nenahrádza opätovnú kontrolu konkrétnej prílohy.

Pracovný prehľad spája totožné kódy, identifikátory a kanonické odkazy na detail. Odkaz na spoločný rozcestník použitý ako dôkaz sa za identitu nepovažuje. Popri preskúmaných prípadoch sa doň dostanú dopytové a integrované otvorené výzvy s doloženou kategóriou obce, územným signálom a tematickou zhodou. Kraj môže zahŕňať iba niektoré okresy a právnu formu môžu obmedziť prílohy. Poradie využíva stav, čerstvosť, typ žiadateľa, územie, overené podmienky, blízkosť termínu a tému. Rozpis EÚ a štátneho rozpočtu z polí sumaEu a sumaSr opisuje celú výzvu. Podiel samotného prijímateľa sa z nich neodvodzuje.

Detailná kontrola zahŕňa nové prípady ITMS 2958, 3304, 3550 a 3842. Zdroje, verzie, odtlačky detailov a dôvody sú v registri grant-reviewed.json. Sadzba spolufinancovania pri 3550 závisí od režimu pomoci. Pri 3304 existuje vecná súvislosť medzi podporou dopravy a mestským monitorom elektrobusov. Pridelenie dotácie na uvedené vozidlá nebolo doložené.

Kalendár HTML a ICS čítajú rovnaké preskúmané uzávierky. Pre ITMS vyžadujú zhodu termínu a verzie detailu s aktuálnym zberom. Pre FPU zachovávame pôvodný UID aj čas 15:00 v Bratislave. Neznámy čas vytvára celodenný termín. Dátum výzvy sám nepotvrdzuje oprávnenosť mesta. Testy sa spúšťajú cez python -m unittest discover -s tests -p 'test_grant*.py' a kompletný workflow portálu.

## Kontrola dostupnosti 29. 12. 2026

Plánované behy na GitHub Actions od 23. do 28. 12. končili chybou
([posledný beh](https://github.com/culikmiroslav2580/municipal-development-framework/actions/runs/52319467791)).
Snímka z 28. 12. uvádza posledný úspešný zber ITMS 20. 12. a timeout
`URLError`. Šesť ostatných zdrojov prešlo bez zmeny.

Dňa 29. 12. živá kontrola v samostatnom pracovnom prostredí získala
450 unikátnych záznamov v 23 stranách za 79 sekúnd (pôvodný adaptér).
Normalizovaný odtlačok výsledku SHA-256:
`776f133ad2552dd51dc1825fbd8e1af574ba52b6e2215c049c17d8cd890934d7`.
Oproti úplnej snímke z 20. 12. je množina ID rovnaká, 13 záznamov má
zmenené polia alebo verziu. Opakovaná diagnostika upraveného adaptéra
tiež získala 450 záznamov. Toto potvrdzuje prístupnosť API z pracovného
prostredia v danom čase. Dostupnosť z GitHub Actions zostáva samostatnou
otázkou.

Adaptér skúsi najviac tri požiadavky na tú istú stranu pri dočasnej
chybe pripojenia, timeoutoch, dočasnej DNS chybe alebo HTTP 408/500/502/503/504.
Medzi pokusmi čaká jednu a dve sekundy v rámci rozpočtu zberu 480 sekúnd
(kontrolovaný medzi požiadavkami; socket timeout najviac 40 sekúnd).
HTTP 429 a trvalé chyby sa neopakujú. Chybná odpoveď alebo neúplná
paginácia nemôže nahradiť poslednú úplnú snímku. Chyba prenosu obsahuje
offset strany; denný log vypíše stav, počet a posledný úspech každého
zdroja. Samostatný read-only workflow `grant-probe.yml` testuje
dostupnosť z GitHub runnera, archivuje prijaté stránky a nepublikuje dáta.
Kalendár naďalej vyžaduje čerstvý zber a zhodu preskúmanej verzie výzvy.
Radar uvádza posledný úspech ITMS viditeľne aj bez JavaScriptu.

Manuálnu obnovu možno pripraviť cez `--snapshot` a `--archive` v
pracovnom súbore, overiť zmeny a úplnosť; pri integrácii treba vychádzať
z najnovšieho main, aby sa neprepísali medzičasom zozbierané údaje.

Diagnostika [GitHub runnera 29. 12.](https://github.com/culikmiroslav2580/municipal-development-framework/actions/runs/52513938541)
sa skončila po približne 124 sekundách chybou
`ITMS offset 0: URLError: <urlopen error timed out>` aj po retry.
Nevyzerá to na chybu stránkovania; príčina sieťového rozdielu zostáva
nepotvrdená. Trvalé riešenie vyžaduje preverenie dostupnosti s prevádzkovateľom
ITMS alebo autorizovaný runner s funkčným prístupom k verejnému API.

Pre kontrolovanú obnovu z prostredia s prístupom k zdrojom:

```sh
# Najnovší main, nový prázdny archív, pracovná kópia snímky.
cp portal/data/grant-snapshot.json /tmp/grant-candidate.json
python portal/collect_grants.py --snapshot /tmp/grant-candidate.json \
  --archive /tmp/grant-raw --require-all
# Dátum uviesť podľa skutočného zberu, nie podľa dňa replay.
python portal/collect_grants.py --replay-itms /tmp/grant-raw --as-of 2026-12-29
```

`--require-all` zachová pôvodné bajty snímky pri akejkoľvek chybe zdroja.
Offline replay overí kompletné a jedinečné ID, rozsah, všetky gzip stránky
bez prebytočných strán, počet a normalizovaný SHA-256; neaktualizuje snímku.
Dátum a pôvod archívu musí doložiť jeho správca. Replay nedokazuje pravosť
ani aktuálnosť. Pri dnešnom úplnom zbere 7/7 zdrojov replay reprodukoval
450 záznamov, 23 strán a uvedený SHA-256. Pred publikovaním samostatným
PR overiť zmeny verzií a uzávierok, regenerovať portál a spustiť testy.

Pri porovnaní 13 aktualizovaných záznamov s ručnou kontrolou z 20. 12.
sa zmenila verzia ITMS 3550. Ani čerstvá otvorená výzva preto nemôže
preberať staré posúdenie spolufinancovania ako potvrdené. Radar oddeľuje
aktuálny stav zoznamu API od dátumu a verzie ručného posúdenia. Pri
neaktuálnom alebo nezhodnom detaile potláča aktuálne tvrdenia o alokácii,
spolufinancovaní, podmienkach a väzbe na investíciu; pôvodné posúdenie
ostáva jasne označené za historické. Záznamy zo zlyhaného zdroja majú
stav neoverené, aj keď posledná snímka uvádzala ukončený stav.

### Kandidát obnovy z 29. 12. 2026

Prvý plánovaný beh po zlúčení PR #27 bol
[21. 12. 2026, 13:34 UTC](https://github.com/culikmiroslav2580/municipal-development-framework/actions/runs/50812288227):
6/7 zdrojov, 128 HTML odkazov, ITMS timeout, 450 zachovaných záznamov
z 20. 12. (0 nových potvrdených z API). Snapshot commitu
`01880e83d10b57b8ea95cd5a69fdcecbfcc5d8c4f335bd6ab16390e5216f080a`
dokladá chybu. Produkcia z 28. 12. mala 18 rôznych kalendárových UID,
bez neoverených ITMS uzávierok.

Do review kandidáta je zahrnutá skutočná snímka z pracovného prostredia
29. 12. (7/7 zdrojov, 450 ITMS a 132 unikátnych HTML odkazov podľa zdroja).
Originálne odpovede sú v [auditnom archíve](../../audit/grants/2026-12-29.tar.gz)
SHA-256 `76c43292850370f2903a2d5486f15f60fb69e84517cbf3f948b3ab252e7dabc1`.
Offline replay všetkých 7 zdrojov z pôvodnej snímky 28. 12.
reprodukoval presne totožný normalizovaný výsledok. Pri tomto dátume
sa obnovila preskúmaná uzávierka ITMS 3842 (31. 12.) a zachovala FPU
(11. 1. 2027). Nejde o potvrdenú oprávnenosť mesta. V nasledujúcom
neúspešnom zbere sa ITMS termín opäť vyradí. Kandidát nie je nasadený
a nepreukazuje budúcu dostupnosť GitHub runnera.

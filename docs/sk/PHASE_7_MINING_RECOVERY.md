# Handlová – obnova geologického registra 29. 12. 2026

Priamy živý dotaz 29. 12. 2026 na verejný [katalóg ŠGÚDŠ](https://ags.geology.sk/arcgis/rest/services/Geofond?f=pjson)
vrátil HTTP 200. Predchádzajúce vrstvy zosuvy_vect_2021/0 a /1
vrátili HTTP 410 Gone. Nový výrez používa výlučne overené typy geometrie
a názvy vrstiev:

- [sbd_vect/0](https://ags.geology.sk/arcgis/rest/services/Geofond/sbd_vect/MapServer/0?f=pjson) – body starých banských diel;
- [sbd_vect/1](https://ags.geology.sk/arcgis/rest/services/Geofond/sbd_vect/MapServer/1?f=pjson) – línie starých banských diel;
- [zosuvy_vect/2](https://ags.geology.sk/arcgis/rest/services/Geofond/zosuvy_vect/MapServer/2?f=pjson) – SD M:10 000 (IG), polygóny;
- [zosuvy_vect/3](https://ags.geology.sk/arcgis/rest/services/Geofond/zosuvy_vect/MapServer/3?f=pjson) – SD M 1:50 000 (Geofond), polygóny.

Ide o nové vydanie služby, nie predpoklad rovnakej geometrie ako v
starom vydaní. Pri líniách API uviedlo explicitné objectIds:null.
Pred aj po zbere sa samostatným returnCountOnly na tej istej obálke
potvrdil count:0. Samotné null nestačí. Ostatné vrstvy zosúladili
inventáre ID pred/po a všetky dávky geometrií.

## Zosúladený výrez registra

ZBGIS hranica obce 513997: 85 563 696,40 m², EPSG:5514,
normalizovaný SHA-256 `10e7983750f61cb5402ee964517175aa47fb8a722e889b35c67275a5c83b6c66`.

| Vrstva ID | Evidencia | Záznamy v obálke | Záznamy s prienikom do obce | Zjednotená plocha prieniku m² |
| --- | --- | ---: | ---: | ---: |
| mining_points | Body starých banských diel | 4 | 3 | — |
| mining_lines | Línie starých banských diel | 0 | 0 | — |
| slope_10000 | Svahové deformácie 1:10 000 | 103 | 84 | 12 962 233,75 |
| slope_general | Svahové deformácie 1:50 000 | 353 | 182 | 41 807 467,31 |

Plochy sú zjednotené v rámci každej mierky, **nesčítavajú sa**.
Približne 15,15 % a 48,86 % referenčnej plochy predstavujú výlučne
prekryv záznamov danej vrstvy, **nie podiel nebezpečného či nezastavateľného
územia**. Počet 0 línií znamená nulový výsledok konkrétneho dotazu,
nie absenciu starých banských diel. Bodové ani líniové ochranné pásma
sa nedopočítavajú. Presnosť, úplnosť, štádium aktivity a aktuálne
právne alebo odborné posúdenie FPB nie sú doložené.
Geologické geometrie sa do portálu ani Gitu nezverejňujú; podmienky
ich ďalšieho použitia treba samostatne overiť. © ŠGÚDŠ, ZBGIS/ÚGKK SR.

## Reprodukcia a obmedzenia

Metóda mining-sk/1.1.0, pôvodná hranica a surová lokálna zanalyzovaná
snímka SHA-256 `2bdcc0e720209704a92fcbc628a45a29ad57dcf1c1b7da13b2ace9e9a2f7615d`.
Dva rovnaké offline výpočty pri výbere iba priestorovej kontroly dali
SHA-256 `8c5db6dba28a78679643e2239af22b8518c5c989d2ded34c26f03125d1bb19d1`.
Nezávislý výpočet reprojekcie cez pyproj a Shapely transform/unary_union
z rovnakých surových dávok potvrdil všetky štyri počty a obe plochy.

```sh
python -m municipal_framework.sk.mining INPUTS --capture capture.json > capture.sha
python -m municipal_framework.sk.mining INPUTS --spatial-only \
  --snapshot capture.json --snapshot-sha256 "$(cat capture.sha)" > spatial.json
```

INPUTS/city.gml je pripnutá hranica podľa fázy 7. Nové bajty snímky
sa môžu líšiť (vrátane času získania). Pôvodný dokument rozhodnutia
OÚ pri dnešnom priamom prístupe vrátil HTTP 403, preto sa neopakuje
celý dokumentárny replay; jeho starší dôkaz ostáva samostatný.
Zhodný priestorový replay preukazuje 4/4 zosúladené dotazy, nie úplné
geologické pokrytie, aktuálnu disponibilnú kapacitu či bezpečnosť pozemku.
Celkový dátový stav PARTIAL.

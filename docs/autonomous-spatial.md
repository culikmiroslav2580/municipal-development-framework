# Autonomous spatial analysis of existing land and settlement structure

`municipal-framework spatial` acquires official Czech spatial sources and analyses the
existing municipal territory, cadastral parcels, registered land categories, registered
building stock and objectively defined residential density. It produces validated
machine-readable layers, deterministic tables, source-linked evidence and a Czech report.
It does not acquire or interpret land-use plans, development areas, constraint overlays
or web publication.

## Installation and clean-workspace execution

Base installation does not require geospatial packages. Install the optional spatial
extras when using the spatial command (or the spatial helper modules directly):

```sh
python -m pip install ".[spatial]"
```

Run from a separate municipality workspace so sources, cache and results stay outside the
framework checkout. No municipal project file or prepared input is required:

```sh
workdir="$(mktemp -d)"
cd "$workdir"
municipal-framework spatial Mohelnice --district Šumperk \
  --out runs/spatial --cache .municipal-cache/cz-spatial
```

Use a six-digit official code when a name is ambiguous. `--snapshot YYYY-MM-DD` selects
archived VFR and ÚHDP snapshots at or before that date where official archives exist.
Residential-density assumptions are configurable with validated defaults preserved:
`--grid-size-m` (200), `--grid-min-buildings` (4), `--grid-min-dwelling-coverage` (0.9),
`--grid-family-threshold` (0.8), `--core-density-threshold` (10 recorded dwellings per
gross grid hectare) and `--dominant-settlement-share` (0.6). Effective values are recorded
in `parameters.json`, `residential_density.csv` and analytical identity.
RÚIAN and cadastral SHP endpoints publish only the current snapshot; their actual Atom
release dates are recorded individually and mixed dates are disclosed, never presented
as same-date observations. `--offline` reuses verified cached objects and discovery
indexes only; `--refresh` refreshes discovery and archives. Cache objects are
content-addressed with SHA-256 and independent per-source pins; one failed cadastral
district or a failed VFR/ÚHDP family does not discard independently usable families.

## Official sources and discovery

| Family | Official source and discovery | Recorded provenance |
| --- | --- | --- |
| Municipality resolution | ČSÚ MOS territory validity register `od_mos01/mos_uzemi.csv` | Source checksum, validity intervals, resolved code/name/district/ORP |
| Municipal territory, cadastral boundaries, basic settlement units (ZSJ), municipality parts and address/building points | ČÚZK RÚIAN municipal SHP archive `services.cuzk.gov.cz/shp/obec/epsg-5514/{code}.zip` and Atom dataset feed `atom.cuzk.cz/RUIAN-OBCE-SHP/...` | Atom updated timestamp, rights, CRS term, entry length, SHA-256, CRS EPSG:5514 |
| Cadastral parcel geometry and declared attributes | ČÚZK per-district SHP archives `services.cuzk.gov.cz/shp/ku/epsg-5514/{cadastral_code}.zip` and Atom feed, enumerated from RÚIAN `KATUZE_P` | Per-district release date, rights, CRS, checksum; no owner attributes read |
| Registered buildings, use, codelists and mapped footprints | VFR monthly directories under `services.cuzk.gov.cz/vfr/`; actual `YYYYMMDD_OB_{code}_UKSH.xml.zip` and `YYYYMMDD_ST_UCIS.xml.zip` are discovered from the official directory listing | Filename/reference date, supported VFR version (`3.1`), record type (`Platne`), batch type (`Plna`), file type and archive-member consistency, distribution timestamp (`Datum`, kept distinct), dataset validity timestamp (`PlatnostDatK/ISUI`, required and consistent with archive date), checksum, codelist values |
| Registered cadastral land-type codebook | Official ISKN codebook `services.cuzk.cz/sestavy/cis/SC_D_POZEMKU.zip` (CSV, Windows-1250) | Code/list validity from `PLATNOST_OD`/`PLATNOST_DO`, expired rows, code versions, checksum |
| Aggregate land categories (ÚHDP) | Official quarterly `services.cuzk.cz/sestavy/UHDP/UHDP-{date}.zip`, discovered by probing available quarterly archives at or before the ceiling | Archive date, SHA-256, CSV total reconciliation; compared only at the same cadastral reference date |

Raw retrieval timestamps and resolved URLs live in `execution.json` under
`source_acquisition`; `sources.json` and `source_coverage.csv` are normalized analytical
metadata with source URLs, checksums, dataset reference dates, versions, CRS, licensing
conditions and limitations. Atom metadata rights and recorded licensing fields are kept
together.

## Outputs

In `results/<analytical_fingerprint>/`:

- `territorial_structure.csv` — total municipal area, connected territorial components,
  cadastral/ZSJ/municipality-part/address/building counts, VFR building and registered
  dwelling distribution, objective morphological core/peripheral grid summary, footprint
  coverage and net residential parcel-proxy density.
- `cadastral_districts.csv` and `parcel_statistics.csv` — per cadastral district and
  municipality: RÚIAN area, parcel geometry/attribute counts, declared and geometric
  areas, coverage/gap/outside boundary, raw and above-sliver overlap, repairs, exclusions,
  duplicate quarantine, size distribution, partial source coverage, and separate
  raw-versus-accepted original inventory counts with `inventory_status`
  (`complete`/`partial`/`unavailable`) and complete-district counts.
- `settlement_structure.csv` — ZSJ rows with official `KATUZE_KOD` relation and
  address-point-inferred municipality parts; municipality-part rows with representative
  points, official part-field counts and spatially inferred ZSJ/cadastral relations.
  Municipality parts, cadastral districts and ZSJ are never treated as equivalent, and
  inferred relationships are labelled as such.
- `land_categories.csv` — registered `DRUPOZ_KOD` categories, names from the official
  codebook, category groups, parcel counts, declared/geometric areas and explicitly
  defined denominators and shares by cadastral district and municipality, plus same-date
  ÚHDP comparison status. Missing and observed-area/geometry flags are separate, expected
  and observed district coverage is reported, absent categories in complete inventories
  are `observed_absent` zero, partial observed-area subtotals withhold municipality shares
  and partial-domain ÚHDP matches; missing whole districts are never counted as available
  and missing areas are never zero. Inventory completeness propagates independently of
  source availability: any quarantined or excluded parcel geometry/attribute record makes
  the inventory `partial`, preserving accepted counts and area subtotals with explicit
  partial denominators and coverage while withholding complete denominators, authoritative
  municipal shares, `observed_absent` categories and verified ÚHDP matches
  (`inventory_incomplete_not_comparable`). Registered categories are not physical land
  cover or actual use.
- `registered_building_statistics.csv` — registered VFR building count and use/residential
  type groups (family, apartment, other residential, non-residential, unknown), completion
  year, registered dwelling count/distribution, floor count, registered and mapped
  footprint area, geometry statuses and coverage, by municipality and municipality part.
  Mapped footprint covered land is the dissolved union of accepted boundary-clipped
  footprints; per-object original/clipped sums, overlap, outside-boundary area and
  boundary-clipped/excluded/missing counts are separate diagnostics. Missing footprints
  yield unavailable area/coverage, not zero; matched-record registered-versus-mapped
  comparison is labelled non-comparable where matching is partial.
- `building_attribute_coverage.csv` — observed/missing counts and coverage for VFR
  attributes, reusing `housing_quality.registry_summary` for residential buildings and
  adding all-registered-building coverage. Missing attributes remain missing, not zero.
- `residential_density.csv` — gross configured grid recorded-dwelling density for
  objective eligible cells (default 200 m, `>=4` residential buildings, `>=90%` recorded
  dwelling-count coverage, family-dominant at `>=0.8`), morphological core (`>=10`
  recorded dwellings/gross grid hectare) versus peripheral eligible cells, mapped
  footprint areas/coverage (dissolved clipped union validated in 0–100 plus raw object,
  overlap, outside and cross-class overlap diagnostics), registered-versus-mapped
  matched-record comparison and net residential parcel-proxy density. Gross edge-cell
  count/share and mean cell boundary-area share are reported without changing the gross
  denominator. Core is a configurable morphological screening class, not a
  legal/administrative centre; multiple or no core cells are allowed. Net proxy reports
  ambiguous/unmatched point joins, missing dwelling counts and coverage separately and is
  not development capacity.
- `spatial_layer_validation.csv`, `validation.json`, `evidence.json`, `parameters.json`,
  `sources.json`, `source_coverage.csv`, `run_identity.json`, `execution.json`,
  `geospatial_contract.json`, `checkpoint.json` and Czech `report.md`.
- Validated geospatial layers in both GeoParquet (EPSG:5514) and web-compatible GeoJSON
  (EPSG:4326 longitude/latitude, canonically ordered/normalized geometry):
  `municipality_boundary`, `cadastral_districts`, `settlement_units`, `parcels`,
  `building_points`, `building_footprints` (one feature per VFR building; multipart
  footprints are not double counted).

Statuses in tabular and evidence outputs are `validated`, `validated_with_limitations`,
`unavailable` and `rejected`; the run-level validation status is `complete`,
`complete_with_limitations` or `validation_failed`. Consumers must ignore rejected and
unavailable values and keep limited values limited. On terminal identity failure all
emitted findings are rejected with a consumption contract and values cleared.

## Geometry and data validation

- Every layer requires EPSG:5514 and finite non-empty allowed geometry types. Coordinates
  are checked for finiteness and plausible Czech EPSG:5514 projected extent plus
  transformed EPSG:4326 geographic extent before consumption/export: invalid core
  boundary fails terminally; invalid optional cadastral/VFR layers are rejected and
  isolated. Invalid geometries are repaired with documented `shapely.make_valid` only in
  tolerant parsing mode with diagnostic original/repaired areas; unrepairable, empty or
  unsupported geometries are excluded and counted exactly once. Final geometry and ID
  postconditions are enforced, and original source objects remain pinned in cache.
- Identity conflicts (missing/duplicate keys, cross-district parcel IDs) are decided before
  geometry filtering so a malformed duplicate cannot revive its sibling. Cross-district
  parcel geometry and attribute `ID_2` conflicts are detected from the original source
  inventories across all cadastral districts before any local geometry validation,
  membership exclusion or duplicate quarantine; every conflicting copy is quarantined in
  every district where it occurs, so a local duplicate in one district cannot allow the
  same ID to survive in another. Duplicate parcel `ID_2` attributes/geometries, RÚIAN
  building identity conflicts and VFR building codes are quarantined, never silently
  first-wins or double-counted. Parcel geometry and attribute inventories are reconciled
  across cadastral districts, joined one-to-one on `(cadastral_code, ID_2)`, and
  post-quarantine audits, counts and areas are recalculated; raw/pre-quarantine
  diagnostics and raw-versus-accepted inventory counts are kept separately. Inventory
  completeness is tracked independently from availability: partial inventories preserve
  accepted counts and area subtotals but never yield complete denominators, authoritative
  municipal shares, observed-absent zeros or verified ÚHDP matches. Raw parcel-area sums and dissolved
  areas are distinct; multipart VFR footprints retain one feature per building code;
  curved, unsupported, missing and repairable footprints are counted separately.
- Parcel overlaps are reported both raw and above the documented `1 m²` sliver
  threshold. Coverage gaps and outside-boundary area are measured against RÚIAN cadastral
  boundaries with a `5 m²` tolerance; zero measured overlap is distinct from unavailable
  geometry. Declared `PAR_VYMERA` and geometric areas are reconciled without forcing
  differences to zero; land-category shares use one registered-area denominator and one
  geometry denominator, and denominators are checked.
- Numeric values are checked for finiteness and impossible ranges (negative/non-finite
  declared area, implausible completion year/floor/dwelling/footprint counts). Missing or
  rejected values are excluded from sums/ratios and never replaced by zero. Points outside
  the validated boundary are flagged; VFR-only register counts remain usable, spatial
  derived metrics report coverage/conditional status. Same-date all-outside VFR
  coordinates reject the VFR family while preserving RÚIAN/cadastral families.
- Cross-layer checks cover VFR/RÚIAN building identifiers (with register-date and scope
  differences disclosed), parcel counts/areas, boundary union differences, zone/part
  spatial inference and source-coverage snapshots. Field-level temporal metadata records
  source dates/temporal compatibility in rows, evidence and layer contracts: mixed-vintage
  cross-source derived metrics are explicitly conditional, unknown dates are not verified
  matches, and a RÚIAN date is never substituted for VFR or parcel field dates. Historical
  VFR-only counts stay independently usable. ÚHDP is compared only when the cadastral
  archive reference date matches the ÚHDP date and the complete compatible category
  domain is available; otherwise comparison values are null and status is
  `vintage_mismatch_not_comparable` or partial unavailable. Missing optional source
  families are isolated without zero substitution.

## Identity, checkpoints and reproduction

Analytical identity includes municipality identity, requested snapshot, documented
parameters (configurable grid/sample/coverage/family/core/dominant-share thresholds,
sliver/boundary tolerances, numeric plausibility bounds, category mapping), normalized
source state/checksums/failure classes, code hashes, runtime library versions and the
versioned analytical/spatial output contracts (contract version 1.2.0; layered usability,
repair/coverage and field-level temporal metadata). Invocation paths,
offline/refresh mode, retrieval timestamps, resolved download URLs and raw failure text
are execution-only in `execution.json`. Feature ordering, CSV/JSON ordering and geometry
serialization are deterministic. Verified checkpoints are reused only when the
fingerprint and every analytical file hash match; tampered or extra files trigger
recomputation from pinned sources. Two fresh offline runs with the same verified cache
produce byte-identical analytical files (execution metadata may differ), and installed
wheel replay is verified with the spatial extras.

## Scope and interpretation boundaries

For land-use plan metadata, designated areas, regulations and spatial development
constraints use the separate phase 8B `spatial-planning` workflow
([documentation](autonomous-planning.md)), which reuses this validated output.
Residential development capacity and conditional housing-demand comparison use the
phase 8C `spatial-capacity` workflow
([documentation](autonomous-spatial-capacity.md)), consuming validated phase 8A and
8B runs and an optional compatible housing-demand run.

The workflow measures existing registered and geometric structure only. It does not
acquire or interpret a municipal land-use plan, legally designated development areas,
flood/soil/other constraint overlays, ownership/title, available development land or
future residential capacity, does not compare housing demand with spatial capacity, does
not make strategic recommendations and does not publish a website. Cadastral land
categories, built-up parcels, building footprints, gardens, agricultural land and
unbuilt parcels are not interchangeable; none implies available development land.
Registered VFR dwellings are not occupied dwellings or population, completion year is
not technical condition, and the morphological grid class is not a planning designation.
The output contract is versioned for future planning/constraint/capacity composition;
spatial domain composition is provided by the existing `compose` workflow; this workflow does not implement new analytical models, land-availability determinations or publication.

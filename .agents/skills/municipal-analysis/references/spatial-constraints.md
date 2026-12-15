# Spatial plans, existing structure and land constraints

- Measure in EPSG:5514; export web layers in EPSG:4326. Validate plausible projected and
  transformed coordinates, geometry, topology and coverage; enforce strict final valid/
  non-empty geometry and unique-ID postconditions after documented repair/quarantine;
  keep intersections above a sliver tolerance and distinguish raw area sums from
  dissolved coverage. Do not publish rejected/quarantined geometry as validated. For the autonomous existing
  structure analysis use `municipal-framework spatial` and the
  [autonomous spatial procedure](autonomous-spatial.md); do not create a parallel
  geometry/source framework. Reuse `spatial_layers`, `housing_quality` VFR parsers,
  `spatial_capacity` density primitives and `ingest` cache pins.
- Existing registered cadastral land categories (`DRUPOZ_KOD`) are not physical land
  cover or actual land use. Unbuilt parcels, gardens, agricultural land and built-up
  parcels are not available development land; never infer ownership fragmentation from
  parcel fragmentation or read/publish personal owner data. Keep buildings, dwellings,
  addresses, parcels and residents in separate units and never treat missing attributes
  as zero.
- Registered VFR dwellings are not census occupied dwellings or population. Grid density
  uses configurable documented gross cell area, minimum building sample and attribute
  coverage, reporting edge-cell boundary share without changing the gross denominator;
  dissolved boundary-clipped footprint coverage (0–100, unavailable with no mapped
  footprint) and raw object sums are distinct from net residential parcel-proxy density.
  Objective morphological core/peripheral classes are not legal/administrative centres and
  no municipality is assumed to have one dominant centre. Preserve field-level source
  dates: mixed-vintage derived metrics are conditional, unknown dates not verified
  matches, and historical VFR-only counts remain independently usable.
- Development inventory (when a separate future phase is authorised): record plan status
  (effective, draft, study, proposal). Designated land is not available land. Readiness
  fields stay separate and default to unknown: permitted use, documented prerequisites,
  verified fulfilment, flood exposure, fragmentation, ownership, network capacity, and
  construction readiness. Network capacity is never inferred from proximity.
- Flood: report each official layer and category separately (HEIS zones, POVIS2 modelled
  extents); never union sources without a documented method; an intersection is not a legal
  prohibition. Soil: BPEJ classes from the authoritative classification under the law
  applicable at the date in question; state the base area of every share; classes I–II are
  not automatically unbuildable; missing BPEJ coverage is not non-agricultural land.
- Overlapping constraints: dissolve within layers, intersect geometrically; never add or
  subtract percentages. Screening buffers are not proposals.
- Plan documents differ by municipality: a national-standard archive can reuse
  an adapter for that format; a GeoPDF or raster plan needs documentary
  extraction. Transcribe operative-text conditions with page references.
- No personal data on private landowners. Do not implement plan acquisition, constraint
  overlays, available-land estimates, capacity or demand comparisons, or web publication
  from the phase 8A spatial workflow.

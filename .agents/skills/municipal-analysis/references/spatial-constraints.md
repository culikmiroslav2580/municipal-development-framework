# Spatial plans, existing structure and land constraints

- Measure in EPSG:5514; export web layers in EPSG:4326. Validate plausible projected and
  transformed coordinates, geometry, topology and coverage; enforce strict final valid/
  non-empty geometry and unique-ID postconditions after documented repair/quarantine;
  keep intersections above a sliver tolerance and distinguish raw area sums from
  dissolved coverage. Do not publish rejected/quarantined geometry as validated. For the autonomous existing
  structure analysis use `municipal-framework spatial` and the
  [autonomous spatial procedure](autonomous-spatial.md); for plans and constraints use
  `municipal-framework spatial-planning` and the
  [autonomous planning procedure](autonomous-planning.md) reusing the same geometry/
  source validation and shared cache; do not create a parallel geometry/source framework. Reuse `spatial_layers`, `housing_quality` VFR parsers,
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
- Development inventory (`spatial-planning`): record official versus resolved plan
  status (effective, draft, superseded, not-yet-effective, study, proposal, conflicts),
  effective dates, supersedes/amendment completeness and territorial coverage;
  explicit official conflicts are excluded, accepted geometry is clipped to the
  validated municipality boundary (original/clipped areas documented, outside/wrong
  municipality rejected), cross-layer duplicates are quarantined before analysis and
  partial adapters are never treated as validated complete. Only explicit machine-readable
  effective geometry from official/local documented adapters enters spatial
  intersections; regulations link by exact plan/area identity, validate date intervals
  and conflicts, and never yield definitive eligibility without applicable validated
  rules. Designated land is not available land. Readiness fields stay separate and
  default to unknown: permitted use, documented prerequisites, verified fulfilment,
  flood exposure, fragmentation, ownership, network capacity and construction
  readiness. Network capacity is never inferred from proximity; missing regulations and
  residential eligibility stay missing/unknown, never fabricated.
- Flood: report each official layer and category separately (VÚV/HEIS declared active
  zone and Q5/Q20/Q100/Q500; POVIS2 modelled extents only with documented method); never
  union sources without a documented method; an intersection is not a legal prohibition.
  Unavailable coverage is null, never zero; declared-layer zero overlap is not verified
  absence of hazard. Soil: BPEJ classes from the authoritative classification under the
  law applicable at the date in question (validity as-of; vyhláška č. 48/2011 Sb., as
  amended); state the base area of every share; classes I–II are not automatically
  unbuildable; missing BPEJ coverage is not non-agricultural land.
- Overlapping constraints: dissolve within unique descriptors (source/layer/legal/
  subgroup), intersect geometrically; combined constraint coverage is a dissolved union
  by legal status and never adds overlapping layers; never add or subtract percentages.
  Use one fail-closed policy: unavailable/rejected/all-unknown coverage is null and not
  counted available; verified absence requires complete verified semantics and known
  date; local default coverage is unverified and partial inventories are lower bounds.
  Screening buffers are not proposals.
- Plan documents differ by municipality: a national-standard archive can reuse
  an adapter for that format; a GeoPDF or raster plan needs documentary
  extraction. Transcribe operative-text conditions with page references.
- Residential capacity (`spatial-capacity`, phase 8C) reuses validated phase 8A/8B
  and optional housing-demand runs. Only effective, analysis-included plan areas are
  considered; stabilized existing residential areas and reserves are not additional
  development capacity; every residential polygon is not available development land.
  Preserve plan area identifiers and distinguish general functional from area-specific
  regulations (quarantine unresolved identifier discrepancies). Allocate overlapping
  areas uniquely, dissolve constraints, count existing dwellings once and separate
  theoretical, replacement/redevelopment and additional capacity using explicit
  versioned low/central/high scenarios. Missing/partial inputs yield conditional or
  unavailable/null results, never fabricated precision or zero. Compare with
  housing demand only in compatible dwelling units with explicit conditional
  realization/delivery assumptions; do not infer readiness, ownership, infrastructure
  capacity, viability or demand satisfaction from geometry or excess capacity.
- No personal data on private landowners. Phase 8A `spatial` does not acquire plans or
  overlay constraints; phase 8B `spatial-planning` reuses its validated outputs and does
  not implement available-land estimates, residential capacity, housing-demand
  comparisons, composition or web publication. Phase 8C `spatial-capacity` consumes
  phase 8B and optional housing-demand outputs; composition integration is provided by the existing `compose` workflow, web
  publication, strategic recommendations and investment feasibility remain deferred.

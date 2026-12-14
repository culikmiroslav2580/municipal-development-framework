# Spatial plans and land constraints

- Measure in EPSG:5514; export web layers in EPSG:4326. Validate geometry, topology and
  coverage; keep intersections above a sliver tolerance.
- Development inventory: record plan status (effective, draft, study, proposal). Designated
  land is not available land.
- Readiness fields stay separate and default to unknown: permitted use, documented
  prerequisites, verified fulfilment, flood exposure, fragmentation, ownership, network
  capacity, construction readiness. Network capacity is never inferred from proximity.
- Flood: report each official layer and category separately (HEIS zones, POVIS2 modelled
  extents); never union sources without a documented method; an intersection is not a legal
  prohibition.
- Soil: BPEJ classes from the authoritative classification under the law applicable at the
  date in question; state the base area of every share; classes I–II are not automatically
  unbuildable; missing BPEJ coverage is not non-agricultural land.
- Overlapping constraints: dissolve within layers, intersect geometrically; never add or
  subtract percentages. Screening buffers are not proposals.
- Plan documents differ by municipality: a national-standard archive can reuse
  an adapter for that format; a GeoPDF or raster plan needs documentary
  extraction. Transcribe operative-text conditions with page references.
- No personal data on private landowners.

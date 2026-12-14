# Distribution and licensing

Use before building any package meant to leave the repository.

## Licensing, per published material

Apply [the shared rights assessment](../../../shared/public-sector-information-rights.md)
before requiring a licence. Keep the decision categories, source conditions and status of
verification distinct. Assess statutory exceptions and actual limited factual extracts on
their evidence.

Inventory actual files and their contents. Record source, original and dataset links, dataset
version, reference and retrieval dates, terms and evidence links, transformation, attribution,
decision, and what remains uncertain. Distinguish individual facts, reproduced values, extracts,
database rights, original text and designs, derived visualizations, geometry, executable
software, fonts and other third-party assets. Apply the project's licence only within the
rights held by the project. Preserve third-party conditions, including changes and attribution.

Identify the exact upstream data behind each map layer and static representation. Record
basemap, incorporated components and downloadable data separately. Match applicable terms
to the exact source distribution. Assess actual redistribution, including payloads loaded by
scripts. A retrieval error is evidence of an access problem only. Check authoritative
metadata, the provider's rendered terms or another primary source. Flag material unresolved
rights after that check. General disclaimers do not grant rights.

Document the exact component and public capability affected by any exclusion. Isolate that
component and preserve independent visualizations and supported derived statistics. Prefer the
most complete supported public distribution. Retain a restricted alternative only where
needed. Test the links, controls, fallback, print and explanatory text of each retained
variant against its actual files.

Identify the software actually conveyed and assess licence obligations and dependency
compatibility. For covered software include its licence notices and provide applicable
corresponding source in the preferred form for modification, including build scripts or
installation instructions where required. A licence label or a link to a private repository
does not satisfy source availability. Keep code, data and documentation rights distinct.

## Two packages, never one

- **Public distribution:** built from an explicit allowlist; any file matching neither the
  allowlist nor the denylist stops the build. Contains pages, assets, permitted data
  downloads, registries readers need, licence and attribution notice, README for preview,
  and a distribution manifest with size and SHA256 digest per file. Check for local paths.
- **Internal review archive:** sources, builders, tests, audits, registers, validation
  results, screenshots and an inventory with hashes, plus the public ZIP unchanged.

Neither contains raw source stores, credentials, local configuration or unnecessary personal
data. Both are deterministic (fixed timestamps, sorted members).

## Editions, deployment and rollback

Editions are immutable version folders (`<path>/<version>/`); corrections create a new
version. Deployment copies the unpacked public package unchanged; a stable alias points to the
current edition. Rollback repoints the alias. Deployment and choice of URL are owner
decisions; document the steps, do not execute them.

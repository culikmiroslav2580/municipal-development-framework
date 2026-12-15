---
name: municipal-publication
description: Assemble or verify an evidence-first municipal publication from validated inputs. Use for public scope profiles, reproducible static editions, interactive data, rights, accessibility, AI disclosure and release gates.
metadata:
  version: "1.1.0"
---

# Evidence-first municipal publication

Start from authoritative outputs and an explicit publication scope. For an autonomous
demographic run, use `municipal-framework publish-demography RUN --out SITE`, with
`--interpretation FILE --ai-tool NAME` if an AI narrative is in scope. Use the actual
agent name and an empty directory outside RUN. Check the manifest, links, rendered
values and the print page. Do not copy private review records into the site. For a
prepared profile use `municipal-framework publish PROFILE --analysis ANALYSIS --out SITE`.
Analysis can be
published independently of an optional proposed strategy or audit. Apply scope during
generation and packaging to pages, links, downloads, print, software and attribution.

- Catalog each material finding and scenario against a public location or a documented
  exclusion. Cover purpose, assumptions, baseline, mechanism, uncertainty and comparison.
- Maintain access to figures, maps, exact values and methods without relying on scripts.
  Validate numbers against outputs, and check mobile, desktop, print and offline paths.
- Assess rights at component and spatial-layer level. Identify the actual distributed
  material, applicable rights, attribution and corresponding source obligations. See
  [licensing](references/distribution-and-licensing.md) and the [shared rights procedure](../../shared/public-sector-information-rights.md).
- Describe AI contribution, deterministic calculations, documented verification and
  interpretive limits. Keep pending approvals and workflow placeholders in technical or
  private review records. Validate the public candidate itself before approval, including
  print and downloadable narrative.
- The owner controls approval and deployment. Use the
  [release procedure](references/release-states.md) and independently verify the actual ZIP.
  The standalone command builds a local review candidate. The consuming project must
  supply its release record, products, licences and publishing destinations.

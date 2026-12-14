# Evidence-first publication

Use when designing or restructuring an edition, writing findings, or deciding where a
limitation goes.

## Architecture

- The analytical evidence is the primary product. A policy proposal, if any, is a separate,
  explicitly labelled section that links to findings; readers never need it to understand
  the diagnosis, and analysis pages never depend on it.
- Organise by topic a resident would look for (population, housing, territory, economy,
  services, finances, scenarios, sources), not by project phase. Slugs stay stable across
  editions; navigation labels may be shortened.
- The overview page lists the headline of every finding (each must stand alone) and links to
  what readers can explore themselves (map, local profiles, interactive charts, glossary,
  sources). It does not promote the proposal.
- Related findings link to each other in both directions where the link answers a likely
  next question; avoid circular "see also" chains.

## Three reading levels for every finding

1. **Immediate:** a question (kicker) and a headline that states the answer with its number.
2. **Evidence:** chart, map or table; the number with unit and period; one paragraph of
   explanation; the comparison it rests on.
3. **Verification (collapsed):** exact values, data kind, period, geography, method, source
   links, evidence identifiers, downloads, reproduction steps.

A limitation that changes the meaning (scenario ≠ forecast, conditional capacity ≠ readiness,
registered capacity ≠ available service, appraisal ≠ profitability, association ≠ cause,
scheduled ≠ observed) is a visible box at level 2, never only inside level 3. Keep the pair
"what the data support / what they do not establish" on every finding.

## Data kinds

Label every number with one kind and keep them visually and verbally distinct: observed,
register record, calculated indicator, reconstructed estimate, modelled value, modelled
spatial extent, conditional scenario, hypothesis, normative proposal. Dates say what they
are: reference period, download date, plan effective date, modelled day.

## Corrections

Keep a correction register in the edition sources: each item with identifier, status
(corrected, preserved, proposed), plain-language description and the test that verifies it.
Never edit a historical review or a frozen edition to hide a deficiency; record a proposed
correction instead.

## Public narrative versus development history (S42)

Transparency means a reader can check every finding: source, period, method, limits and the
result of validation. It does not mean publishing how the project got there.

- Before the first release, nothing public mentions earlier drafts, internal or adversarial
  reviews, corrected shortcomings, handovers between agents, development decisions, task,
  phase, spec or review identifiers, or repository paths of internal review files.
- Keep the substance: a conclusion that came out of a review becomes a property of the
  current edition ("Udržet počet obyvatel by vyžadovalo…"), not a story ("Oponentura
  upozornila, že dřívější návrh…").
- A short description of the independent verification method belongs in the methodology
  section; a list of what was changed between unpublished versions does not.
- Notes inherited from frozen review records are reworded for the public page in code (an
  explicit per-claim mapping), so the frozen record itself stays unchanged.
- After a public release, corrections of published content are disclosed in a public
  correction notice; that is not development history.
- A test scans the visible text of every public page for such wording.


## Scenario completeness

For each material published scenario give its purpose or question, geographic and time reference,
baseline, traceable parameters and assumptions, outcome and interpretation limits. Explain
common settings once and contrast each alternative with its reference case. Distinguish observed,
transferred, reconstructed and assumed inputs. Separate demographic assumptions from housing,
capacity, infrastructure, fiscal and illustrative investment variants. State whether sensitivity
components were independently combined, which observation windows apply and how exceptional
observations are treated. Explain what model validation established and report relevant
simpler benchmarks and documented limitations.

Provide a readable comparison and a local public methodology link beside the interactive
tool. Use exact, rights-cleared machine data for verification and appropriate rounding in
narrative tables. Label dates, units and cumulative versus annual values. Keep the essential
interpretation available with JavaScript disabled and in print. Conditional scenarios
and their range do not imply a forecast or probability interval without a probability model.

Complete a reader-oriented review against the released artefacts. Starting from each
prominent scenario-dependent claim, follow the link and verify that an independent reader
can explain the scenario, the change from baseline and the outcome without internal research,
private files or agent conversations. Check every rendered identifier against the pinned
authoritative definition and outputs. Resolve or disclose material gaps before release.

## Comparison with an official strategy (S40)

- Compare like with like: method, starting value, variants and horizon of each projection,
  read from the pinned document by code. Overlapping ranges are not statistical agreement,
  and neither set is a probability.
- State when the official document was prepared and which later data the comparison uses;
  a different result with later data is not an error of the document.
- Publish the full list of selected checked claims with their category, not only the
  contradicted ones, and say that the selection is not representative of the whole document.
  Keep contradicted, unsupported, outdated, not verifiable and normative differences apart.
- Give the official document's strengths (scope, concrete actions, participation, approval)
  and the project's own limits on the same page.
- Remove internal issue identifiers from public notes.

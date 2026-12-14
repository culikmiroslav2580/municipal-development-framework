# Auditing an official strategy document

Use the framework's document extraction, claim candidates, intervention registers and
similarity components. The project supplies pinned documents, coverage rules, evidence
resolvers and interpretations. Clause, programme and action-plan identifiers are local.
Run deterministic extraction with municipal-framework audit-extract. No candidate
or similarity score is a verified factual verdict.


## Procedure

1. **Pin** the document and its action plan in the source store (URL, sha256 content hash, date).
   Quote exactly; record the PDF page. The build fails a claim whose normalized quote is
   not on its page.
2. **Extract every sentence** (`municipal_framework.document_text`, `municipal_framework.claim_candidates`) and flag
   numerical, comparative, causal, predictive and historical content. Normative sentences
   (goals, values) are not empirical.
3. **Select and split claims** into the register: one verifiable statement per claim,
   with type, topic, geography, period and the source the document cites.
4. **Give every empirical sentence a disposition**: assessed (linked to a claim), fragment,
   out of scope with a stated reason (section rules in the configuration), or unassessed.
   Publish the accounting and proportionate evidence, documenting draft-only or rights-limited material.
5. **Reconcile before judging**: indicator definition, population concept (for example the
   ČSÚ count versus a municipal register), territory (municipality, town, settlement
   part), reference date and data revisions. A difference that a different definition
   could explain is "insufficient evidence", not "contradicted".
6. **Assess twice**: with information available when the document was prepared, and with
   later data. Keep both verdicts; later data never make an earlier claim "wrong" at the
   time it was written. Old data used when newer were available is "outdated".
7. **Write the evidence**: every number in an explanation is a placeholder filled from the
   value registry (`{ID}`, `{ID|abs}`, `{ID:N}`), never typed. Each claim lists the values
   used, their input files and hashes, counterevidence and uncertainty.
8. **Check the project's own earlier assessments** of the same document and record every
   draft change in the private reconciliation (`reassessment`). The earlier edition stays unchanged.

## Verdicts

| Code | Czech label | Use when |
| --- | --- | --- |
| supported | Podloženo | Same definition, value within the stated precision |
| partially_supported | Částečně podloženo | A comparable direction holds but its stated magnitude or scope does not. Assess distinct causal propositions separately. |
| misleading | Zavádějící | Literally true but the framing changes the meaning (for example a selective period) |
| contradicted | V rozporu s daty | Same definition and the evidence excludes the claim |
| insufficient_evidence | Nedostatek dokladů | Cannot be confirmed or refuted from public data; definition unclear |
| outdated | Zastaralé údaje | Correct for its source year, but newer data existed when the document was prepared |
| not_testable | Empiricky neověřitelné | Scenario assumption, value judgement or untestable formulation |

Insufficient evidence is not falsification. Publish supported claims as visibly as
contradicted ones.

## Migration claims

Claims about who migrates where (for example young residents leaving for the regional
capital) need jointly classified age × destination data; age margins and destination
flows separately can show consistency but not the joint claim. Without joint data the
verdict is "insufficient evidence", with the statistical request that would decide it.

## Supporting materials and similarity

Look for the analytical materials behind the document (appendices, earlier strategies,
territorial analytical documents, theses). Record where you looked and what was not found
(`corpus_gaps`). Not finding them is a limitation, not proof of absence. Textual overlap
with other documents is handled in `document-similarity.md`.

No evaluation of parties, representatives, processors or authors; the audit concerns
evidence. Material findings need human approval before any external publication.

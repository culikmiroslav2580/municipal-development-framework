# Release states, owner approval and AI disclosure

Rules for a public distribution and its separate release record.

## Two build states

- **Review candidate** (default): the release record and manifest identify the pending
  state. Readers and reviewers see the intended public wording in the distribution,
  including its substantive uncertainty and documented verification. Keep approval
  queues, reviewer instructions, draft notices and placeholders in technical metadata
  or a separate private review package.
- **Approved public edition**: contains only items the owner approved for inclusion, a
  truthful description of verification, current limits and uncertainty, a working correction
  contact, the responsible publisher, licences and source references.

Keep the state in one owner-edited file.
Exclude that file from the input digest, so an approval can name the digest of the exact
candidate the owner read. The builder refuses an approved build with missing owner fields or
decisions; a separate gate also
checks the digest, committed inputs and the visible text for review-only phrases and
internal identifiers.

## Required owner decisions (risk-based)

Do not ask for human review of every intermediate artifact. Ask for an explicit decision
(approve the wording or exclude the item) on: the AI disclosure, the principal findings that
drive the diagnosis or public expenditure, every negative or misleading assessment of a third
party's document, every reported textual match, and the final release. Identify AI-generated
assessments and describe documented verification. Absence of a recorded approval establishes
the approval status only. An agent lists the required decisions; it never records one. Approval does not turn an uncertain conclusion into
an established fact, and an approved item may stay uncertain if the page says so.

## AI disclosure (public method section)

Say in plain language:

1. Who did the work: the AI tools by name, and what the human owner did (objectives, scope,
   decisions, manual retrievals, release). No implied team of human experts.
2. What deterministic code computes and that it gives the same results from the same inputs.
3. That the code itself was written by AI and that tests check the implementation, not the
   choice of sources, definitions or assumptions.
4. What is AI judgement, and that it cannot be reproduced exactly by rerunning an agent.
5. How results were checked; that agreement between AI agents is not independent
   verification.
6. What a human checked, when the owner supplied and authorized a statement. Use the
   authorized wording. Omit the block from the reader-facing copy when no such statement
   is available. Preserve verified facts about the owner's contribution elsewhere in the method.
7. What a reader can verify alone. Publish the responsible publisher and correction contact
   when confirmed. Missing release fields remain blockers in the release gate.

Name AI tools only in this section; elsewhere public pages describe the current edition, not
the work history.

## Candidate content check

Inspect the actual candidate ZIP before approval. Check its HTML, print edition and
downloadable narrative for internal release language, placeholder publisher or contact
instructions and claims about what a human has or has not checked. Test this in the pending
state as well as the approved state. Confirm separately that the pending candidate still
fails the release gate and that the public method retains the AI disclosure and material
limits of verification.

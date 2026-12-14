# Document similarity analysis

Purpose: find where the text and numbers of a document can be traced to earlier documents,
so that readers can check the origin of its data. It is not a plagiarism test.

Use municipal_framework.text_similarity on pinned document units.

## Corpus

- Each document has id, title, kind (thesis, public strategy, regional report, national
  methodology), authorship, date, URL, sha256 content hash and reuse conditions in the configuration.
- Full texts stay in the content-addressed store (`corpus-import` adds owner-supplied
  copies by hash, read-only); never in Git.
- Record searched-but-missing documents as corpus gaps (earlier strategies, the same
  processor's work for other municipalities, territorial analytical documents).

## Methods and tiers

| Method | Detects | Tier |
| --- | --- | --- |
| Exact sentence (normalized: NFC, lower case, dashes, quotes, digit groups, ranges) | Copied sentences | Material |
| Near-duplicate (sequence ratio ≥ 0.8) | Edited sentences, OCR differences | Material |
| Passage (consecutive sentences sharing stem 7-grams; containment, boilerplate share) | Copied paragraphs | Material if containment ≥ 0.5, ≥ 10 shared 7-grams, boilerplate ≤ 0.5 |
| Shared distinctive numbers (≥ 2; years excluded) | Common tables | Supporting |
| Configured unusual values (known errors) | Shared errors, a strong sign of a common origin | Supporting |
| Lexical (TF-IDF cosine on stems) | Similar content in different words | Candidate for human review only |

Boilerplate: 7-grams that occur in at least `boilerplate_docs` corpus documents are
discounted (templates, legal phrases, methodology wording).

## Reporting a match

Both passages with exact locations, dates of both documents, method and score, citations
found in either passage, shared numbers and errors, alternative explanations (common
earlier source, the same statistical table processed independently, a template, reuse with
permission) and human review status (`pending` until a person checks it).

Never infer plagiarism, authorship, intent or misconduct from a score. Document dates do
not prove the direction of copying. Quote corpus documents only in short excerpts with
attribution; do not republish copyrighted texts.

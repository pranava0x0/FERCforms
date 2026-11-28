# Validation and agent review — November 28, 2026

This is the earlier 427-document checkpoint, before integration with PR #19. For the combined 490-document corpus and implemented VA/SC brief, see the [current validation](case-preparation-validation-2026-11-28.md).

## Source and data boundaries

- Original committed corpus: 407 documents, 813 noncompliance findings, 10 Other Matter records. The earlier 823 count combined the two record kinds.
- Twenty new documents were source-verified: four FERC audits, ten Virginia documents and six South Carolina documents. State additions retain metadata-only findings status.
- The primary agent independently re-fetched all 16 state sources with the pipeline User-Agent: HTTP 200, PDF magic, full SHA256 and page count all matched; canonicalized source URLs each occur exactly once in the seed inventory. Results: `data/sources/state-depth-verification-20261128.json`.
- FERC discovery read 742/742 unique results in the recorded date window, cross-checked the official index, and verified all four candidate PDFs. All 89 new finding/recommendation quote fields matched an independent PDF reading view. Coverage is complete for the recorded query, with its indexing limits documented.
- Page-cited reference-topic evidence covers 104 documents / 326 excerpts, including 23 reviewed state paragraphs. Every quote/page/hash passed `pipeline.evidence --verify`; existing audit theme and customer-harm rules are unchanged.
- Reference-topic matches express subject matter. They do not establish adoption, noncompliance, or monetary customer harm. State administrative/reference documents without readable source PDFs remain descriptor-only.

## Repeatability and UI

Two fresh CLI processes extracted Cleco’s 72 pages byte-identically. The reproduced failure was structural: a wrapped year was mistaken for a finding number. Sequence/count validation and targeted overwrite requirements protect normal refreshes. This does not claim universal byte-identical re-extraction across library versions.

After targeted source review, Cleco's corrected 12 findings / 59 recommendations were promoted. Its cover states those counts; all 71 summary/recommendation quotation fields independently matched the PDF. Other existing report finding structures were not bulk reprocessed. Cleco's amount citations were regenerated against the corrected findings.

Repeated same-input site builds produced identical hashes for JSON, CSV, and all llms outputs. Evidence generation retains reviewed paragraphs from a hash-bound canonical input. It removes obsolete automatic evidence when a replacement source has no matching topics, and refuses curated source drift. Standalone llms generation includes the same sidecars as the site build.

Browser checks covered amount disclosure, verbatim quote and page source, VA/SC jurisdiction and topic filters, selected-topic persistence, reset/empty states, extensionless SC PDF source links, dark mode and a 375×812 viewport. Citation controls and the jurisdiction selector met 44px. A long document-type pill initially caused overflow; wrapping and grid minimums fixed it. Final measured content width was within the mobile viewport.

## Agent-run retrospective

| Run | Why delegation fit | Useful result and verification | Durable improvement |
| --- | --- | --- | --- |
| Extraction investigation | Reproduction and CLI/snapshot changes could run independently of UI | Repeated real extraction; source-derived root cause; safe CLI defaults; 35 focused tests | Sequence/count gates, regression fixtures and safe-refresh docs |
| Product specifications | Parallel product synthesis requested explicitly | Three detailed tool specs with input/output contracts, negative tests and acceptance gates | `case-review-tools.md`; document role never implies every passage’s speaker/adoption |
| State depth | Open discovery, two portals, caption verification and source analysis | 16 verified sources, 23 reviewed paragraphs; root independently re-fetched and deduped every source | VA API recipe, SC challenge seam, ingest logs/manifest and canonical curated evidence |
| Amount expansion | Bounded source-page work independent of state discovery | Expanded eligible own-text figures while preserving other fields and text caches; offline and independent source-page checks | `--all --missing`, explicit cache/fresh semantics, token-boundary checks and failure exit/logging |
| Evidence review | Adversarial review of new cross-file behavior | Found stale evidence, standalone export omission, selection-state loss and inaccurate federal-only copy; all fixed | Negative regressions plus browser checks |
| FERC refresh/review | Linked discovery, source verification and format handling | Proper pagination found four audits; native public-file download; checked source counts/quotes; independent review caught three error paths | `pipeline.discover`, public-only fallback, malformed-shape/total/backoff tests and refresh note |

Token and tool-use totals were not exposed by the agent tool. Tokens-per-useful-result cannot be calculated without inventing measurements. The runs produced bounded outputs and concrete retained safeguards; no broad research fan-out or paid API was used.

## Preserved local artifacts

Baseline tests exposed 68 ignored/untracked report records and five untracked placeholder seed files that could contaminate a rebuild. They were preserved, not deleted, in `.local-quarantine/2026-11-28/`; `manifest.json` records every original path. This local folder is excluded from Git and the pipeline. Source verification is required before restoration to ingestion paths.

## Earlier checkpoint — before PR #19 integration

- **427 documents:** 127 FERC audits, 49 state audits, 31 prudence-review documents, 136 state-rate-case documents and 84 state-reference records.
- **839 noncompliance findings + 11 Other Matter records**, with **2,162 recommendations**. Virginia has 17 documents; South Carolina has 13.
- **133 cited amounts in 59 reports:** `pipeline.verify_amounts --live` checked every citation against cached source PDF bytes, zero failures. `--fresh` is the explicit network re-fetch option; this verification does not imply that all 59 PDFs were downloaded anew. Two quotation sentences span page breaks; their exact monetary tokens were checked on the cited source page and the surrounding source context was reviewed.
- **104 evidence sidecars / 326 excerpts**, including all 23 reviewed VA/SC paragraphs: `pipeline.evidence --verify` passed exact quotation/page/hash checks, zero failures.
- Full suite: **241 passed / 9 skipped**, exit 0. Skips depend on optional local PDF/text caches. Existing LibreSSL and library deprecation warnings remain; no new dependency was introduced.
- Desktop/dark-mode and 375×812 browser checks passed for affected flows. Repeated same-input output hashes and `git diff --check` passed.
- Changes are committed locally on `vibe/cited-patterns-state-depth`; no deployment is implied by the local preview. The three review tools are specifications, not implemented features.

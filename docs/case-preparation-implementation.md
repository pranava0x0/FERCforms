# VA / SC case-preparation brief

Implementation decision, November 28, 2026. User-authorized continuation of specification 1 in `case-review-tools.md`. Implemented in PR #19; see the [validation record](case-preparation-validation-2026-11-28.md).

## Chosen approach

A dedicated `case-preparation.html` page uses the existing palette, system typography, native form controls and source-thread cards. A small baked pilot index loads only on that page. An embedded explorer panel would crowd the browsing flow; a backend adds no necessary capability for this bounded, public-record pilot.

## Evidence and annotation contract

`data/case_annotations.json` is additive and leaves audit findings and topic sidecars unchanged. Each selected passage has a stable ID, exact quote and physical PDF page, explicit speaker and statement role, an optional source-supported outcome, and an exact attribution passage/page. Every annotation is bound to its report's official URL and PDF hash. A position recited in a final order remains a position. An examiner recommendation remains an examiner recommendation unless a separate commission adoption passage is captured. No subjective stance, legal-effect score or generated factual summary is introduced.

The controlled annotation vocabulary is local to this tool: statement roles distinguish requests, recommendations, agreements, determinations, procedural directions and mixed/reported positions. Outcome labels apply only to explicit commission passages, never to a staff recommendation or proposed order. These are the position/outcome annotations explicitly requested by the user, not new corpus themes or collections.

The committed document ledger records the source-verification snapshot: PDF hash, page count, readable/low-text page counts and extractor version. Low-text flags may include blank pages and are not certified scan diagnoses. Missing local sources are recorded as unavailable rather than inferred clean. Builds validate report identity, dates, source and annotation structure; `python -m pipeline.caseprep --verify` additionally verifies all available receipt hashes and every cited quotation/attribution against its actual PDF page. Fresh checkouts can build from committed validated inputs without pretending to have re-fetched PDFs.

## Retrieval and outputs

Required jurisdiction, exact utility identity (optional all), optional target docket, topic or literal phrase and required review-as-of date. Results group same-case evidence, same-utility history, same-state examples, then optionally the other pilot state's analogies. All obey the cutoff; later documents never supply an earlier outcome. Docket matching uses normalized exact identifiers. Unknown dates stay excluded. Coverage reports held, date-eligible, readable, actually searched annotated documents, unannotated, unavailable/scanned and matched documents/cases. It explicitly bounds search to selected source-checked passages, not entire PDFs or every docket filing.

Every passage and role/outcome annotation links to its physical PDF page. Document and chronology entries link to the original. No implied latest legal status. Markdown and formula-safe flat CSV exports come from the same result object as the UI, preserving quotes, annotations, dates, group, match reason, evidence IDs, source links, and coverage. Empty/error states retain scope and never imply compliance.

## Verification

Source-page verification; held-out whole-case retrieval checks; positive and negative role cases; proposed order and party request inside order; future and unknown dates; exact case/utility matching; duplicate-case counting; missing/scanned text; tampered quotes/hash/source; hostile strings and spreadsheet formulas; export parity. Browser exercise covers both states, cutoff changes, same-case grouping, empty matches, source links, exports, dark mode and 375×812 layout. Usability/time-saving hypotheses still require human pilot measurement.

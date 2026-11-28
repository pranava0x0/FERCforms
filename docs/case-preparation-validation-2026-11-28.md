# Case-preparation brief — implementation and validation

Implemented in the combined work for [PR #19](https://github.com/pranava0x0/FERCforms/pull/19). Start at [case-preparation.html](case-preparation.html), also linked from the explorer.

## What is available

- **31 held documents:** 18 Virginia and 13 South Carolina. The source-verification snapshot has readable text for 24; 21 have selected annotations. Unavailable PDFs and readable-but-unannotated records remain linked in the chronology and coverage ledger.
- **32 annotations across 13 cases**, including requests, staff and examiner recommendations, agreements, commission determinations and procedural directions. Each has an exact source quote/page, speaker/role, separately cited attribution basis, official source URL, PDF hash and check date. An explicit outcome label is captured only where supported. Staff statements and proposed-order terms never supply commission outcomes.
- Required review date, jurisdiction, exact utility priority, optional primary-docket priority, existing topic and literal-phrase matching. Same-case, same-utility, same-state and optional other-state evidence are separate groups. Every group obeys the same cutoff.
- Markdown and CSV exports derive from the UI's result object and retain scope, chronology, coverage, quotes, attribution, date, source-page links and PDF hashes. Formula-like cells are escaped.

Document dates govern the retrospective cutoff. The brief does not assert contemporaneous library possession, current legal effect, full-text search or complete docket coverage. Combined filings currently use their listed primary docket. Low-text flags mean fewer than 50 extracted characters, which may indicate a blank or scanned page; they are not manually certified OCR diagnoses. Unannotated sources are not treated as issue-free. Human retrieval-time and precision/recall pilot measurements remain unperformed; no productivity claim is made.

## Verification

| Check | Result |
| --- | --- |
| `python -m pipeline.caseprep --verify` | 31 document receipts; all 32 quote and attribution pairs matched the cited source pages; verified source hashes intact |
| `python -m pipeline.evidence --verify` | 104 documents / 326 topic excerpts, zero failures |
| `python -m pipeline.verify_amounts --live` | 133 dollar citations, zero failures; cached source bytes, not a claim of 59 fresh downloads |
| Full Python / Node-backed unit suite | 377 passed, 10 optional-cache skips |
| Full Playwright E2E suite | 113 passed; brief's 13 checks rerun after final output/copy changes, all passed |
| Same-input rebuild | All 16 generated data/llms outputs retained identical SHA256 hashes |
| Manual browser check | VA and SC selection, exact attribution and source links, document counts and dark-mode card layout observed |
| Responsive tests | 375×812 light/dark and 1280 dark, no horizontal overflow, primary controls at least 44px |
| Export checks | Actual browser Markdown/CSV downloads parsed; all displayed evidence IDs, quotes, attribution and source links retained |
| Negative checks | Invalid/unknown dates, future-outcome leakage, unknown utility, duplicate case/document counts, proposed orders, requests inside final orders, unannotated/scanned/missing sources, tampered quote/page/hash/source, HTML injection, CSV formulas, and data-load failure |

Whole-case evaluation checks cover 12 named VA/SC cases; the source set spans 13. The negative phrase “Nova Scotia” finds no selected passage even though it occurs in an unrelated witness-biography auto excerpt in the wider explorer. These are deterministic retrieval/source checks, not a substitute for independent human usability evaluation.

The full browser run found six old hard-coded `126` count assertions. They now derive their expected count from the baked metadata while retaining exact paging/count assertions; 127 audits are present. The explorer's jurisdiction and topic counts now survive the index/detail split without requiring fetched finding bodies. Card-field parity and split/merge tests remain green.

## Integration and security

PR #19's original 473-record work is retained. Adding this chat's 16 state sources and Idaho Power yields **490 documents**, with 127 FERC audits, 93 state audits, 31 prudence reviews, 150 rate-case documents and 89 state-reference records. The combined finding counts are **872 noncompliance findings + 11 Other Matter records**, with 2,158 recommendations. Three overlapping FERC records were deduplicated; their existing signed-report quote-hash receipts were preserved. Native PDF page counts and amount-page citations were reconciled with the earlier combined PDFs' four eLibrary receipt pages. Cleco's separate reviewed 12/59 correction is retained.

The earlier 427-record validation note is a pre-integration checkpoint. Source-only reference records in this brief remain metadata-only; existing separately snapshot-tested CPUC Findings of Fact parsing from PR #19 is preserved. No prior PR source was dropped to fit the pilot.

[Security review](security-review-2026-11-28.md): current vibe-coding-security index checked; no applicable listed package advisory found. [Issue #20](https://github.com/pranava0x0/FERCforms/issues/20) is addressed with Playwright 1.65.2, maintained Chrome 158.0.8127.38, explicit sandboxing and a command-line regression. PR #19 had no open review threads or reported CI checks at inspection. There is no claim that source-access walls, OCR work or historical backlog items are all resolved.

No agents were spawned for this implementation. The work was bounded to local code, committed source data and a known PR, so direct inspection, scripts and the existing E2E harness were appropriate. No model API, backend or new runtime dependency was added.

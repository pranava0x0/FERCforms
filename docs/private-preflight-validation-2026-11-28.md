# Private filing preflight validation

The CLI and local viewer were exercised using synthetic drafts and already-public documents. No private filing was used, committed or sent to a remote reviewer. Work is isolated in `vibe/private-filing-preflight`; the concurrent Claude worktree is untouched.

Final result: **34 states, DC and twelve held FERC form contexts; 439 held documents, 252 verified PDFs and 2,187 evidence entries.** Both tested extractors passed **421 unit/integration tests (10 optional-cache skips), 79 private browser checks with no skips, and 52 public-case replays**. The sections below retain earlier checkpoints separately.

## First expansion checkpoint

The catalog holds 283 documents across VA, SC, CA, FL, IL, MO, NJ, NY, PA and FERC. It contains 2,084 page-verified evidence entries from 186 cached public PDFs. These are selected historical passages, not complete docket coverage. A verified PDF can contain no admitted passage; an admitted passage in an undated source is excluded from cutoff searches.

| Jurisdiction | Held documents | Verified PDFs | Dated documents with passages | Evidence entries |
| --- | ---: | ---: | ---: | ---: |
| VA | 18 | 15 | 13 | 22 |
| SC | 13 | 9 | 8 | 10 |
| FERC | 127 | 125 | 98 | 1,883 |
| CA | 38 | 1 | 1 | 10 |
| FL | 14 | 7 | 6 | 15 |
| IL | 15 | 8 | 4 | 15 |
| MO | 7 | 7 | 1 | 11 |
| NJ | 8 | 5 | 4 | 41 |
| NY | 13 | 5 | 3 | 36 |
| PA | 30 | 4 | 4 | 41 |

California's PG&E decision was adopted June 12, 2025 but explicitly issued June 16. Its cutoff uses the latter, with the exact caption quote and page recorded in `data/preflight_source_dates.json`. A Missouri order explicitly distinguishes issue and effective dates; its receipt restores a previously missing issue date. The 868-page PSE&G audit cover gives only December 2022, so it remains undated and excluded. California's reviewed approval passage includes the reporting conditions in the same quotation. Source downloads and caption checks: `data/sources/preflight-source-verification-20261128.json`.

## Checks

- **403 unit/integration tests passed; 10 optional-cache skips.** Contracts cover deterministic matching, exact offsets, future/unknown dates, form filters, self-source exclusion, role/outcome distinctions, editable reviewer fields, immutable evidence, bounded extraction and explicit exports.
- **22 private browser checks passed** using the actual CLI, local server and maintained sandboxed Chrome. They cover ten jurisdictions and Forms 1/2/6, edits/export/reload, exact source/draft text, 375×812 and dark mode, hostile strings, cutoff/low-text states, network/storage checks and pending-import cancellation. Both PR review findings are fixed and have regressions: a cleared delayed import cannot restore draft text; supplementary Unicode cannot shift a citation highlight.
- **186 source PDFs / 2,084 evidence entries verified** against their recorded hashes and exact physical pages, including all attribution citations and issuance-date receipts. Missing or changed source bytes fail strict verification.
- Disposable-parser timeout, crash and invalid-result tests leave no child process or implicit file. Export failure leaves no partial packet; output is exclusive and mode `0600`, outside all Git worktrees/checkouts. Supplied page labels above 500 retain their original number while input page count stays capped.

The browser sends packet validation and explicit export only to loopback. No raw-file upload route, external API, analytics, browser persistence or automatic save is present. The source catalog is public evidence only. Keep inputs/packets in an unshared, unsynced local folder. PDF process limits are not a security sandbox; packet validation does not attest the original file's bytes. Human relevance, time saved and complete legal applicability remain unevaluated.

The [vibe-coding-security index](https://pranava0x0.github.io/vibe-coding-security/llms-ctx.txt) was refreshed and checked against the packages used here. No applicable listed package advisory was found; no runtime dependency was added. The bounded credential-pattern scan covered nine feature/test files and found no matches. Receipt: `data/sources/private-preflight-security-20261128.json`. This is not a comprehensive vulnerability audit.

## FERC form-context checkpoint

Scope quotations on physical page 1 establish Ohio Power's Forms 1/3-Q and NET Mexico's Form 549D. The private catalog corrects their legacy `3`/`549` tags through `data/preflight_form_contexts.json`, without rewriting shared report records. The superseded annual Form 549 mention on NET Mexico page 16 is not its audit scope. Both correction receipts are hash/page checked and visible beside selected evidence.

All twelve held contexts were exercised through the real CLI and browser: 1, 2, 3-Q, 6, 6-Q, 60, 65, 552, 549D, 501-G, 580 and 714. **404 unit/integration tests and 31 private browser checks passed.** The FERC official file-list link is labeled as a file list; the cached public PDF link carries the actual cited page.

## Expanded source and private-review checkpoint

The current catalog contains **439 held documents, 252 hash-verified public PDFs and 2187 evidence entries** across **34 states, DC and FERC**. There are 1581 distinct document/page/quote receipts; one passage can support multiple existing topics. Forty-four reviewed position/outcome annotations retain explicit attribution. Other excerpts remain reading leads.

| Jurisdiction | Held documents | Verified PDFs | Dated documents with passages | Evidence entries |
| --- | ---: | ---: | ---: | ---: |
| AR | 6 | 3 | 1 | 2 |
| AZ | 3 | 2 | 1 | 9 |
| CA | 38 | 4 | 3 | 15 |
| CO | 3 | 3 | 1 | 3 |
| CT | 3 | 2 | 1 | 9 |
| DC | 32 | 2 | 2 | 7 |
| DE | 2 | 1 | 1 | 3 |
| FERC | 127 | 125 | 98 | 1883 |
| FL | 14 | 7 | 6 | 15 |
| ID | 5 | 2 | 2 | 3 |
| IL | 15 | 8 | 3 | 13 |
| IN | 4 | 3 | 3 | 5 |
| KS | 3 | 2 | 2 | 2 |
| KY | 4 | 3 | 2 | 7 |
| LA | 4 | 4 | 1 | 3 |
| MD | 3 | 2 | 2 | 2 |
| MN | 6 | 2 | 1 | 3 |
| MO | 7 | 7 | 1 | 9 |
| MS | 2 | 2 | 1 | 4 |
| MT | 3 | 1 | 1 | 1 |
| ND | 4 | 4 | 3 | 4 |
| NE | 3 | 2 | 1 | 3 |
| NJ | 8 | 5 | 4 | 39 |
| NM | 1 | 1 | 1 | 4 |
| NY | 13 | 5 | 2 | 32 |
| OR | 6 | 3 | 3 | 8 |
| PA | 30 | 4 | 4 | 41 |
| RI | 3 | 2 | 2 | 6 |
| SC | 13 | 9 | 8 | 10 |
| SD | 4 | 3 | 1 | 7 |
| TN | 6 | 2 | 1 | 3 |
| TX | 26 | 4 | 2 | 4 |
| UT | 3 | 2 | 1 | 3 |
| VA | 18 | 15 | 13 | 22 |
| WA | 11 | 3 | 1 | 2 |
| WI | 6 | 3 | 1 | 1 |

Selected source checks replaced citation-list footnotes and rejected biographies/exhibit inventories. One Illinois witness biography mentioning rate design was removed after a spot audit. Legal numbered testimony is manually reviewed and retains its original line numbers. Source/type receipts correct the held SWEPCO link to March 6, 2026 supplemental testimony and the Rhode Island letter to August 30, 2024; the Dickens caption supplies only December 2021, so it stays undated. A printed date does not prove public availability.

Idaho's 2025 PCA staff recommendation stays distinct from the commission's approval and its verification/forecast conditions; the 2022 approval includes its maintenance-review conditions. Kansas's 2022 party agreement does not become an adopted outcome; the 2025 settlement approval has its own commission quotation. The seven additional cached public PDFs and later Idaho/Kansas checks have caption/hash receipts in `data/sources/preflight-source-verification-20261128.json`, `preflight-expansion-20261128.json` and `preflight-id-ks-verification-20261128.json`. Kansas live rechecks timed out; its held cached copies remain separately verified. MI returned 403, OH returned non-PDF content, and Nevada's notice date is image-only. Failures and resume points are recorded in the ingest log/manifest; no canonical seed, processed report or public explorer data was changed.

**421 unit/integration tests passed, with 10 optional-cache skips; 68 private browser checks passed.** Browser cases cover every admitted jurisdiction, twelve held FERC form contexts, five whole public documents (VA/SC/NY/ID/KS), exact draft/source text, edits/export/reload, no external draft requests or storage, 375×812/dark mode and delayed import/export races. Long-draft controls render one page, preserve supplied labels and combine topic/status filters. The 100-question cap and unsearched limited-text pages stay visible. All 252 public PDFs / 2,187 evidence entries passed hash/page verification, including 19 caption-date receipts and two form-context receipts.

A real non-Git archive run saved a mode-0600 packet; an 868-page held PDF was rejected without an output file. Receipt: `data/sources/private-preflight-portability-20261128.json`. Malformed/deep JSON, FIFOs, encrypted/oversized PDFs and failed exports have negative checks. Rebuild migration validates the exact previous payload hash before additive schema defaults and current passage rules; ordinary reviews never use migration validation. The source snapshot cannot silently lose a verified PDF.

The repeatable public replay completed **52 runs over 50 distinct input PDFs**, covering all 36 catalog jurisdictions and twelve held FERC form contexts. Twenty-two runs produced no question; six reached the question cap. These are privacy/citation/chronology contract checks, not human relevance ratings. Full public PDFs reached 439 pages; per-case timings are retained in the receipt and vary with concurrent load. The public-only receipt contains no draft text or reviewer notes: `data/sources/preflight-case-evaluation-20261128.json`.

The declared PyMuPDF **1.26.5** was installed into an isolated temporary test folder after the advisory check. The existing runtime/environment was left intact. Both **1.26.4 and 1.26.5** passed the 421 unit/integration tests, 68 private browser checks, and verification of all 252 PDFs / 2,187 evidence entries. The catalog records the extractor actually used to generate it. Cross-version byte-identical extraction is not asserted. Desktop/light and 375px/dark screenshots were inspected locally using synthetic text; those sessions were cleared and no image was published.

## Rebuild and extractor comparison

An independent catalog rebuild with the same cached bytes, receipts, date and PyMuPDF 1.26.4 produced a byte-identical file. Receipt: `data/sources/preflight-rebuild-verification-20261128.json`. Each public replay now records its actual input extractor plus draft-page and question fingerprints.

All 52 public replay contracts passed with both PDF extractor versions. All 52 question fingerprints match; draft-page fingerprints match for 51 runs. The difference is confined to repeated “fi” fragments on physical pages 360–363 of the 387-page Kentucky LG&E order. Both versions flag those four pages as limited text and exclude them from matching. The comparison records the official source URL and physical page numbers. Receipt: `data/sources/preflight-extractor-comparison-20261128.json`. This observed consistency does not establish cross-version identity for untested documents.

## Navigation and privacy checkpoint

**75 private browser checks passed on both tested PDF extractor versions.** The final seven checks add sticky navigation, deep plain-text jumps, returning to a question hidden by filters, disabled browser text helpers, and leaving/returning through browser history. Draft/question navigation writes no private identifiers into URLs. A 100-question mobile review can reach its draft and export controls directly; the exact highlighted passage and Back control remain visible. Unit/integration coverage remains **421 passed / 10 optional-cache skips**. The other Claude worktree, canonical corpus files and public explorer remain untouched.

## Near-limit local review

A synthetic 39,000-paragraph Form 1 text input contained 7,866,888 bytes, near the 8-million-character limit. The actual CLI produced an 8,178,440-byte packet in 23.5 seconds. At 375×812 in dark mode, the viewer validated and rendered it in 23.5 seconds, preserved exact draft/source text and reviewer edits, then explicitly exported a mode-0600 packet in 23.3 seconds. All requests stayed on loopback, browser storage stayed empty, and clearing removed the review. The 100-question cap disclosed 194,900 omitted matches. Temporary inputs and packets were removed. These are observed timings under concurrent load, not performance guarantees. Receipt and reproducible synthetic recipe: `data/sources/private-preflight-large-flow-20261128.json`.

The final desktop/light and mobile/dark screenshots were inspected locally after the navigation changes; highlighted text and Back remained visible without horizontal overflow. No screenshot was published.

## Review and remaining work

The final 79-check browser suite passed on both PyMuPDF 1.26.4 and 1.26.5. Nine whole public documents cover VA, SC, NY, ID, KS, CA, PA and FERC, including a California decision with no eligible historical match and a 52-page FERC Form 1 audit. FERC fixture lookup handles accession filenames, so that case runs instead of silently skipping. Scope/self-source checks, exact draft navigation, edits, export permissions, loopback-only requests and empty browser storage are checked in the actual flow. Application code and the source snapshot are unchanged by this final test expansion.

All four earlier automated review findings are fixed and their threads resolved. A fresh [review of the application commit](https://github.com/pranava0x0/FERCforms/pull/21#issuecomment-7249592369), `f294064`, reported no major issues. No GitHub CI checks are configured; the local verification results above are separate from that review.

Next, measure question relevance and reviewer time with a human pilot. Further state expansion needs usable official source evidence: MI/OH access failures and Nevada's image-only date are recorded above. GA's held inventory includes an HTTP reference URL; WV's held fuel orders also use HTTP URLs. They were not admitted by weakening the catalog's HTTPS guard. Maine's held FAQs and Oklahoma's navigation/complaint pages do not establish utility-case evidence. Shared SWEPCO/Rhode Island metadata corrections remain for reconciliation with the concurrent corpus work.

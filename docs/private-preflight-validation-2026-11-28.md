# Private filing preflight validation

The CLI and local viewer were exercised using synthetic drafts and already-public documents. No private filing was used, committed or sent to a remote reviewer. Work is isolated in `vibe/private-filing-preflight`; the concurrent Claude worktree is untouched.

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

The [vibe-coding-security index](https://pranava0x0.github.io/vibe-coding-security/llms-ctx.txt) was refreshed and checked against the packages used here. No applicable listed package advisory was found; no runtime dependency was added. The bounded credential-pattern scan covered eight new feature/test files and found no matches. Receipt: `data/sources/private-preflight-security-20261128.json`. This is not a comprehensive vulnerability audit.

## FERC form-context checkpoint

Scope quotations on physical page 1 establish Ohio Power's Forms 1/3-Q and NET Mexico's Form 549D. The private catalog corrects their legacy `3`/`549` tags through `data/preflight_form_contexts.json`, without rewriting shared report records. The superseded annual Form 549 mention on NET Mexico page 16 is not its audit scope. Both correction receipts are hash/page checked and visible beside selected evidence.

All twelve held contexts were exercised through the real CLI and browser: 1, 2, 3-Q, 6, 6-Q, 60, 65, 552, 549D, 501-G, 580 and 714. **404 unit/integration tests and 31 private browser checks passed.** The FERC official file-list link is labeled as a file list; the cached public PDF link carries the actual cited page.

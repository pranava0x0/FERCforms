# FERC audit refresh — November 28, 2026

Four completed audits issued after the previous May 7, 2026 coverage endpoint were verified and added. The FERC collection increases from 123 to 127 reports, with 15 new noncompliance findings, one explicitly separate Other Matter, and 73 recommendations.

| Utility | Docket | Issued | Accession | PDF pages | Findings | Other Matter | Recommendations |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| Houston Pipe Line Company LP | PA24-7 | 2026-07-21 | 20260721-3030 | 52 | 3 | 1 | 16 |
| Atlantic City Electric Company | FA25-4 | 2026-08-06 | 20260806-3006 | 38 | 5 | 0 | 22 |
| Niagara Mohawk Power Corporation | FA25-3 | 2026-09-18 | 20260918-3038 | 52 | 7 | 0 | 35 |
| Idaho Power Company | PA25-5 | 2026-09-24 | 20260924-3015 | 18 | 0 | 0 | 0 |

Each PDF was fetched from official eLibrary, checked for PDF magic and actual page count, and read on pages 1–3 before adding its identity to `data/listing.json`. The figures in this table match the cover letters. Idaho Power explicitly states it has no findings or recommendations; its zero is intentional. Houston is a gas audit of intrastate transportation/storage and Form 549D; the other three are electric audits. Search-hit `libraries` metadata incorrectly labeled the two financial electric audits as Gas, so PDF content controlled classification.

Source links: [Houston](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20260721-3030), [Atlantic City](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20260806-3006), [Niagara Mohawk](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20260918-3038), [Idaho Power](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20260924-3015).

## Discovery coverage and limits

The [official audit index](https://www.ferc.gov/audits), read November 28, was last updated August 13, 2026. Its FY2026 section lists Houston and Atlantic City alongside the three previously held January–May audits. Niagara Mohawk and Idaho Power postdate that index update and were found through official eLibrary.

The initial docket-prefix search returned only ten relevance-ranked hits for some prefixes. It also missed Houston because its description says **approving ... Final Audit Report**, rather than **issuing audit report**. Neither a first page nor one exact description phrase establishes completeness.

The official eLibrary SPA JavaScript supplied the actual request fields: `resultsPerPage:100`, one-based `curPage`, and `dateSearches:[{dateType:"issued_date",startDate:"2026/05/08",endDate:"2026/11/28"}]`. The earlier `page`, `fromDate`, and `toDate` fields were not the UI's contract.

```sh
.venv/bin/python -m pipeline.discover --since 2026-05-07 --until 2026-11-28 --out data/sources/ferc-discovery-20261128.json
```

The date-bounded `audit` search read **742 of 742 unique results over eight pages**, identifying the four candidates above. Candidate detection requires an FA/PA docket, an issuance, an in-range issue date, and completed-report wording; commencement and draft notices are excluded. Every candidate still requires PDF verification. The command fails on repeated pages, changing/inconsistent totals, or an exhausted page budget. This is complete for the recorded query and checked against the official index; it does not claim exhaustive historical discovery or coverage of differently indexed documents.

## Download and parsing corrections

Atlantic City's combined `DownloadPDF` request returned HTTP 524 despite a file under 1 MB. The official SPA's `GetFileListFromP8` → `DownloadP8File` route returned the existing public PDF successfully. `pipeline.fetch` now tries that route only when the accession contains **exactly one public PDF**, checks its bytes against the listed size, and otherwise preserves combined generation. It never omits attachments or downloads a nonpublic file through this shortcut. Rate limiting and backoff apply to the additional route. The failed attempt and resolution are recorded in `data/ingest_log.jsonl`.

The new audits exposed format differences that are now regression-tested:

- The recommendation introduction may start **DAA’s recommendations**, rather than **Audit staff’s recommendations**.
- Niagara's recommendation heading **Accounting for Prepayments** corresponds to its finding **Zero Emission Credits and Renewable Energy Certificates**. That explicit source alias preserves the quoted title; acronym suffixes such as AFUDC/ADIT are handled without rewriting quotes.
- A short horizontal footnote rule marks notes that otherwise interrupt a finding continued onto the next page. The executive-summary reading view respects that geometric boundary while `text.json` retains the complete document, including footnotes.
- Section-header letters and the **Other Matter** recommendation divider are excluded from the preceding quotation.
- Form **549D** keeps its letter suffix and identifies intrastate gas reporting.

An independent PyMuPDF reading-view check matched all **89** new summary/recommendation quotations produced by the pdfplumber path, with **zero unmatched quotes**. The new reports' finding, Other Matter, and recommendation counts match their own cover letters. Only the four new IDs were extracted and structured; existing report content was not bulk reprocessed.

## Reproducibility investigation and agent review

Repeated extraction of Cleco and Kern River was stable in this environment; the historical nondeterminism claim was not reproduced. Cleco's actual failure was a wrapped year, **2018.**, misread as numbered item 2018 and allowed to override a complete 12-item TOC. Kern River has five noncompliance findings plus one Other Matter; counting those as six findings created a misleading comparison. Executive-summary sequence/count validation and append-only CLI defaults address these failure paths. These checks do not establish that every historical curated report can be regenerated byte-for-byte across library versions.

**Cleco's separate targeted correction was promoted after review.** The original one-finding record had merged many bulleted findings into one quotation. The repaired parser accepts the bounded bulleted executive summary only when it matches the report's stated count. The [source PDF](https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20190927-3042) states **12 findings and 59 recommendations** on page 1; all 12 source titles and all **71** summary/recommendation quotation fields were independently checked against a PyMuPDF reading of the PDF, with zero unmatched quotations. The recommendation index's shortened **Accounting Misclassifications** heading is explicitly linked to the source finding **Other Accounting Misclassifications**, preventing five recommendations from attaching to the preceding plant topic. The original source spelling **Labilities** is retained verbatim. Only Cleco's existing snapshot expectation changes, deliberately, from 1 to 12; it has no Other Matter. This correction adds 11 findings and 59 recommendations to the corpus separately from the four new reports above. Its prior merged quotation's dollar annotation is regenerated against the corrected findings.

The bounded agent workflow was useful because discovery, live source verification, parsing, and an independent source comparison depended on each other. The first three-candidate result required a second source path: the official index surfaced Houston, then proper pagination verified the query's full result set. The lesson is encoded in `pipeline.discover` and tests rather than left as a manual reminder. Independent review also caught malformed file-list handling, impossible pagination totals, and missing native-route backoff; regression tests cover each. Agent token and tool-use totals were unavailable in the tool results, so no cost-per-document estimate is asserted.

# Large-load terms: source record and refresh

[Open the timeline](large-load.html). Initial capture December 1, 2026; expanded December 9, 2026.

The timeline contains 24 reviewed entries from eleven documents across Virginia and South Carolina. Each entry preserves a source quotation, physical PDF page, speaker, statement role and SHA256. Terms are curated reading aids, not extracted audit findings. The timeline does not claim complete docket coverage, establish current tariffs, or convert an absence of annotations into an absence of policy.

## What the sources support

- **Dominion Virginia, PUR-2025-00058:** the November 25, 2025 order specifies GS-5 eligibility, contract and exit provisions, collateral and minimum-demand charges. The scheduled January 1, 2027 date is shown separately from the order date. Eligibility and exemptions remain attached to the entries. The collateral excerpt is partial; read the full page for annual release and interest provisions. [Order, PDF pp. 23–27](https://www.scc.virginia.gov/docketsearch/DOCS/89g601!.PDF#page=23).
- **APCo, PUR-2025-00057:** the July 25, 2025 staff report quotes a proposed collateral formula. The June 1, 2026 final order recites the examiner's recommendations on pp. 6–8 and adopts them on p. 9. The timeline keeps those roles separate and explicitly links the adoption paragraph. The earlier formula is not automatically promoted into a final term. An exact tariff effective date is not annotated. [Final order](https://www.scc.virginia.gov/docketsearch/DOCS/8chs01%21.PDF#page=6), [staff report](https://www.scc.virginia.gov/docketsearch/DOCS/86xf01%21.PDF#page=15).
- **Dominion Virginia, PUR-2026-00056 and PUR-2026-00131:** the Rider T1 order approves a cost-allocation method; the later notice describes a proposed direct-connect collateral offset. The notice is not treated as approval. [Rider T1 order](https://www.scc.virginia.gov/docketsearch/DOCS/8dt001%21.PDF#page=6), [notice](https://www.scc.virginia.gov/docketsearch/DOCS/8fy601%21.PDF#page=3).
- **Duke Energy Progress and Duke Energy Carolinas, South Carolina:** Orders 2025-757 and 2025-769 approve large-load stipulations calling for a generic proceeding. This is not evidence that particular collateral amounts or contract durations were adopted. Order 2026-362 sets a workshop/comments schedule, a procedural action. [DEP order, pp. 141 and 189](https://dms.psc.sc.gov/Attachments/Order/57f7c237-b3d5-49ed-8535-ea2fdbee50d5#page=141), [DEC order, pp. 128 and 131](https://dms.psc.sc.gov/Attachments/Order/571f82c7-9482-4d1f-99d4-d29efb7ffb50#page=128), [scheduling order](https://dms.psc.sc.gov/Attachments/Order/341c10d7-d3f1-45b1-b494-91a718f21ebf).

The date cutoff excludes later documents and their outcomes. It does not reconstruct which files this library possessed on a historical date. “Scheduled date reached” means only that the quoted date precedes the cutoff; it does not establish that no intervening amendment occurred. Extracted text can retain PDF/OCR artifacts and superscript footnote numbers; the PDF remains the source of record.

## Deterministic inputs and validation

- `data/seeds/sc_psc_large_load.json`: three caption-verified, metadata-only SC documents. Their processed records and site data travel together.
- `data/case_annotations.json` and `data/case_document_receipts.json`: shared source readings and byte/page receipts. The case brief also benefits from the added annotations.
- `data/large_load_terms.json`: entry titles, category tags and references to those annotations. Adoption and effective-date bases must refer to the same dated document. A party request cannot acquire an outcome merely because it appears in a final order.
- `pipeline/large_load.py`: validates links, dates and roles; emits `docs/data/large_load.json`. Cached PDFs are quotation-verified whenever present; strict verification requires every pilot receipt's cached PDF.

```sh
python -m pipeline.large_load --verify
python -m pipeline.large_load --live
python -m pipeline.build
pytest tests/test_large_load.py tests/test_caseprep.py tests/test_discover_state_portals.py tests/test_palette.py
pytest tests/e2e/test_large_load.py
```

`--live` re-fetches the eight cited source documents once, checks the pinned hashes and writes `data/sources/large-load-verification.json` incrementally. Requests are rate-limited, capped at 45 MB per source and bounded by timeouts. Changed bytes fail validation; they do not replace source evidence or publication. Failures append to `data/ingest_log.jsonl`. Review changed documents before updating receipts or quotes.

## Discover later documents without redoing research

The existing `pipeline.discover_state_portals` now supports **VA exact PUR case numbers** and **SC docket-detail pages, Orders attachments only**. VA uses the publicly exposed DocketSearch API to resolve the case's actual matter number and returned filenames; sensitive versions are excluded unless explicitly public/redacted. SC reads actual attachment URLs from the Orders table, not a guessed filename or a compliance filing that merely mentions an order number. Discovery caches PDFs and saves pages 1–3 for review. It deduplicates against all committed seeds and never publishes a candidate automatically.

Run these bounded checks periodically (for example, monthly or before preparing a case). No scheduled job was installed.

```sh
python -m pipeline.discover_state_portals discover --state VA --target PUR-2026-00131 --match 'Order' --limit 5 --output data/sources/va-large-load-watch-next.json
python -m pipeline.discover_state_portals discover --state SC --target https://dms.psc.sc.gov/Web/Dockets/Detail/119719 --match 'Order' --limit 10 --output data/sources/sc-large-load-watch-next.json
python -m pipeline.discover_state_portals discover --state SC --target https://dms.psc.sc.gov/Web/Dockets/Detail/119377 --match 'Stipulation|Large Load|Line Extension' --limit 5 --output data/sources/sc-dep-watch-next.json
python -m pipeline.discover_state_portals discover --state SC --target https://dms.psc.sc.gov/Web/Dockets/Detail/119395 --match 'Stipulation|Large Load|Line Extension' --limit 5 --output data/sources/sc-dec-watch-next.json
```

On December 1 the targeted VA notice/final-order check found the already-held notice and no new matching candidate. The SC generic docket's Orders list contained procedural/intervention/admission orders; the selected scheduling order is now held. This is a bounded discovery result, not a declaration that the entire regulatory question has been resolved or all filings reviewed. SC Order 2026-172 was fetched and caption-read but not added: its general line-extension modifications require separate applicability review. Its discovery receipt remains available; do not rediscover it from scratch.

Review pages 1–3, docket, utility, date and operative passages before adding a source. Set the candidate's `reviewed_metadata` to the validated `SourceSeed` serialization; then use the existing ingestion gate:

```sh
python -m pipeline.discover_state_portals ingest --seed data/seeds/sc_psc_large_load.json --receipt data/sources/sc-large-load-dep-20261201.json data/sources/sc-large-load-dec-20261201.json data/sources/sc-large-load-generic-20261201.json
```

For a new source, add its receipt and reviewed annotations, link terms explicitly, run validation/build/tests and commit the seed, forced-added processed report and baked data together. Do not run a blanket restructure.

## Next data gaps

Review SC's workshop follow-through and any substantive orders in 2026-138-E. Track the disposition of Virginia's proposed direct-connect policy. Obtain revised tariff sheets if the next question is what is currently effective. Do not combine minimum demand percentages across utilities without matching billing components, applicability, exemptions and contract periods.

## Verification record

431 Python tests passed with 10 optional-cache skips. Nine timeline browser checks cover role/adoption separation, cutoff and future-date behavior, filtered export with provenance, empty/error states, source escaping, CSV formula protection, 375/768/1280 layouts, theme and entry permalinks. The broader browser regression run exposed one stale hardcoded cutoff in the existing case-brief export test; it was corrected to assert the selected date and re-run. Fresh official downloads matched all eight source hashes. Manual Chrome review exercised filters and checked the rendered view.

December 4 source revalidation: all eight PDFs matched their held SHA-256 values. The first Appalachian Power final-order request timed out; the second complete run succeeded. The transient failure and recovery remain in the ingest log; quoted evidence and capture dates were not restamped.

December 4 review corrections: the CSV now retains each citation’s `source_captured_at` alongside its hash and page link; it is distinct from issuance and the selected cutoff. Export tests match those fields to the original annotations. Mobile permalink offsets follow the measured header height at 375/768/1280px.


## December 9, 2026: underlying Virginia proposal

The timeline now holds 23 entries from ten documents. Two new metadata-only
records in PUR-2026-00131 add the August 25 docket-establishment order and Dominion’s
October 29 application with proposed Exhibit 1 policy sheets. Ten reviewed annotations
support seven timeline entries. No automatic legal findings extraction was used.
The application’s date is its filing date, verified on the cover and transmittal.

The proposed CIAC calculation, collateral forms, fourteen-year revenue credit,
shared-facility allocation, true-up and prospective CLOA scope appear on physical
PDF pages 25–27. Red underlining and the literal `This Filing Effective XX-XX-XX.`
were visually checked. Each proposal remains a request with no adopted outcome or
scheduled effective date. The proposal’s scope and exceptions travel with the
relevant entries and CSV exports. This historical filing does not establish BAAJA
applicability, a site’s actual incremental cost, posted security or a current tariff.

Repeat discovery with the existing VA API collector:

```sh
python -m pipeline.discover_state_portals discover --state VA --target PUR-2026-00131 --match 'Application|Order' --limit 3 --output data/sources/va-large-load-watch-next.json
```

The reviewed seed is `data/seeds/va_scc_large_load_expansion.json`; the original
receipt is `data/sources/va-large-load-watch-20261209.json`. Both new PDFs matched
independent fresh downloads. The existing `pipeline.large_load --live` will include
all ten documents on subsequent revalidation.

Five previously held Virginia PDFs also matched fresh downloads on December 9.
South Carolina’s three pinned PDFs and generic-docket discovery timed out. Those
checks remain access-unverified for this run; previous verified bytes and quotations
are retained. Details and resume points are in the ingest logs and
`data/sources/large-load-verification.json`. No fallback mirror or access bypass was
used. Recheck the named official SC sources when service is available; do not infer
that no later orders exist.

December 9 follow-through: a November 30 status filing adds a reported-position
entry about continued coordination toward potential wholesale agreements. Two
separate Rider T1 records add a stamped tariff and numeric forecast allocation
workpapers to the case brief. Staff acknowledgment remains distinct from commission
approval; neither record establishes adoption of the direct-connect proposal.
[Source chain, reproducible numeric table and remaining data needs](rider-t1-followthrough.md).

## December 19, 2026: term grid

“Compare terms across utilities” counts held entries per utility and term, with the newest document date and that entry's original statement role. It follows the date cutoff and role filters, and selecting a cell applies that utility and term to the timeline. A dash means no held entry, not that no term exists. The grid adds no new evidence; `termMatrix` in `docs/js/large-load.mjs` derives it from `large_load.json`.

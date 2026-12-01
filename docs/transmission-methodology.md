# Transmission spending and completed lines

Built December 1, 2026. Open [the interactive view](transmission.html).

This is a public-source reconstruction of the question in the supplied Ryan Wiser image, not a reproduction of its underlying data. No values are read from the screenshot. The exact Yes Energy voltage breakdown and complete 2025-dollar spending series remain unavailable in this repository.

## Sources and measures

**Line miles:** 16 December [FERC Energy Infrastructure Updates](https://www.ferc.gov/staff-reports-and-papers), 2010–2025. The manifest in `data/transmission/sources.json` contains document URLs observed in the official index and embedded PDF viewers. The scripts download only approved government hosts. Each PDF's report-year heading, cumulative-column labels, voltage rows and total are checked. The selected column is the annual cumulative column, never the monthly value, projected construction, or a sum of monthly YTD values.

Every report also publishes the preceding year's cumulative values. We retain 31 observations and select the **highest reporting year available for each observation year**: 2010–2024 use the next December report's prior-year column; 2025 uses its own current-year column. This incorporates revisions present in the held reports, not all revisions ever published. A newer monthly report outside these December snapshots could revise the values again. Original observations and PDF receipts remain in JSON. Inspecting a year shows the change between held snapshots.

Published labels vary: some reports have `500`, others `≥500`, and 2010 additionally reports `765`. The chart groups those source rows into `≥500 kV`; the original `source_bands` remain available. The `≤230 kV` category is preserved exactly and cannot be subdivided into the image's 69, 115–161 and 230 kV bands. Source coverage is not equivalent to a comprehensive census of every completed line. Early PDFs explicitly exclude unconfirmed projects. Miles do not measure transfer capacity.

**Numeric plant additions (default):** FERC’s [Form 1 Electric Plant in Service dataset 44](https://data.ferc.gov/ferc-form-no.-1-annual-report-of-major-electric-utilities/form-1-electric-plant-in-service/) was updated November 24, 2026. Its public export supplies **18,670 facts, 2,638 filings and 2,444 latest utility-year records**, covering **2011–2025**. The measure is transmission **plant additions**, in nominal USD, not cash capital expenditure or the screenshot’s harmonized inflation-adjusted series. Footnotes are omitted by the publisher. The utility population changes; these totals are not a fixed-panel census or a project-cost estimate. No 2010 numeric value is present.

The script filters exact element suffix `TransmissionPlantAdditions`, preserves source account names, and verifies Form 1 / Q4 / annual duration / USD / no dimensions / matching fiscal and report years. It retains all returned filings, then selects the latest accepted **whole filing** for each CID/year. An omitted revised account is never backfilled from an older filing. Tied latest timestamps and duplicate facts fail. Fifteen nil facts remain null. Six selected utility-years lack totals and are excluded from aggregation with counts shown. Negative corrections and cents are retained using Decimal arithmetic. These are the latest *matching filings in this dataset*; a revision with no matching transmission facts would not appear in the filtered export.

The selected 2025 records report **$35,596,312,732 from 190 utilities**. The sum of available components differs by **$26,460**: Indianapolis Power & Light has a $26,461 difference, alongside three one-dollar differences. Each is disclosed by CID/filing; reported totals are never repaired. Component reporter counts distinguish absent values from confirmed zeros. These are account categories, not classifications of new lines versus rebuilds.

**Deterministic access:** `pipeline.transmission_accounts` uses the public page’s own export request, with the project User-Agent and ordinary Origin/Referer headers. No key, browser cookie transfer or login is used. CSV exports terminated prematurely and large JSON grid requests returned HTTP 400; the public XLSX export works. The script reads its plain-value XML with the standard library, rejects changed headers, formulas and unsupported string layouts, bounds downloads/decompression, checks exported row count against the JSON grid, and compares sampled numeric values/timestamps across formats. Metadata must remain unchanged during capture. XLSX ZIP timestamps vary, so live replay compares normalized facts rather than requiring identical container bytes; each capture still gets a SHA-256 receipt.

```bash
python -m pipeline.transmission_accounts refresh          # cached replay / initial fetch
python -m pipeline.transmission_accounts validate         # offline integrity
python -m pipeline.transmission_accounts validate --live  # fresh source comparison; no publication
python -m pipeline.transmission_accounts refresh --force  # accept a reviewed source update
python -m pipeline.build
```

Canonical filings live in `data/transmission/plant_additions.json`; raw exports are cached under `data/raw/transmission/accounts/`. Both chart series remain independently labeled and selectable. Annual CSV includes both measures; `transmission_accounts.csv` carries utility, filing, account, exact nominal amount, footnote indicator and source link.

**Alternate, approximate capital additions:** EIA's [November 18, 2024 analysis](https://www.eia.gov/todayinenergy/detail.php?id=63724), specifically its linked [capital additions SVG](https://www.eia.gov/todayinenergy/images/2024.11.18/chart2.svg). It derives from FERC financial reports accessed via Ventyx Velocity Suite, for major utilities. No linked raw numeric table was found during this bounded search.

`parse_spending` extracts the vector path for transmission, validates the chart's labels, axis coordinates and 21 annual points (2003–2023), and maps its vertical coordinates to billions of **2023 US dollars**. The view uses 2010–2023. Calibration is $0 at y=904.5 and $60B at y=183.5: `(904.5 − y) × 60 / 721`, rounded to $0.1B. The 2023 result agrees with EIA's published $27.7B. These values are **approximate chart digitizations**, not exact reported financial observations; the approximation flag travels with JSON and CSV. Do not attach formal measurement precision to the displayed decimal. Changed chart geometry or labels fail the parser. 2024–2025 is missing from this EIA series, never interpolated or zero-filled. The separate numeric FERC series supplies those years in nominal dollars.

The two series have different populations and measurement scopes. Capital additions include more than new lines. Do not divide the series to infer construction cost per mile, treat chart co-movement as causation, or describe this as confirming the screenshot's doubling/halving claim.

## Source discrepancy retained

The May 2024 revision of the December 2023 report prints current-year voltage rows of 196.4, 55.5 and 0.0 miles (sum 251.9), but a total of 251.4. PDF page 6 was visually checked. We preserve both rather than repair the government source. This exact observed discrepancy is the sole explicit exception to the reconciliation tolerance (0.21 miles for independently rounded rows). All other larger differences fail validation. The currently selected 2023 observation comes from the **December 2024 report**, which revises 2023 to 319.7 miles. The discrepant older observation remains in the JSON archive.

## Repeatable commands

Use the existing project Python environment; no new packages are needed.

```bash
# First run fetches missing sources; subsequent runs replay cached bytes.
python -m pipeline.transmission refresh

# Schema, coverage, latest-observation selection, source and arithmetic checks.
python -m pipeline.transmission validate

# Re-fetch all pinned URLs and compare values AND hashes; no publication changes.
# A changed source exits nonzero and requires inspecting the source revision.
python -m pipeline.transmission validate --live

# Deliberately accept a newly fetched, successfully parsed source snapshot.
python -m pipeline.transmission refresh --force
python -m pipeline.build
pytest -q

# Discover annual links from a saved official-index HTML page.
python -m pipeline.transmission discover --snapshot /path/to/ferc-index.html
```

`refresh` writes the canonical series atomically only after **all** sources pass. A per-source failure is logged in `data/transmission/ingest_log.jsonl`; successful downloads are checkpointed in the cache, so reruns do not repeat them. Cache bytes are SHA-256 addressed under ignored `data/raw/transmission/`, with identity receipts. Old source bytes survive an online refresh. HTTP requests use the project's informative User-Agent, a two-second delay, bounded retries for 429/server errors, a 15 MB download limit and government-only redirect validation. Failed/changed sources do not silently replace published output.

For routine monitoring, run `validate --live` monthly and inspect any changed source. For new December reports, capture the official index in a real browser and run `discover`. The index returned scripted HTTP 403 in this session; no challenge-solving code is included. Discovery writes candidates, not publication records. Resolve any media-page PDF through the official page, add the observed PDF URL to `sources.json`, and run refresh/tests. The parser must pass before a new year ships. Automated discovery of newly published years therefore still needs a browser snapshot when FERC blocks scripts; pinned PDF refreshes are unattended.

After `pipeline.build`, review `data/transmission/series.json`, `docs/data/transmission.json` and `docs/data/transmission.csv` together. The audit corpus remains unchanged. The normal build refreshes date metadata and the `llms.txt` index.

## What else to build from the held documents

The pipeline recomputes the following coverage inventory from **page-cited excerpts**, rather than descriptor tags. The view exposes these ideas and their counts. Counts reflect overlapping keyword matches, not a completeness claim or independent events. The full corpus currently contains 490 documents; the transmission reading panel has 35 excerpts in 24 documents.

| Priority and proposed view | Evidence already held | Smallest useful build | Data still needed |
|---|---|---|---|
| 1. Large-load cost allocation timeline | 31 cited passages in 21 documents match large load, cost allocation, collateral or minimum demand | Extend the VA/SC case brief to compare requested and adopted collateral, minimum-demand and allocation terms by utility and date | Reviewed final-order attribution for every compared term; amendments and implementation tariffs |
| 2. Asset-base and construction-accounting ledger | 26 passages in 19 documents match capitalization, construction work, plant in service or AFUDC; the wider corpus also has 133 cited dollar mentions | Read each amount with account, period, document role and original quote; compare only like-for-like entries | Typed amount roles and overlap controls; Form 1 account additions/retirements and work-order detail for a numeric bridge |
| 3. Reliability spending to implementation timeline | 49 passages in 25 documents match reliability, outages, storms or resilience | Follow recommendation → utility response → implementation evidence for one utility | Matching follow-up audits, official SAIDI/SAIFI definitions and reporting periods; separate major-event-day treatment |
| 4. Fuel-cost recovery and true-up tracker | 36 passages in 31 documents match fuel costs/factors, hedging or purchased power | Timeline of requested, allowed and reconciled fuel-cost terms, with source pages | Final orders, effective dates, billing determinants and matching true-up periods before estimating bill impacts |

The first idea has the shortest path because an existing case-brief workflow already separates positions and adopted outcomes. The others are proposals, not shipped analyses. Their coverage inventories and reading leads are shipped.

### To reproduce the supplied chart exactly

Obtain a public government-hosted release of the underlying Yes Energy/LBNL analysis, or an authorized data export with documented reuse rights. Need project identity, completion year, voltage, route versus circuit miles, new line versus rebuild status and revision vintage; and the matching Form 1 spending population, accounting mapping and inflation deflator through 2025. Do not scrape a restricted commercial product or synthesize missing bands. A future official numeric release should replace the EIA approximation with a source-specific parser and regression fixtures.

The newer [Berkeley Lab price-trends page](https://emp.lbl.gov/retail-electricity-price-trends-and-drivers) and its July 2026 workbook were checked. Its total-IOU CapEx series is **not transmission-only** and was not substituted. EIA-411 planned transmission additions are also not interchangeable with completed miles. These seams should not be re-investigated without new evidence.

## Verification on December 1, 2026

- Full Python suite: **401 passed, 10 optional-cache skips**. Includes 24 transmission tests covering five PDF layouts, current/prior annual columns, revision selection, SVG calibration, cache corruption, failure preservation and baked-output/citation parity.
- Browser suite: all **113 existing checks** passed. The six new transmission checks passed after correcting a test/documentation transcription of the revised 2023 total (319.7). The parser and displayed data already matched the PDF. New checks cover 375/1280px, light/dark themes, filters and URL restoration, missing spending, source navigation, CSV export, evidence search/pagination and failed data loading.
- All **17 official sources re-fetched**; source hashes and parsed values matched the canonical series. Cached replay and normal site build succeeded. Initial parser-layout failures are retained with recovery entries in the ingest log.
- The 2023 discrepancy and December 2024 prior-year table were checked visually; the local page was used in Chrome in both themes. Existing 490 report records stayed unchanged; other baked diffs are build-date metadata and the new index link.

Numeric-data follow-up verification: 416 unit tests passed (10 optional-cache skips); six updated transmission browser checks passed; fresh export replay matched all normalized facts. No new dependencies.

## Follow-up #1 delivered

[Who pays for large loads?](large-load.html) is a VA/SC chronology of 16 reviewed entries from eight documents. Three missing SC orders were added. Proposals, recommendations, agreements, commission determinations and procedural directions retain separate labels; adoption and scheduled-start evidence are linked explicitly. See [refresh and coverage method](large-load-methodology.md).

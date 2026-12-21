# Transmission spending and completed lines

Built December 1, 2026; numeric API methodology updated December 4, 2026. Open [the interactive view](transmission.html).

This is a public-source reconstruction of the question in the supplied Ryan Wiser image, not a reproduction of its underlying data. No values are read from the screenshot. The exact Yes Energy voltage breakdown and complete 2025-dollar spending series remain unavailable in this repository.

## Sources and measures

**Line miles:** 16 December [FERC Energy Infrastructure Updates](https://www.ferc.gov/staff-reports-and-papers), 2010–2025. The manifest in `data/transmission/sources.json` contains document URLs observed in the official index and embedded PDF viewers. The scripts download only approved government hosts. Each PDF's report-year heading, cumulative-column labels, voltage rows and total are checked. The selected column is the annual cumulative column, never the monthly value, projected construction, or a sum of monthly YTD values.

Every report also publishes the preceding year's cumulative values. We retain 31 observations and select the **highest reporting year available for each observation year**: 2010–2024 use the next December report's prior-year column; 2025 uses its own current-year column. This incorporates revisions present in the held reports, not all revisions ever published. A newer monthly report outside these December snapshots could revise the values again. Original observations and PDF receipts remain in JSON. Inspecting a year shows the change between held snapshots.

Published labels vary: some reports have `500`, others `≥500`, and 2010 additionally reports `765`. The chart groups those source rows into `≥500 kV`; the original `source_bands` remain available. The `≤230 kV` category is preserved exactly and cannot be subdivided into the image's 69, 115–161 and 230 kV bands. Source coverage is not equivalent to a comprehensive census of every completed line. Early PDFs explicitly exclude unconfirmed projects. Miles do not measure transfer capacity.

**Numeric plant additions (default):** FERC’s [Form 1 Electric Plant in Service dataset 44](https://data.ferc.gov/ferc-form-no.-1-annual-report-of-major-electric-utilities/form-1-electric-plant-in-service/) was updated December 4, 2026. Its public export supplies **18,670 facts, 2,638 filings and 2,444 latest utility-year records**, covering **2011–2025**. The measure is transmission **plant additions**, in nominal USD, not cash capital expenditure or the screenshot’s harmonized inflation-adjusted series. Footnotes are omitted by the publisher. The utility population changes; these totals are not a fixed-panel census or a project-cost estimate. No 2010 numeric value is present.

The script filters exact element suffix `TransmissionPlantAdditions`, preserves source account names, and verifies Form 1 / Q4 / annual duration / USD / no dimensions / matching fiscal and report years. It retains all returned filings, then selects the latest accepted **whole filing** for each CID/year. An omitted revised account is never backfilled from an older filing. Tied latest timestamps and duplicate facts fail. Fifteen nil facts remain null. Six selected utility-years lack totals and are excluded from aggregation with counts shown. Negative corrections and cents are retained using Decimal arithmetic. These are the latest *matching filings in this dataset*; a revision with no matching transmission facts would not appear in the filtered export.

The selected 2025 records report **$35,596,312,732 from 190 utilities**. The sum of available components differs by **$26,460**: Indianapolis Power & Light has a $26,461 difference, alongside three one-dollar differences. Each is disclosed by CID/filing; reported totals are never repaired. Component reporter counts distinguish absent values from confirmed zeros. These are account categories, not classifications of new lines versus rebuilds.

**Deterministic access:** `pipeline.transmission_accounts` uses the public page’s own export request, with the project User-Agent and ordinary Origin/Referer headers. No key, browser cookie transfer or login is used. CSV exports terminated prematurely and large JSON grid requests returned HTTP 400; the public XLSX export works. The script reads its plain-value XML with the standard library, rejects changed headers, formulas and unsupported string layouts, bounds downloads/decompression, checks exported row count against the JSON grid, and initially compares sampled values/timestamps across formats. The separate `pipeline.transmission_verify` run compares **every fact and all 26 columns** against paginated JSON responses, with a unique year/CID/filing/account sort, duplicate/missing-identity checks, source-vintage checks before and after, and resumable per-page SHA-256 receipts. The build rejects a verification report whose snapshot digest, export hash, vintage, fact count or annual aggregates differ from the canonical data. Metadata must remain unchanged during capture. Across the 18,670 rows, 104 original-value strings differ only in decimal formatting (for example `6530296` versus `6530296.00`). Numeric fields compare as exact Decimals, timestamps as UTC instants, and Properties objects independent of key order; no monetary tolerance or rounding is used. XLSX ZIP timestamps vary, so live replay compares normalized facts rather than requiring identical container bytes; each capture still gets a SHA-256 receipt.

```bash
python -m pipeline.transmission_accounts refresh          # cached replay / initial fetch
python -m pipeline.transmission_accounts validate         # offline integrity
python -m pipeline.transmission_accounts validate --live  # fresh source comparison; no publication
python -m pipeline.transmission_accounts refresh --force  # accept a reviewed source update
python -m pipeline.transmission_verify                   # all JSON facts; resumes cached pages
python -m pipeline.transmission_eia refresh --force       # numeric annual + quarterly API values
python -m pipeline.build
```

Canonical filings live in `data/transmission/plant_additions.json`; raw exports are cached under `data/raw/transmission/accounts/`. `form1_validation.json` records the complete comparison and every annual reconciliation. Validation covers all held **transmission-addition facts in dataset 44**, not every schedule in Form 1. A newer filing with no matching facts is still outside the query's visibility. FERC's [historical conversion guidance](https://www.ferc.gov/filing-forms/eforms-refresh) and the energy-storage account changes effective in 2025 are comparability caveats, not evidence that missing accounts mean zero investment.

**Inflation adjustment from numeric EIA API values:** the alternate line uses the same Form 1 population and totals, multiplied by `GDPDIUS(2023) / GDPDIUS(year)`. GDPDIUS is EIA STEO's GDP implicit price deflator, in “Index, 2017 = 100” units. The [EIA API](https://api.eia.gov/v2/steo/) returns numeric values; the canonical snapshot contains 15 annual observations (2011–2025) and 60 quarterly observations. Every annual value is checked against the mean of its four quarters. Units, series ID, contiguous periods, count, positivity and response hashes must pass. The 2023 index is 122.452. Dollar calculations use Decimal and CSV values are derived from the underlying numeric observations. This is a broad economy-wide price adjustment, not a transmission construction-cost index. STEO history may be revised; capture dates and hashes identify the vintage.

This is **our GDP-deflated calculation, not EIA's published transmission-spending series**. EIA's [November 18, 2024 article](https://www.eia.gov/todayinenergy/detail.php?id=63724) attributes that series to FERC financial reports accessed via Ventyx Velocity Suite. The article's HTML has no linked numeric table; EIA's electricity API catalog does not expose that transmission-investment series. The article's stated 2023 $27.7B therefore does not validate our differently selected $27.126B aggregate. No replacement values are inferred from its graph.

The old SVG digitizations are retired in `data/transmission/eia_chart_archive.json` for provenance and excluded from the active manifest, refresh, site JSON and CSV. Nominal and real-dollar options both cover 2011–2025; 2010 remains missing. `transmission_accounts.csv` retains exact nominal account amounts. The annual CSV names its derived real-dollar field `form1_additions_billion_2023_usd` and includes the deflator endpoint and formula.

```bash
python -m pipeline.transmission_eia validate         # offline numeric checks
python -m pipeline.transmission_eia validate --live  # detect revised API values
python -m pipeline.transmission_eia refresh --force  # accept and inspect a new numeric vintage
python -m pipeline.transmission_verify --force      # re-download every JSON page
```

Use a locally configured `EIA_API_KEY`, or the documented public DEMO_KEY fallback. Receipts exclude keys and the API's echoed request block. No API call is made in the browser. See [REFRESH.md](../REFRESH.md) for the bounded playbook. Capital additions include more than new lines: do not divide national additions by these completion miles to infer construction cost per mile or treat co-movement as causation.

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

The pipeline recomputes the following coverage inventory from **page-cited excerpts**, rather than descriptor tags. The view exposes these ideas and their counts. Counts reflect overlapping keyword matches, not a completeness claim or independent events. Coverage counts below describe the December 1 checkpoint; the view recomputes them from the current published corpus on every build.

| Priority and proposed view | Evidence already held | Smallest useful build | Data still needed |
|---|---|---|---|
| 1. Large-load cost allocation timeline | 31 cited passages in 21 documents match large load, cost allocation, collateral or minimum demand | Extend the VA/SC case brief to compare requested and adopted collateral, minimum-demand and allocation terms by utility and date | Reviewed final-order attribution for every compared term; amendments and implementation tariffs |
| 2. Asset-base and construction-accounting ledger | 26 passages in 19 documents match capitalization, construction work, plant in service or AFUDC; the wider corpus also has 133 cited dollar mentions | Read each amount with account, period, document role and original quote; compare only like-for-like entries | Typed amount roles and overlap controls; Form 1 account additions/retirements and work-order detail for a numeric bridge |
| 3. Reliability spending to implementation timeline | 49 passages in 25 documents match reliability, outages, storms or resilience | Follow recommendation → utility response → implementation evidence for one utility | Matching follow-up audits, official SAIDI/SAIFI definitions and reporting periods; separate major-event-day treatment |
| 4. Fuel-cost recovery and true-up tracker | 36 passages in 31 documents match fuel costs/factors, hedging or purchased power | Timeline of requested, allowed and reconciled fuel-cost terms, with source pages | Final orders, effective dates, billing determinants and matching true-up periods before estimating bill impacts |

The first idea has the shortest path because an existing case-brief workflow already separates positions and adopted outcomes. The others are proposals, not shipped analyses. Their coverage inventories and reading leads are shipped.

### To reproduce the supplied chart exactly

Obtain a public government-hosted release of the underlying Yes Energy/LBNL analysis, or an authorized data export with documented reuse rights. Need project identity, completion year, voltage, route versus circuit miles, new line versus rebuild status and revision vintage; and the matching Form 1 spending population, accounting mapping and inflation deflator through 2025. Do not scrape a restricted commercial product or synthesize missing bands. A future official numeric release could supply a separately labeled source-specific series; the current view has already retired chart digitization.

The newer [Berkeley Lab price-trends page](https://emp.lbl.gov/retail-electricity-price-trends-and-drivers) and its July 2026 workbook were checked. Its total-IOU CapEx series is **not transmission-only** and was not substituted. EIA-411 planned transmission additions are also not interchangeable with completed miles. These seams should not be re-investigated without new evidence.

## Verification on December 1, 2026

- Full Python suite: **401 passed, 10 optional-cache skips**. Includes 24 transmission tests covering five PDF layouts, current/prior annual columns, revision selection, SVG calibration, cache corruption, failure preservation and baked-output/citation parity.
- Browser suite: all **113 existing checks** passed. The six new transmission checks passed after correcting a test/documentation transcription of the revised 2023 total (319.7). The parser and displayed data already matched the PDF. New checks cover 375/1280px, light/dark themes, filters and URL restoration, missing spending, source navigation, CSV export, evidence search/pagination and failed data loading.
- All **17 official sources re-fetched**; source hashes and parsed values matched the canonical series. Cached replay and normal site build succeeded. Initial parser-layout failures are retained with recovery entries in the ingest log.
- The 2023 discrepancy and December 2024 prior-year table were checked visually; the local page was used in Chrome in both themes. Existing 490 report records stayed unchanged; other baked diffs are build-date metadata and the new index link.

Numeric-data follow-up verification: 416 unit tests passed (10 optional-cache skips); six updated transmission browser checks passed; fresh export replay matched all normalized facts. No new dependencies.

## Follow-up #1 delivered

[Who pays for large loads?](large-load.html) is a VA/SC chronology of 16 reviewed entries from eight documents. Three missing SC orders were added. Proposals, recommendations, agreements, commission determinations and procedural directions retain separate labels; adoption and scheduled-start evidence are linked explicitly. See [refresh and coverage method](large-load-methodology.md).

## Numeric API verification on December 4, 2026

All **18,670 held facts, 2,638 filings and 26 source columns** agree with the official JSON API after exact type normalization. The unique four-column sort removed the observed pagination ambiguity; all **187 pages** have receipts. Fifteen nil facts, six missing selected totals, 194 older matching filings and source reconciliation gaps remain explicit. No financial observations changed in the new export. EIA's **15 annual values** reconcile with **60 quarters**, and a fresh second API request matched the saved values. All 16 mileage PDFs and eight large-load PDFs also matched held hashes.

Before integrating current main: **445 unit checks passed**, ten optional-cache checks skipped, and **15 transmission/large-load browser checks passed**. The full integrated suite and independent PR review are recorded in the pull request.

## Account trends and utility drilldowns (December 8, 2026)

The [account explorer](transmission-accounts.html) uses the same validated Form 1
snapshot. Annual shares pair an account and a reported total within the same
selected filing. A utility missing either is excluded from that account's aggregate;
the displayed denominator is the sum of totals for those exact respondents. Different
accounts may have different populations, so their shares must not be added.
Zero values remain zero, absent observations remain null, negative additions remain
negative, and a nonpositive denominator has no displayed share. Values above 100%
are not capped. A utility drilldown retains available facts even when its total is
missing; it shows the filing ID, acceptance timestamp, footnote flag and total less
available component amounts. A zero difference does not prove complete reporting.
The utility selector uses the latest held company name for each CID, while CSV and
deferred JSON retain each filing's reported name.

The overview is generated separately from utility detail, fetched only when needed.
Its SHA-256 binds the detail to the same snapshot. Stale asynchronous responses
cannot replace a later selection; failures clear the old values and remain visible.
This is an accounting view, not a fixed panel, project ledger or construction-cost
estimate. [BAAJA tool assessment](baaja-tool-assessment.md) identifies the additional
project, tariff and engineering evidence needed for statutory questions.

## Utility rankings and side-by-side comparison (December 19, 2026)

The account explorer now ranks utilities for one account and year, and compares up to three utilities across 2011–2025. Both views reuse the deferred `transmission_utilities.json` (its SHA-256 is still checked) and load only on request or from a shared link (`?rank=YEAR`, `?compare=CID,CID`). Only filings with a value for the account are ranked; the caption states how many filings in that year lack it. Missing values stay dashes, negative values are kept, and share is of the utility's own reported total. A ranking is a size ordering, not a finding, a cost per customer or a project count. The ranking CSV keeps exact reported dollars. Pure helpers live in `docs/js/account-rankings.mjs`; checks are in `tests/test_tool_views.py` and `tests/e2e/test_tool_views_browser.py`.

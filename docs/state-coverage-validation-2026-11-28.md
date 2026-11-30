# Added states and shorter paths to reports

Four official public orders add Massachusetts and Vermont to the private review catalog. It now covers selected records in 36 states, DC and twelve held FERC audit form contexts: 443 documents, 256 verified PDFs and 2,197 cited passages. All 439 previous catalog records and 2,187 passages are unchanged. The public explorer holds 494 documents; its 490 previous report objects are unchanged and its audit findings remain at 872.

## New source readings

| Source | What was checked |
| --- | --- |
| [Massachusetts electric-sector modernization order](https://www.mass.gov/doc/final-esmp-order-82924/download#page=1) | August 29, 2024; three separate proceedings, 24-10/24-11/24-12. The [future rate-recovery review](https://www.mass.gov/doc/final-esmp-order-82924/download#page=20) does not approve the future rate changes. The [equity framework approval](https://www.mass.gov/doc/final-esmp-order-82924/download#page=19) includes modifications and coordination requirements. |
| [Massachusetts efficiency-plan order](https://www.mass.gov/doc/2025-2027-three-year-energy-efficiency-plans-order/download#page=12) | February 28, 2025; gas and electric program administrators, 24-140 through 24-149. Approval includes modifications, directives and a budget reduction. |
| [Vermont 20-0097-INV](https://publicservice.vermont.gov/sites/dps/files/documents/Biennial%20Update%20of%20the%20Net-Metering%20Program.pdf#page=1) | Entered November 12, 2020. The Department's [recommended adjustments](https://publicservice.vermont.gov/sites/dps/files/documents/Biennial%20Update%20of%20the%20Net-Metering%20Program.pdf#page=12) remain a recommendation; the Commission's [decision](https://publicservice.vermont.gov/sites/dps/files/documents/Biennial%20Update%20of%20the%20Net-Metering%20Program.pdf#page=2) is separately annotated. |
| [Vermont 22-0334-INV](https://publicservice.vermont.gov/sites/dps/files/documents/Renewable_Energy/Net_Metering/22-0334-INV%20-%202022.06.17%20-%20Final%20Order%20Setting%20Adjustors.pdf#page=1) | Entered June 17, 2022. [Stowe Electric's cost-shift comment](https://publicservice.vermont.gov/sites/dps/files/documents/Renewable_Energy/Net_Metering/22-0334-INV%20-%202022.06.17%20-%20Final%20Order%20Setting%20Adjustors.pdf#page=40) is a reported position; the [ordered blended residential rate](https://publicservice.vermont.gov/sites/dps/files/documents/Renewable_Energy/Net_Metering/22-0334-INV%20-%202022.06.17%20-%20Final%20Order%20Setting%20Adjustors.pdf#page=48) is a commission determination. |

All four are metadata-only legal orders, not new audit findings. Seven new reviewed passages bring position/outcome annotations to 51. Cover dates, attribution, physical pages and source hashes were checked. Vermont covers were also inspected visually because native text extraction stores the entered date out of order. [Source receipt](../data/sources/state-coverage-20261128.json).

## Real cases and citations

The real CLI passed 55 public-document/form replays using PyMuPDF 1.26.4, across 53 distinct public PDFs. A second run with pinned PyMuPDF 1.26.5 passed the three new eligible inputs and two California cases. All five paired runs have identical extracted-draft and question fingerprints. All 52 earlier case replays also retain identical draft and question fingerprints. The Massachusetts 2025 input produced 18 questions and Vermont 2022 produced two. Vermont 2020 produced none because no earlier eligible source was held; this is not an all-clear.

The 507-page Massachusetts modernization order is valid historical evidence but exceeds the 500-page private input limit. A direct CLI check rejected it before extracting text and saved no packet. All 256 cached source PDFs and 2,197 admitted passages, including attribution and date citations, passed pinned-extractor verification. Replays check exact draft offsets, source identities, cutoff dates, form scope and identical-source exclusion. They use public PDFs, remove temporary packets and retain only public QA metadata. [Replays](../data/sources/preflight-more-cases-20261128.json), [paired extractor checks](../data/sources/preflight-parser-limit-20261128.json).

## Navigation and performance

Reports now follow search and collection selection. Optional summaries, charts, coverage and help sit in one closed disclosure. The first report moved from 1.04-2.04 screens down to 0.45-0.67 across five collections and four viewports (375x812, 768x1024, 1280x800 and 1440x900). All five collection buttons are visible on phone and tablet, so changing collection takes one tap and no sideways swipe. Report details and official sources each take one activation; a source works even if detail data is unavailable. FERC links lead to its official file list.

Case brief and private review each expose an explorer return, including a sticky action during long private reviews. Return requests carry no draft, notes or referrer; history cannot restore a private review.

The final 494-record check retains ten first-party resource entries, one index fetch and zero full-corpus downloads. The index is 43,922 bytes gzip versus 33,085 before direct sources and expansion. Local content-ready timings were 34-40 ms; these are DOM measurements, not production latency or LCP. No library, font or analytics dependency was added. [Before/after measurements](navigation-uat-2026-11-28.json). Screenshots stay in the ignored local UAT folder.

## Parser limit found during testing

The 114-page Southern California Edison decision intermittently stopped under both extractors. A safe exit diagnostic reproduced the 30-second CPU ceiling; the failing CLI run took 31.696 seconds and saved no packet. The CPU allowance is now 40 seconds inside the existing 45-second wall-clock deadline. Input, page, text, memory and export limits remain. A simulated CPU-limit exit checks cleanup; failed parses are not retried automatically. The pinned before/after receipts preserve the failure and corrected result.

## Remaining limits

These are selected documents and reading leads, not complete dockets, legal applicability determinations or compliance verdicts. Human relevance and time saved remain unmeasured. Browser tests simulate viewports; physical devices, Safari, Firefox and production network conditions were not tested. Two New Hampshire URLs returned 403 and remain unseeded; Hawaii attachments found on non-government hosts were not ingested. The other Claude worktree was left untouched.

## Test results

The full unit/data suite passed 424 checks with 10 optional-cache skips under both PyMuPDF 1.26.4 and the pinned 1.26.5. The private browser suite passed 97 checks with no skips, including the three new eligible public inputs at all four viewports, edit/export preservation, immutable citations, no remote requests, empty storage and history clearing. Source actions passed touch tests on phone/tablet, Enter activation on desktop, and mouse activation on a wider desktop; private return paths also passed touch checks. The final public-layout suite passed 175 checks, giving 272 browser checks in total, with no browser skips. Palette checks passed all 42 cases.

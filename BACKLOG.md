# Backlog

Ideas, features, enhancements. Each item: brief description + priority (**low / med / high**). Reprioritize periodically; demote stale "high" items rather than letting them rot.

---

## FERC audit coverage — filed 2026-12-29

- [ ] **Recover the missing recommendations** (61 audits, about 1,140 recommendations). Where the PDFs are cached or eLibrary downloads work: `ids=$(python -m pipeline.ferc_counts --ids)`, then `pipeline.extract` and `pipeline.structure` with `--ids $ids --overwrite`. Review each diff, since a new extraction replaces the reviewed repairs, then run `pipeline.ferc_counts` again. Start with formula-rate audits that hold none: Duke Energy Progress FA23-6 (62), SDG&E FA19-3 (55), Dayton FA21-4 (43), SWEPCo FA24-2 (37).
- [ ] **Add the 16 completed audits not held** (`python -m pipeline.ferc_counts` lists them). Nearly all are fiscal 2015. PPL FA12-12, Ameren Illinois FA13-1, Duquesne FA13-3 and Union Electric FA13-2 ended in refunds to wholesale customers. Read Northern Indiana Public Service FA25-5 first; it is the newest.
- [ ] Re-extract Enterprise FA14-1 (2 of 10 findings held) and Duke PA14-2 (0 of 8).
- [ ] Follow contested audits past the report. ComEd FA21-5 settled in part (approved April 4, 2025). Dominion Energy Transmission FA15-16 is held as the 2020 Commission order; the audit report itself was issued November 8, 2017.
- [ ] Include FERC's yearly-report wording (shown on Dayton FA21-4) in search, `findings.csv` and `llms-full.txt`.
- [ ] Show the "19+" explanation in the list view without a hover, and cover the count notes with a browser test.
- [ ] Check Explorer FA16-5 findings 12 and 13 against the PDF. Their summaries mixed table labels with FERC's explanations and are now empty.
- [ ] Read the changed audit cards and the About page at 375, 768 and desktop widths.

## Implemented 2026-12-19 — audit failure patterns in the preflight checker

User asked to find common reasons utilities fail audits and improve the checker. `pipeline.failure_patterns` counts 689 noncompliance findings in 114 held FERC audit reports ([results](docs/audit-failure-patterns.md)). Accounting misclassification (212 findings) and form reporting (166) lead. Audit staff asked for written policies and procedures in 53% of findings and staff training in 40%. Every preflight topic now has its own question built from those recurring checks, and each question card shows plain eligible audit-finding counts for its topic.

- ~~[high] Add checker topics for income taxes/ADIT, regulatory assets and liabilities, merger costs and asset retirement obligations.~~ Done 2026-12-21: checker-only rules in `pipeline.preflight_catalog.PREFLIGHT_ONLY_RULES`, catalog rebuilt and verified against all 256 source PDFs (restored from the shared PDF cache).
- **[med] Human pilot of the new questions.** Measure whether reviewers find the pattern-specific questions faster to act on than the old generic ones.

## Implemented 2026-12-19 — expand the transmission and large-load tools

User asked for new ideas and to expand the existing tools. Built from data the site already holds (no new sources): utility rankings by account and year, a three-utility comparison in the account explorer, and a utility × term grid in the large-load timeline. Shared links, CSV for rankings, deferred loading and honest-gap wording are kept. See [transmission methods](docs/transmission-methodology.md) and [large-load methods](docs/large-load-methodology.md).

New ideas filed, not built (need curator decisions or new sources):

| Priority | Idea | Gate |
| --- | --- | --- |
| Med | One page per utility linking its audits, rate cases and transmission filings | Curator-reviewed name/CID crosswalk; no fuzzy joins in public views |
| Med | Recommendation follow-through tracker | Official later orders or compliance filings tied to a specific recommendation; no inferred implementation |
| Low | New FERC audit watch | Browser-captured index refresh only; no access-challenge bypass |
| Low | Account mix per utility (stacked shares by year) | Same paired-denominator rules as the explorer |

## Implemented 2026-12-09 — follow-through evidence

Continue the official-source expansion: inspect VA direct-connect and Rider T1
dockets for final orders/compliance filings; retry the SC generic docket and held
sources; check official BAAJA implementation sources. Prefer existing API collectors
and bounded manifests. Add only caption-verified material with explicit proposed,
procedural or adopted roles. If implementation documents are not available, retain
the gap and improve repeatable discovery rather than infer an effective tariff.
Review, test and merge the resulting sources and tools.

Selected expansion after source inspection: ingest the stamped Rider T1 letter,
its compliance workpapers, and November 30 coordination status filing. Reproduce
only the seven-class allocation table on physical workpaper page 10 with a
format-specific, fail-closed numeric parser and rounding-aware checks. This is a
forecast revenue-requirement table, not plant additions, actual project cost or a
data-center allocation. Staff receipt is not relabeled as commission approval;
anticipated agreements remain a party position. No broader tariff parser or bill
calculator is included.

Completed: three source records, three exact annotations, one reported-position
entry and a seven-class numeric reproduction with source/format/arithmetic gates.
All three added PDFs and eight timeline VA PDFs matched fresh downloads. Three SC
PDFs and the docket lookup remain inaccessible. [Results and refresh commands](docs/rider-t1-followthrough.md).

New bounded ideas from the workpapers:

| Priority | Tool | Next evidence / acceptance gate |
| --- | --- | --- |
| Medium | Total A4 → base transmission → incremental Rider T1 rate bridge | Validate physical pp. 15–16 or obtain official machine-readable workpapers; retain kW/kWh units and all tariff footnotes. Reproduce the bridge before offering bill arithmetic. |
| Medium | Forecast versus realized sales by customer class | Official observations for the same September–August period and a stable class crosswalk; no GS-4/commercial-to-data-center inference. |
| High | Retail/wholesale agreement source chain | Later final orders, effective compliance tariffs and executed FERC-filed agreements. The November 30 filing only anticipates potential agreements. |

## Implemented 2026-12-09 — sync, refresh and source expansion

Sync from main and revalidate held Form 1, EIA, mileage, BAAJA and large-load
sources. Prefer existing API/manifest collectors over ad hoc scraping. Preserve
reviewed snapshots on drift; capture fresh numeric vintages only after exact
comparison and full API checks. Expand the VA direct-connect pilot with the
underlying application/policy exhibits and clearly attributed proposed terms,
subject to caption/hash/page verification. Check SC/BAAJA follow-through and log
bounded discovery outcomes. This targets the cost-allocation evidence gap rather
than broad unrelated state ingestion. Regenerate, test, independently review and
merge the complete source/output changes.

Completed source work: fresh dataset-44 export and full JSON-API comparison of
18,670 facts; unchanged EIA annual/quarterly values, 16 mileage PDFs and three
BAAJA sources. Added two Virginia records, ten annotations and seven timeline
entries. Three SC PDF checks and the docket lookup remain access-unverified after
timeouts; preserve held evidence and retry those endpoints. Next evidence needs:
final VA orders/compliance tariffs, project costs/security and later official
BAAJA implementation sources. [Refresh results and resume points](docs/source-refresh-2026-12-09.md).

## Implemented 2026-12-08 — accounts, source expansion and BAAJA

User requested all three follow-ups and an assessment of tools for BAAJA provisions.
Chosen scope: a separate account explorer with a small annual overview and deferred
utility detail; matched account/total denominators, missing values and negative
additions remain explicit. Extending the existing disclosure would hide utility
trends; a project ledger needs project-level records we do not yet hold.
Expand sources with the official enrolled BAAJA text and signing evidence; pin
bytes, physical-page excerpts and refresh checks. Assess provision-specific tools
against held evidence and specify missing datasets and acceptance gates. No legal
compliance score or inference that an old state tariff satisfies the new Act.
The account explorer is implemented with 234 utility drilldowns. Official BAAJA enrolled text, signing notice and a separately labeled proposed technical bill are captured with deterministic refresh/validation. Unit/data and browser checks plus independent PR review gate merge. See [validation](docs/transmission-accounts-validation-2026-12-08.md).

## BAAJA tool queue — filed 2026-12-08

[Source-checked assessment](docs/baaja-tool-assessment.md) holds 20 excerpts from three
official sources, with exact locators, hashes and refresh scripts. These are proposed
tools, not determinations about any utility. Do not merge the introduced technical
bill into the enrolled law; track later actions and implementing rules separately.

| Priority | Tool | Next bounded data work |
| --- | --- | --- |
| High | Data-center cost-allocation evidence checklist (§2107) | One VA/SC utility: effective tariff, approved arrangement and amendments, site interconnection date, incremental cost study, exit recovery, security and credits. Apply the prospective/existing-arrangement distinction before matching evidence. |
| High | Local-transmission referral evidence packet (§2104) | One utility's project alternatives, planning processes, asserted customer harm and state resolution efforts; official FERC referral procedure. Annual account growth does not prove harm. |
| High | Community question builder (§2117) | Extend cited cost-allocation questions; acquire official local energy/water/cooling/jobs/tax/incentive records and DOE toolkit when released. Label independent work and unknowns. |
| Medium | EIA computational-load coverage monitor (§2114) | Pin revised EIA-861 form/instructions and released schema, then validate observations and a reviewed EIA-ID/FERC-CID crosswalk. No assumed numeric endpoint or industrial-load proxy. |
| Medium | Grid-enhancing alternatives workbook (§2109) | Official project costs/benefits, engineering feasibility, alternatives and implementing methodology. Reproduce a source calculation before comparison. |
| Medium | Grid-data request ledger (§2111) | Covered study, authorized provider/representative, request/response/extension dates, data inventory and confidentiality terms. Keep protected inputs outside the public corpus. |

A shared implementation-event tracker is a later extension: discover official
rule/order notices and retain publication/effective dates and version-specific triggers.
Neither a news announcement nor an elapsed deadline establishes implementation.

## Screenshot follow-ups — filed 2026-12-04

The Ryan Wiser screenshot asks where growing transmission investment goes as new line miles decline. These are bounded follow-ups; none establishes the screenshot's national claim from our current data.

| Priority / idea | Held evidence | Missing data and acceptance gate |
| --- | --- | --- |
| **Done Dec 8: account trends and utility drilldowns** | Dataset 44 already has transmission additions by account and utility, plus cited plant-accounting passages | [Account explorer](docs/transmission-accounts.html) shows annual matched-population shares and utility filings. Missing accounts, negative additions and reconciliation differences remain explicit; project classification still requires project evidence. |
| **High: comparable utility panel and revision explorer** | All 2,638 matching filings and accepted timestamps are retained | Obtain an official complete filing inventory to catch revised submissions with no matching facts. Show entrants/exits, a fixed respondent panel, and revision effects separately. Gate latest-filing claims on full-inventory reconciliation. |
| **High: replacement versus expansion project ledger** | Cited replacement, construction, capitalization and AFUDC passages | Acquire regulator-hosted project workpapers/rate-case exhibits with stable project IDs, spend periods, new/rebuild/reconductoring status and explicit adopted/proposed roles. Start with one utility; no national dollars-per-new-mile ratio. |
| **Medium: voltage mix and delivered capacity** | December FERC reports supply ≤230 / 345 / ≥500 kV completions and revisions | Need an official released project table with voltage, circuit versus route miles, completion dates and capacity. Do not split ≤230 kV by inference or substitute EIA-411 planned miles. Separate capacity upgrades without new route miles. |
| **Medium: inflation and construction-cost drivers** | Exact nominal additions plus EIA GDPDIUS annual/quarterly API values | Compare economy-wide inflation with an official transmission-relevant equipment/labor index and cited ROW/undergrounding/project-delay evidence. Disclose index scope and avoid attributing the residual to a single driver. |
| **Medium: storage/accounting comparability breaks** | Account names, filing vintages and 2025 absence of transmission storage facts | Capture the official 2025 accounting crosswalk and affected storage schedules. Distinguish reclassification from investment change; validate overlap before joining old/new accounts. |
| **Medium: spending to reliability outcomes** | Existing cited reliability recommendations and implementation leads | Pair one utility's projects with follow-up orders and official SAIDI/SAIFI data, preserving major-event-day definitions and reporting periods. Observational comparison only. |

Each new source gets a deterministic collector, pinned query or manifest, cached source bytes,
SHA-256 receipts, change detection and tests before it enters a published view. The existing
large-load allocation timeline is follow-up #1 and is already built; its next data gap is
amendments and implementation tariffs, not re-labeling adopted passages as current tariffs.

**Closed source seam:** EIA's 2024 transmission-spending article has no linked numeric table;
the electricity API catalog does not expose its Ventyx-derived series. Chart-derived estimates
are retired. The current real-dollar option uses numeric EIA GDPDIUS values to adjust our
Form 1 population and is labeled as our calculation. Revisit only if an official numeric
release or authorized export becomes available.

## Done 2026-12-01 — numeric transmission data and large-load timeline

Data checkpoint complete: official numeric data now cover 2011–2025 with 18,670 source facts and 2,444 selected utility-years. Both source series, account details and utility/account CSV are available. Verification: 416 unit tests (10 optional-cache skips), six browser checks, and live source replay passed.

Follow-up #1 complete: [large-load timeline](docs/large-load.html), 16 reviewed entries from eight documents; three SC orders ingested metadata-only. Filters, date cutoffs, linked adoption passages, scheduled-date context, source citations and evidence CSV are implemented. VA/SC discovery and pinned-source live validation are scripted; see [method and next bounded data gaps](docs/large-load-methodology.md). All eight source PDFs matched fresh downloads. 431 unit tests pass (10 optional-cache skips); the existing browser suite plus nine timeline checks cover the final behavior.

Completed user-authorized scope: replace the approximation gap with independently labeled numeric Form 1 transmission plant additions from official dataset 44, with filing/period/dimension checks and reproducible refresh. Then build the VA/SC large-load cost-allocation timeline from reviewed source terms, expanding missing official orders. Keep proposals, recommendations and decisions separate; a historical timeline is not a current tariff determination. Commit verified data and timeline as separate coherent items.

## Done 2026-12-01 — transmission spending and construction

Built a separate static transmission view: annual FERC completed line miles by published voltage band, EIA capital additions, source receipts and a document-evidence bridge. Preserve the source categories, dollar year and missing periods. At that checkpoint, EIA SVG values were approximate digitizations; these were retired from the active view on December 4 in favor of numeric API inputs. The screenshot's detailed Yes Energy series is not held. Use deterministic cached fetch/parse/validate commands; no new audit collection or changes to existing findings. The view retains 31 source observations, selects the latest held annual mileage for 2010–2025, and links 35 cited passages in 24 existing documents. See [methodology](docs/transmission-methodology.md) for scope, refresh commands and follow-on ideas.

**Validation:** 401 Python tests passed (10 optional-cache skips); 113 existing browser checks and six new view checks passed. All 17 pinned sources passed a fresh-download comparison.

**Next, in order:** large-load cost allocation timeline (21 documents), asset-base/accounting ledger (19), reliability implementation timeline (25), and fuel-cost recovery tracker (31). These are proposals with reproducible evidence inventories, not completed analyses. Final-order attribution, like-for-like amount roles and outcome metrics remain prerequisites. Exact Yes Energy bands and spending through 2025 require a suitable published dataset; do not substitute total-utility CapEx or planned line additions.

## Done 2026-12-03 — publication safety and three new states

User asked to continue the backlog and add documents. Backlog P0/P1 items: public stages publish only Git-indexed records and stop on anything else (`pipeline/publication.py`); generated `reports.json`/`findings.csv` must match the approved records exactly; form detection no longer reads a page number as “Form 32”. The generic FERC parser was confirmed to reproduce the curated FA25-3/FA25-4 recommendations; footnote bleed in two summaries remains (ISSUES.md).

Documents: **497 total; 48 jurisdictions.** Added first records for Iowa (IPL RPU-2023-0002 subsequent proceeding order, Aug 26, 2026), Alabama (Alabama Power Rate RSE refund order, Feb 5, 2019) and Hawaii (HECO 2008-0083 second interim decision, Feb 19, 2010), all metadata-only. Each was independently re-downloaded, hash-matched, caption-checked and live-verified. NC, NH and AK official hosts returned 403 to scripted clients; NV dockets need a browser session. Logged in `data/ingest_manifest.jsonl` with next targets.

2026-12-20: **607 documents.** +13 metadata-only documents, each PDF re-downloaded, hash-matched and caption/date-checked: eight Missouri PSC fuel adjustment clause (FAC) prudence-review records — the contested Evergy Report and Order in EO-2020-0262/0263 (May 4, 2022; the Commission found Evergy imprudent for not calling demand-response events and ordered $313,057 refunded), Commission orders approving Staff's reports for Ameren Missouri EO-2015-0060, EO-2016-0228, EO-2018-0067 and EO-2025-0236, Evergy Metro EO-2025-0073 and Evergy West EO-2025-0074, and Evergy West's fifth RESRAM prudence review (ER-2024-0189); five Indiana IURC fuel cost adjustment orders — Duke Energy Indiana 38707 FAC 140, 141 and 145 (rejects Sierra Club's proposed disallowance), NIPSCO 38706 FAC 142 and 144. Duke FAC 148 and NIPSCO FAC 150 were also found here but were already added on 2026-12-18 (second pass), so that version is kept. New Missouri seeds use `www.efis.psc.mo.gov`; the bare `efis.psc.mo.gov` host is not reachable from the current cloud environment. Not taken: Missouri Staff notices of the start of a prudence review (no result), the Staff twelfth-review cover pleading EO-2025-0074 (the report itself is incorporated by reference), a MEEIA prudence recommendation (EO-2025-0324, energy-efficiency program, off theme). Candidates for later: AES Indiana 38703 FAC 149/150 orders, NIPSCO FAC 147–149, Duke FAC 142–144/146, earlier Evergy and Liberty FAC prudence orders on EFIS, PSE Colstrip disallowance order (Dec 19, 2025).

2026-12-18 (second pass): **594 documents.** +10 metadata-only documents for the thinnest states and saved targets, each PDF downloaded, hash-checked and caption/date-checked (handwritten or stamped dates read from page images): Indiana IURC Duke Energy Indiana 38707 FAC 148 (June 30, 2026; authorizes recovery of $58,126,120 of under-collected fuel costs over six months), NIPSCO 38706 FAC 150 (Apr 29, 2026, approved on an interim basis subject to refund) and AES Indiana 38703 FAC 150 (Feb 25, 2026); New Mexico PRC PNM 22-00270-UT Final Order (Jan 3, 2024; found on the PRCe360 public guest portal, document 1227790, which serves files only through short-lived tokens, so the record is `fetch:false` and links the docket page) and PNM 25-00088-UT order approving two economic development projects (Mar 12, 2026); Nevada PUCN Modified Final Order in Nevada Power's 2020 rate case 20-06003 (Jan 28, 2021; image-only); Hawaii PUC Orders 31287 (May 31, 2013) and 35493 (May 31, 2018) approving the HECO Companies' decoupling RBA transmittals; Alabama PSC Spire Alabama Rate RSE renewal order (Dockets 18046/18328, Oct 25, 2018) and Alabama Power Rate ECR docket 18148 order dismissing Energy Alabama's intervention petition (Aug 30, 2024; filed as a reference, not a fuel-cost decision). Not added: Iowa — `efs.iowa.gov` now needs a registered account and `iuc.iowa.gov` press pages return 403; a scan of `iuc.iowa.gov/media/1500–2300` found no new rate orders. Not taken: NextEra/HEI merger order 33795 and NMGC acquisition order 24-00266-UT (change-of-control cases, off-theme). Candidates for later: Nevada Power DEAA orders (post-October 2023 documents are on `puc-onbase.nv.gov`; older ones follow `pucweb1.state.nv.us/PDF/AxImages/DOCKETS_2020_THRU_PRESENT/{YYYY-M}/{DocID}.pdf`), the PNM 22-00270-UT errata (1227836) and concurrence (1227887), Spire Alabama 2022 RSE review outcome.

2026-12-18: **584 documents.** +17 metadata-only documents, each PDF re-downloaded, hash-matched and caption/date-checked (stamped Oregon dates read from page images; the UE 246 stamp reads DEC 20 2012, not the 26th the OCR suggests): Oregon PUC Orders 10-478 (PGE UE 215), 12-493 (Pacific Power UE 246, which granted a PCAM with modification), 13-474 (Pacific Power UE 263), 18-466 (PGE 2017 power cost variance, UE 346) and 23-462 (PGE 2022 PCAM, UE 423); Wisconsin PSC Final Decisions MGE 3270-UR-123 and 3270-UR-124, WPS 6690-UR-127 and We Energies/Wisconsin Gas 5-UR-111; Idaho PUC Orders 36438 (Idaho Power IPC-E-24-07; the note quotes the January 21, 2025 errata that corrected its revenue figure), 36452 (Rocky Mountain Power PAC-E-24-04), 36889 (Intermountain Gas INT-G-25-02) and 36777 (Avista PCA AVU-E-25-07); Utah PSC 17-057-20 report and order (peak-hour contracts, $262,000-a-year disallowance; prudence review), Daymark's public executive summary of the 2024 EBA audit (25-035-01), and the August 12, 2025 order setting final Account 191 rates after a DPU audit; Arizona Decision 77270 adopting Staff's APS rate review report (E-01345A-19-0003). Not taken: DTE Gas U-21973 order (Sept 10, 2026) — served from `mi-psc.my.site.com`, outside the official-source allowlist; adding the MPSC e-docket host is a policy decision to record in ISSUES.md first. Also not taken: Nebraska NG-115.1 opening order (opens an audit, no result), Michigan PSCR proposal for decision (ALJ, not Commission). Candidates for later: Montana NorthWestern 2024.05.053 final order (no PDF link found), Hawaii rate-case decisions (DMS is JavaScript-only), New Mexico PNM 22-00270-UT final order, Utah 22-057-16 errata order (March 6, 2026).

2026-12-17: **567 documents.** +16 metadata-only documents: six Oklahoma Corporation Commission securitization audit reports under 74 O.S. § 9078 (Oklahoma Natural Gas 2024, OG&E 2025, PSO 2024 and 2025, Summit Utilities Oklahoma 2025 and 2026); four Tennessee PUC gas-cost (ACA) audit records (Chattanooga Gas 25-00070 order and staff report, Atmos 24-00063, Counce 24-00081); South Dakota rate orders Otter Tail EL18-021 (image-only scan, date and figures read from page images) and MidAmerican NG22-005; three Missouri PSC fuel adjustment clause prudence-review records (Ameren EO-2021-0060 and Evergy Missouri West EO-2023-0277 staff reports, Liberty EO-2024-0241 order), filed as state audits like the existing Ameren EO-2024-0053 report; and Mon Power/Potomac Edison's 22-0793-E-ENEC order of April 24, 2023 (an interim order on a plant-maintenance letter of intent, not the rate decision). Blocked to scripts (not bypassed): Ohio PUCO DIS document viewer (reCAPTCHA). Candidates for later: Ohio Duke AER-R rider audit 15-1854-EL-RDR and Duke gas-purchasing audit (need browser), Evergy EO-2023-0277 second public file, Indiana FAC 148/150.

2026-12-14: **551 documents.** +7 Indiana IURC orders: NIPSCO rate case 46120 (settlement approved, June 26, 2025), Duke Energy Indiana rate case 46038 (final order Jan 29, 2025, nunc pro tunc corrections Feb 3 and Apr 9, order on reconsideration Apr 16), AES Indiana rate case 46258 (settlement approved as modified, June 17, 2026) and NIPSCO fuel order 38706 FAC 146; +1 Oklahoma Corporation Commission letter forwarding the Oklahoma Natural Gas Winter Storm Uri securitization audit (PUD2025-000011, Sept 10, 2025). All metadata-only; each PDF re-downloaded, hash-matched and checked against its caption and certification date. Not reachable to scripts (not bypassed): Oklahoma OCC `DocView` order pages (cookie session), Kansas KCC Connect order pages (JavaScript; the sampled "Order Adopting Audit Report" was a telecom KUSF audit), the New Mexico PNM 22-00270-UT final order and Iowa MidAmerican RPU-2023-0001 order (no direct PDF found). Alabama and Michigan commission pages showed no order PDFs. Candidates for later: ONG's 2024-11-26 securitization audit report on the same OCC page; NIPSCO FAC 150 and Duke FAC 148; AES 46258 reconsideration order (Sept 2, 2026).

2026-12-11: **543 documents.** +5 Tennessee PUC Piedmont Natural Gas actual cost adjustment (ACA) audit records (Utilities Division audit report filing 25-00067; Commission orders adopting the audit reports in 24-00062, 23-00060, 22-00085, 19-00079), filed as prudence reviews; +3 South Dakota PUC rate-case settlement orders (Xcel EL22-017, Montana-Dakota EL23-020, NorthWestern NG24-005; dates read from the handwritten signature-page images) and +3 North Dakota PSC rate-case orders (Montana-Dakota PU-22-194 and PU-23-341, Northern States Power PU-23-367). All metadata-only, found by two Sonnet source-finder agents, each PDF re-downloaded, hash-matched and caption/date-checked. No SD or ND fuel, gas-cost or management audits were found; the ND per-docket search was not exhaustive. The `tpucdockets.tn.gov` root returned 403 to one client (not bypassed); docket pages and archive PDFs were reachable. Not taken: Chattanooga Gas 25-00070 and other TN ACA audits (Counce, Navitas, Atmos 16-00109), SD EL18-021 and NG22-005, ND PU-26-241 (pending).

2026-12-07 (second pass): **527 documents.** +4 Kentucky PSC documents (EKPC 2010 management audit; LG&E/Duke two-year FAC review orders; Kentucky Power 2025-00257 rate order); dates on the three orders read from image-only ENTERED stamps. Tennessee, South Dakota and North Dakota not yet searched. +4 Maryland PSC rate-case orders (Pepco 9702; Delmarva 9424, 9455; Columbia Gas 9664), same verification. Blocked or unreachable to scripts: Connecticut `dpuc.state.ct.us`, Maryland DMS case pages (403), Rhode Island `ripuc.ri.gov` dockets (403); Oklahoma `imaging.occ.ok.gov` URLs from search returned 404. Earlier in this pass: +13 metadata-only documents from four Sonnet source-finder agents, each PDF re-downloaded, hash-matched and caption/date-checked (Arizona dates read from the handwritten attestation page images): LA fuel adjustment clause audits (Cleco X/U-36644 report + order, Entergy Louisiana U-34109, SWEPCO U-35173); AZ TEP Decision 73912 and UNS Electric Decision 75697; DE Delmarva Orders 8011, 8465, 8397; NE Black Hills NG-119 Bates White audit + closing order and NG-124 settlement order; MT NorthWestern Order 7522h. Blocked to scripts (403 or JavaScript-only, not bypassed): Maine `maine.gov/mpuc`, Massachusetts `mass.gov` DPU, Vermont `puc.vermont.gov`/ePUC, Mississippi `mpus.ms.gov`, Colorado PUC pages, Nevada PUCN postbacks. Not taken: Colorado 21A-0192EG recommended decision R22-0279 (ALJ recommendation; the Commission's decision on exceptions was not found); Nebraska NG-119 Horne accounting-procedures report (3 pp, candidate). The Cleco audit report is a 65-page consultant fuel audit with an OCR text layer — a candidate for a validated findings parser.

2026-12-07: **506 documents.** +6 Rocky Mountain Power orders (Idaho ECAM PAC-E-24-05/25-04/25-05; Utah 24-035-04 review and settlement orders), each re-downloaded, hash-matched and caption-checked, metadata-only. Retried and still unavailable: HECO 2008-0083 final order, 2019-0085 management audit and ECRC D&O 40044 (`dms.puc.hawaii.gov` timed out; the new `hpuc.my.site.com` system is script-only inaccessible); IA INU-2026-0002 (JavaScript-only `efs.iowa.gov`, no document found); WY 20000-671-ER-24 (`dms.wyo.gov` needs interactive lookup; copies only on non-official hosts).

**Next (med):** browser-capture named NC/NH/AK/NV orders (`fetch:false`); IA INU-2026-0002, HECO 2008-0083 final order / 2019-0085 audit / ECRC D&O 40044 and WY 20000-671-ER-24 — all need browser capture.

## Done 2026-11-28 — state coverage, shorter paths and slim agent rules

User requested more verified state evidence and real-case preflight tests, a return route to the explorer, faster access to reports/sources on mobile/tablet/desktop, UAT/performance/stability measurements, and one short AGENTS.md with CLAUDE.md as its wrapper. [Plan](docs/state-coverage-ux-plan.md). Work is isolated from the other Claude session; open a new PR after verification. Four Massachusetts/Vermont orders and seven reviewed annotations are added; all earlier report/catalog entries are preserved. Reports and official sources are visible sooner, all five collections are reachable without a sideways swipe, and both tools return to the explorer. CLAUDE.md imports the shared 8.8 KB agent guide. A reproduced PDF CPU-limit failure is corrected within the existing wall-clock bound. [Validation](docs/state-coverage-validation-2026-11-28.md). Follow-up: expand curated source depth and measure relevance/time with a human reviewer.

## Done 2026-11-28 — private filing preflight

User requested a local-only filing review for VA, SC and FERC audit forms, then additional state/case testing and verified expansion over a three-hour run. [Implementation plan](docs/private-preflight-plan.md). Work is isolated from the concurrent Claude session. Build source-linked questions, explicit private exports and end-to-end privacy/citation checks; open and review a PR.

The CLI/viewer and explicit private exports are implemented in PR #21. Four automated review findings are fixed with browser regressions. Evidence expansion includes source-date/form receipts, a body-prose gate, and reviewed passages beyond VA/SC. [Validation](docs/private-preflight-validation-2026-11-28.md).

Final coverage: 34 states, DC and twelve held FERC form contexts; 439 held records, 252 verified PDFs and 2,187 evidence entries. Both tested PDF extractor versions pass 421 unit/integration and 79 browser checks, including nine whole public documents; 52 public-document/form replays passed their contracts. The independent rebuild is byte-identical; all 52 paired extractor replays retain the same question fingerprints. Long-filing page/topic controls, sticky navigation, deep-text jumps, page-exit privacy checks and input/export regressions are implemented. A near-limit 7.9 MB synthetic review passed the real CLI → browser → private export flow. A fresh review of the application commit found no major issues; PR #21 was merged at the user’s request. Follow-up: measure reviewer relevance/time; reconcile shared metadata corrections and assess the body-prose gate after concurrent corpus work. MI/OH access failures, Nevada's image-only date and remaining HTTPS/source gaps are recorded in validation; no guard was weakened to expand coverage.

## Done 2026-11-28 — VA / SC case-preparation brief and PR #19 integration

Implemented the static brief with 32 source-checked position/outcome annotations across 13 cases, a review-date cutoff, case-aware grouping, explicit coverage gaps and Markdown/CSV exports. The pilot holds 31 documents (VA 18, SC 13), with annotations in 21. [Implementation and validation](docs/case-preparation-validation-2026-11-28.md).

PR #19 retains its original source expansion and explorer work. The combined corpus has 490 documents, 872 noncompliance findings, 11 Other Matter records and 2,158 recommendations. Validation: 377 unit tests passed, 10 optional-cache skips; 113 browser checks passed. All 32 annotation/attribution pairs, 326 topic excerpts and 133 amount citations passed source checks. GitHub issue #20 is addressed by updated Playwright and explicitly sandboxed maintained Chrome; [security review](docs/security-review-2026-11-28.md).

**Next:** measure retrieval quality and reviewer time in a human pilot, then extend reviewed source passages and combined-docket support. Private filing preflight is implemented above; the amount comparison workbook remains a specified future slice.

## Done 2026-11-28 — cited amounts, reliable refreshes, and state evidence

User-authorized sequence: display and expand cited dollar amounts; make extraction/structuring repeatable and safe; refresh FERC audit issuances; deepen page-cited topic patterns for non-audit records, especially Virginia and South Carolina; specify pre-case review tools in parallel. Existing themes and verbatim-source rules apply.

- ✅ Dollar citation disclosure implemented and browser-verified (desktop and 375×812): amount, quote, PDF-page source link; incomplete citations hidden; no implied refund or aggregate.
- ✅ Extraction safeguards: sequential/count-gated executive-summary lists; normal refreshes preserve existing records; deliberate replacement requires `--ids … --overwrite`. Two independent Cleco extractions matched byte-for-byte. After independent quotation/count review, its targeted correction was promoted: 12 findings / 59 recommendations. Other existing finding structures were preserved.
- ✅ Amount coverage expanded from 60 citations in 18 reports to **133 in 59**, all source-page verified. Figures remain contextual citations, not a refund/harm total.
- ✅ Four new FERC audits, with paginated official discovery and source verification: **127 FERC audits / 427 documents** overall; **839 noncompliance findings + 11 Other Matter records**, and 2,162 recommendations.
- ✅ Non-audit topic evidence: **326 page-cited excerpts across 104 documents**, separate from audit findings. Jurisdiction filtering, literal document roles, provenance hashes and canonical reviewed paragraphs preserve context across builds and exports.
- ✅ VA expanded to **17 documents**, SC to **13**; 16 new PDFs independently re-fetched, caption-verified and deduplicated. See [state-depth analysis](docs/state-depth-2026-11-28.md).
- ✅ Three proposed case-review tools specified in parallel, including acceptance gates and implementation phases: [case-review-tools.md](docs/case-review-tools.md). Specifications delivered; the bounded VA/SC brief and private preflight are now implemented above. The comparison workbook remains a specification.

This earlier 427-document checkpoint precedes integration with PR #19. The brief and private preflight are now implemented above; typed amount comparisons remain future work. Earlier validation: [validation record](docs/validation-2026-11-28.md).

## ⭐ Prioritized queue (reprioritized 2026-06-22)
## Navigation review follow-ups — filed 2026-12-07

2026-12-18: the three High items shipped; [before/after](docs/navigation-review-2026-12-07.md#follow-up-2026-12-18-the-three-high-items). `tests/test_themes.py` now reads the committed `docs/data/patterns.json` instead of a gitignored local file, so it passes on a fresh clone. `scripts/interaction_cost.py` accepts `IC_CHANNEL=chrome` when Playwright's own browser build is missing.

From [the 2026-12-07 navigation review](docs/navigation-review-2026-12-07.md); re-measure each with `scripts/interaction_cost.py` (before/after, all three widths).
Shipped the same day: per-finding source links, source actions first, document details collapsed, jurisdiction/eLibrary label fix, inert closed filter sheet, 44px tablet targets.

| Priority | Change | Measured now (mobile / tablet / desktop) | Keep |
| --- | --- | --- | --- |
| **Done Dec 18** | Search, state and company carry across collections, with per-tab match counts and an empty-tab pointer to tabs that match | Dominion 8/8/8 → 4/4/4; all VA documents 14/12/6 → 8/7/4 | Collection keys, labels on every card; other collections' findings load only when searching |
| **Med** | An "All" scope: one stream across every collection | — (per-tab counts now show where matches are) | Collection label on every card |
| **Done Dec 18** | Show which finding matched a search, linking to it | keyword → finding + source 11/7/7 → 6/4/4 | Verbatim text |
| **Done Dec 18** | Topic select next to State; vertical list on touch | topic pattern 16/6/4 → select 8/5/2, vertical list 7/4/4 | Plain counts, never scores; non-compliance caveat |
| **Done Dec 19** | Shorter above-results area on phones: short tab labels (3 rows → 2), page title left to screen readers, short date; `patterns.json` dropped from first paint. Summary/trends/how-to/coverage already sit in the closed overview section, so they were not moved to About | first report 491 → 384 px (0.60 → 0.47 screens) on phones; keyword → matched finding 6 → 4 on phones | Honesty labels; full tab names for screen readers |
| **Med** | Results before the filter rail in the desktop DOM | 77 Tab presses to the first report on desktop | Visual layout |
| **Med** | One shared header and product name on every page (name is a curator decision) | Transmission 5/3/5 | — |
| **Low** | Source column in the ledger | ~4–5 interactions from a ledger row to its source | One line per row |

## Current priorities — 2026-09-24

This queue supersedes the historical ordering below. [Stocktake](docs/stocktake-2026-09-24.md)
contains evidence, acceptance criteria and alternatives. Current corpus after the seven-state expansion: **473 documents**;
only **14/93 state audits** and **1/29 prudence reviews** contain extracted findings;
**0/136 rate-case documents** do. Breadth is not docket completeness.

Seven-state refresh added 14 official PDFs (VA1, TX2, PA3, NY1, OH1, GA3, OR3),
including the 2026 PECO MEI. Reusable discovery and review receipts shipped;
[coverage and remaining seams](docs/state-expansion-2026-09-24.md).

1. **P0: publication and rerun safety.** ✅ 2026-12-03: approved-record inventory gate — public
   stages publish only Git-indexed records and stop on unapproved ones, so discovery candidates
   cannot publish (`pipeline/publication.py`, `tests/test_publication.py`). ✅ 2026-12-03: a re-ingest whose seed now names a different document (URL, or page count
   when both runs read the PDF) stops with `SourceIdentityError` instead of preserving stale
   findings (or overwriting them with a fresh parse), and leaves the reviewed record untouched; public stages also stop when an approved record was rewritten since staging. ✅ The raw PDF cache records the URL that filled it and re-downloads when a seed's URL changes; public stages share one `--exclude-untracked` flag. ✅ 2026-12-07: one parser dispatch — `structure --ids … --overwrite` re-parses a seed record with `sources.parse_seed_document`, the parser ingestion used, and leaves the record unchanged when that parser finds nothing (8/8 cached PA/MI/TX/CA records reproduce their committed counts). ✅ 2026-12-07: parser set consolidated — every seed routes through `state_structure.SEED_PARSERS` (`management_audit`, `cpuc_findings_of_fact`) or stays metadata-only; the unreachable `structure.py` state parsers and the unused TX/MI parsers are removed, `parse=true` now marks exactly the 15 seeds whose records carry parsed findings, and `tests/test_seed_parsers.py` holds that mapping. Keep original untracked records outside builds meanwhile.
2. **P1: extraction and provenance.** Snapshot-tested boundaries, `DAA’s` recommendation intros,
   correct Form 549D/scope classification; PDF hashes, parser versions and quote page ranges;
   distinct partial/unreadable/not-attempted states; ✅ generated CSV/JSON parity gate (2026-12-03). Preserve
   the three curated September-refresh records until generic reruns reproduce their receipts.
3. **P1: insight semantics (approval required).** Separate descriptor tags from finding evidence,
   facts from violations, and customer-cost direction from topic. PacifiCorp underbilling must
   not imply overcharge. Page-cited dollar mentions are not additive customer impact.
4. **P2: CA or NY docket depth.** Connect utility, proceeding, document role, audit, response,
   implementation and final order. Pilot a bounded CA UAB parser; keep unsupported formats
   metadata-only. No legacy broad-crawler refresh before P0.
5. **P2: supported comparisons.** Forms 1/2/6 accounting commonalities; FERC/state affiliate,
   controls and plant-record comparisons with denominators and source passages. Rate-case
   comparisons remain descriptor-only until structured evidence exists.
6. **P3: broader discovery/OCR/impact briefing/audit-my-document**, after evidence gates.

Completed this stocktake: three FERC audits and one SCE report verified/added; CSV regenerated;
finding-permalink race fixed; all five collections UAT checked. **341 tests passed, 15 skipped**
for unavailable cached source fixtures. See source receipts for discovery limits; no 50-state sweep.

Completed CA expansion (same date): reusable `pipeline.discover_ca`, nine audits/reviews,
three rate-case documents and three recurring reference reports; metadata-only, source receipts
retained. Next depth work: source-specific UAB parsing and final-decision/implementation links.
This user-requested breadth pass does not close the P0/P1 integrity work above.

## Historical prioritized queue (2026-06-22; superseded above)

Historical rationale and completion log. Anchor: the north-star
("audit-my-document") needs **parsed findings**, and "data is the product" — so **depth + integrity beat
thin metadata-only breadth** (the corpus is broad but shallow: real findings sit in ~60 of ~342 state
records — after the 2026-06-22 WA+IN junk purge, down from 518). New items from the 2026-06-22 session
are marked ⊕; full descriptions in the sections below.

**P0 — 2026-07-06 validation sweep found + fixed 3 issues, surfaced 1 more (see below):**
0. ✅ **[DONE 2026-07-06] Full corpus validation sweep** (`pipeline.verify_sources` live + a semantic audit) — purged 90 more `state_puc.json` crawler-junk records (corpus 494→**404**), root-cause-fixed the loose rate-case parser that was shipping mid-sentence fragments as "findings" (528 of 1341 findings, 41 reports, now metadata-only; findings 1341→**813**), and registered 9 orphaned-but-real LA/AR/MS records that had no seed entry. See the Done section below + ISSUES.md 2026-07-06.
0b. ✅ **[DONE 2026-07-06] Reclassified — not purged.** User's call: keep the 84 documents (they're real), but they're not audits of a utility, so give them their own honest home. Added a **5th collection `state_reference`** (`pipeline/build.py` COLLECTIONS + `docs/js/app.js`, parity test green) and moved all 84 `state_puc.json`/`state_puc_tier2_extended.json` records into it with an accurate, categorized `doc_type` (19 TX-PUC-self-audits, 22 DC RPS/fuel-mix filings, 8 PA seasonal-readiness filings, 16 misc admin/reference docs, 6 nav pages, 2 blank forms, 2 tip-line pages, 2 meeting notices, 1 FAQ, 1 guide — verified in the live preview, zero stray "unknown"/generic labels). `state_audit` is now a clean 49-report, 150-finding, audit-only tab. See ISSUES.md 2026-07-06.
1. ✅ **[DONE 2026-06-22] Purged the 166 WA+IN crawler-junk `state_audit` records** — corpus 660 → **494**, `state_audit` 387 → **221**, findings unchanged at 1727. See the Done section below + ISSUES.md.
2. ✅ **[DONE 2026-06-23] Recovered findings from 14 of the 26 zero-finding FERC reports** — additive PyMuPDF recovery, count-gated; **+67 findings** (corpus 1727 → **1794**); the 12 still at 0 are genuinely clean. The FERC parser-coverage gap is effectively closed. See the Done section below + ISSUES.md. *(Spawned a new P-tier item: make PDF extraction deterministic — see Pipeline & data.)*

**P1 — biggest north-star levers (more parsed findings + dollars):**
3. ✅ **[DONE 2026-06-23] Generalized the comprehensive M&O-audit findings parser** — added a NorthStar parser (NY 23-M-0103 **128 recs**, LIPA 21-00618 **79** of a stated 80), fixed the NJ dispatch so PSE&G's Overland listing parses (**16/60**) and the Liberty audits (JCP&L/ACE/NJNG) fall back to metadata-only, **removing 477 garbled TOC-leader "findings"**. Count-gated; 157 tests pass. See the Done section below + ISSUES.md. *(MI Liberty distribution audits remain metadata-only — no consolidated list; left as-is.)*
4. ✅ **[DONE 2026-07-06, pilot scale + code-reviewed] `amount_usd` extraction with citations, piloted on 18 FERC audits** — 60 findings now carry a cited headline dollar figure (`amount_usd`/`amount_usd_quote`/`amount_usd_page`); the design deliberately does NOT re-derive new "verbatim" text from raw PDF prose (the exact anti-pattern the same day's validation sweep fixed elsewhere) — it only finds the first dollar figure already present in a finding's OWN committed summary/recommendations text, at sentence granularity, then locates which source page carries it. Citations are fail-closed: 3 dollar mentions with no locatable page match were correctly left uncited rather than guessed (a body-text line-wrap/rephrasing difference from the committed exec-summary text). **Independently verified**: `pipeline.verify_amounts --live` re-fetched + re-extracted all 18 source PDFs fresh and confirmed all 60 citations — 0 failures. **Post-pilot code review found + fixed 10 issues** before merge (2 crash bugs in the earlier parser fix, a range-handling bug that changed 4 reports' actual `amount_usd`, a decimal-point sentence-splitting bug, plus efficiency/reuse cleanups) — see ISSUES.md 2026-07-06 "code review" entry. New corpus-wide offline regression test (`test_amount_usd_citations_are_self_consistent`) keeps this green going forward. **Follow-up completed 2026-11-28:** 133 source-verified citations in 59 reports, with UI disclosures. Any future magnitude rollup requires typed amount semantics and overlap controls; the figures cannot safely be summed as refunds or customer harm (see `docs/case-review-tools.md`). → *Pipeline & data / Analysis*

**P2 — high-value expansion (on-theme breadth + depth showcase):**
5. ⊕ **[med, in progress] Systematic fuel-adjustment-clause / ERRA prudence harvest across states** — 18→**19** records (2026-07-06: +1 FL fuel-cost-recovery order, `20250001-EI`). A finder-agent pass targeting 8 uncovered states (MS/OK/NM/CO/MT/UT/NV + FL) landed only FL; the other 7 hit real, durable seams (stale imaging links, browser-only portals, utility-hosted-not-.gov content, or genuinely off-theme bundling into rate cases) — see [docs/data-sources.md](docs/data-sources.md) "Fuel-adjustment-clause / prudence-review harvest — 2026-07-06" for the per-state detail before re-spending an agent on the same states. → *Multi-source expansion*
6. ⊕ **[med] "Make one state complete" (CA or NY)** — end-to-end doc-type coverage for one jurisdiction (M&O audit + rate case + fuel/ERRA prudence + reliability + billing) as a depth showcase vs. thin-everywhere. → *Multi-source expansion*
7. **[med] OCR fallback for scanned reports** (run the security sweep before installing tesseract). → *Pipeline & data*

**P3 — strategic / large (gated on a richer library or a separate module):**
8. **[high] "Audit-my-document" mode** — consumes the pattern library; gated on the findings depth in P0–P1. → *The bigger vision*
9. **[high] New collection: FERC Office of Enforcement actions** — mission-aligned new document type. → *The bigger vision*
10. **[high — large] Second module: forward-looking FERC dockets** + **[med] Form 1 financials via PUDL** / the Form 1 ETL — separate big-scope builds, not refresh increments. → *The bigger vision / FERC Form 1 Analysis*

**P2.5 — user-facing (site) track, parallel to the data track:**
10b. ⊕ **[high — Phases 1–3 SHIPPED (`bc169d8`, 2026-07-16); Phase 4 open] Analyst-grade UX + visual-identity refresh** — placeholder for the full phased spec in [docs/analyst-ux-identity-spec.md](docs/analyst-ux-identity-spec.md) (written 2026-07-16 from a FERC-analyst + general-energy-reader evaluation, emp.lbl.gov data-product research, and a 10-product comparative study — Violation Tracker/ECHO/EDGAR/ProPublica/CourtListener/LegiScan/OpenSecrets/PUDL/DOL/eLibrary — yielding an 11-job JTBD map, 6 core flows, and a per-surface CTA system with hero search + trust line + feeds). 4 phases: **(1) ✅ card info-scent + sort + incremental render + payload split + hero/entry layer**; **(2) ✅ periwinkle "public record" identity** (color-theory palette, stamp pills, ledger surfaces, contrast-guard tests); **(3) ✅ URL state/permalinks + Ledger view + company/theme lenses**; (4) open — dollar lens + annual "Edition" briefing (gated on amounts scale-out, P1 #4), A8 glossary/start-here, A9 coverage table. **UAT'd live 2026-08-09 (see Done section below): Phases 1–3 verified working via Playwright e2e (83 tests) + spot checks — no regressions found.** → *Design / UI*
14. ✅ **[DONE 2026-08-09] Per-jurisdiction coverage transparency — extends A9.** Shipped as a collapsed-by-default "Coverage by jurisdiction" table (below the trends band, matching the "How to use this explorer" treatment) on every tab with >1 jurisdiction: state/report/finding counts sorted by finding_count desc, so thin (0-finding, metadata-only-by-design) states visually recede while PA/NY/NJ stand out. Pipeline: new `JurisdictionStat` model + `PatternsSummary.by_jurisdiction`, computed in `pipeline.patterns.summarize()`, baked per-collection into `patterns_by_collection.json`. Auto-hides on ferc_audit (single jurisdiction = nothing to show). Verified live with Playwright (desktop + mobile screenshots, both themes); see the Done section below for the mobile-overflow bug this UAT pass also caught and fixed. → *Design / UI*
15. ✅ **[DONE 2026-08-09] Real CA ERRA-decision parser.** Turned out more feasible than scoped: every CPUC decision carries a formally-headed, sequentially-numbered "Findings of Fact" section — a genuine anchor, not prose to pattern-match. New `parse_ca_findings_of_fact` (anchored, bounded, numbering-validated, fail-closed) replaced the old marker-based parser entirely. **+37 findings** from the one currently-fetchable ERRA seed (2025 PG&E decision, D.25-06-007); the corpus's other 4 ERRA seeds are 2003-2010 HTML-only captures (`fetch: false`) — untested against this parser, likely need HTML extraction support first (separate, smaller follow-up if more ERRA decisions get seeded). See ISSUES.md 2026-08-09 for the full design writeup (including the "take every Finding of Fact, don't curate which ones read as newsworthy" call). → *Pipeline & data*

**P4 — supporting / DX / lower (pull when adjacent):**
11. ✅ **[DONE 2026-07-10] Reusable `verify-by-download` helper** — landed as `pipeline.verify_sources --live` + the reusable primitives `fetch_pdf_bytes` (stream-GET + 45 MB cap + browser-UA fallback), `company_tokens`, `content_match_fails`. Re-fetches every fetchable PDF and re-confirms it is STILL the claimed document (page-count == committed report + a company token present in the text), closing the gap where the offline sweep marks a `fetch=true` record PROVEN on the `page_count>0` shortcut without re-checking content. Caught the image-only CA UAB scans (0 extractable text) that would otherwise have shipped blind. Full corpus: 279 verified, 0 mismatches. → *Quality & testing*
12. [med] partial-date support · full-text search · company-response capture · interconnection facet · filtered CSV export · doc-type facet · listing↔PDF integrity check.
13. [low] absolute llms.txt URLs · per-report markdown pages · MBR-seller relabel of the 3 `unknown` FERC audits · theme A/B variants · accessibility/Lighthouse pass.

---

## ▶ Done 2026-08-09 — CA parser garbage bug (found via thin-insight survey) + UAT of Phase 1–3 UX ship

- **Fixed a 4th recurrence of the loose-marker-parser anti-pattern.** Surveying per-state finding
  density to find where to "dig in more" (per-jurisdiction query against `docs/data/reports.json`)
  surfaced CA at only 4 findings across 22 records — both from a `balancing accounts performance
  audit (Utility Audits Branch)` doc_type, not the ERRA decisions `structure_ca_audit` was built for.
  The 2 "findings" were boilerplate (interest-rate methodology paragraph, standard distribution
  notice), not audit content. Root cause: `pipeline/sources.py` dispatched CA to
  `structure_ca_audit`/`parse_ca_erra_findings` (generic markers: "is not", "required to", "is
  reasonable") on `jurisdiction == "CA"` alone, with 2 non-ERRA seeds left `parse: true` by
  copy-paste. **Fixed:** gated the CA dispatch on doc_type containing "erra"; flipped the 2 seeds to
  `parse: false`; hand-corrected the 2 committed `report.json` to metadata-only; new regression guard
  `test_ca_findings_only_from_erra_decisions`. Corpus findings 813→**809**. Full detail: ISSUES.md
  2026-08-09. **Also confirmed (not a bug):** both genuine CA ERRA seeds still show 0 findings —
  `parse_ca_erra_findings` doesn't reliably work even on its intended target. A real ERRA-decision
  parser is a candidate P2 item below, not attempted this session.
- **UAT of the Phase 1–3 UX ship** (payload split, permalinks, lenses, ledger — merged `bc169d8`,
  never live-UAT'd before this). Verified via the project's own Playwright e2e suite (`tests/e2e/`,
  83 tests) + spot checks: sticky mobile bottom bar genuinely pins to the viewport (375×812), URL
  permalinks round-trip, sort + Ledger view work, theme drill-down panel renders correctly, F2's
  "0 recs" fix is live. **Tooling gotcha hit and resolved:** the Claude Browser MCP pane's "mobile"
  resize preset sets `visualViewport.width=375` for painting but leaves `window.innerWidth≈888` for
  layout — CSS `position:fixed` containing-block math (and any `getBoundingClientRect` read) is
  computed off the latter, so the pane made a *working* sticky bar look broken (`top:1860`, way
  outside the visible viewport). Cross-checked with real Playwright (`page_factory(width=375,
  height=812)`) which showed the correct `top:751, width:375` — confirms this is a pane rendering
  quirk, not a site bug (extends the existing "hidden-tab" MCP-pane caveat in AGENTS.md/memory to
  fixed-position layout measurement, not just rAF/IntersectionObserver). **251+83 tests pass.**
- **No new website bugs found** — Phase 1–3 is solid. One genuine gap identified for Phase 4/backlog
  (not yet built): A9 "coverage & freshness transparency" is scoped at the *collection* level only;
  there's no *per-jurisdiction* view, so a user can't see at a glance that (e.g.) CA/MI/most states
  are metadata-only while PA/NY/NJ carry the real findings — the exact question this session's own
  survey had to answer by hand-querying `reports.json`. Candidate: a per-state facet or a compact
  jurisdiction table (docs/state-coverage.md already has the content, just stale and off-site).

## ▶ Done 2026-06-23 (cont. 2) — hardened loose parsers + corpus-wide garbage-finding guard

- **Closed the garbage-finding class for good.** After the NJ purge, 7 dotted-leader "findings" remained from the loose *rate-case* parser (`_extract_rate_case_findings` matched `$N` near a TOC line): DE 3, UT 3, AZ 1 (e.g. `Settlement: AGREEMENT` / summary `'…… 24'`). Both `_extract_rate_case_findings` and `structure_regulatory_order` now skip any match whose context hits `_TOC_NOISE_RE` (`\.{6,}|…{2,}|(cid:`); the 7 were removed from the committed report.json (AZ 122→121, DE 82→79, UT 28→25, renumbered). Corpus findings 1348 → **1341**.
- **New durable guard:** `tests/test_sources.py::test_no_garbled_findings_in_committed_corpus` scans every committed report.json and fails on dotted/`…` TOC leaders, `(cid:)` artifacts, runaway field length (>15 KB), or contentless titles — covering the whole class (NJ Liberty junk, the PSE&G 1.8 MB runaway row, rate-case TOC fragments). **158 tests pass.** Learning folded into CLAUDE.md, AGENTS.md, DESIGN.md §15.6, and [memory: loose-parsers-garble-2026-06-23].

## ▶ Done 2026-06-23 (cont.) — P1 #3: comprehensive M&O parser (NorthStar + Overland fix) + NJ garbage purge

- **NorthStar parser added** (`parse_northstar_recommendations` + `northstar_stated_count`, added to the `structure_mo_audit` chain): parses the "Summary of Recommendations" table (ALL-CAPS area headings + `{ROMAN}-{N}` labels), skips chapter I/II page-footer artifacts, stops at the detailed-body restart, and is **count-gated** against the report's stated total. **NY NYSEG/RG&E 23-M-0103 → 11 findings / 128 recs** (exact); **LIPA 21-00618 → 13 findings / 79 recs** (stated 80 — the backlog's "49" was a *prior* audit cited inside LIPA). `parse:true` flipped on the 2 NY final reports; the 3 orders/implementation-plans stay metadata-only.
- **NJ dispatch fixed** (the "Liberty" half of P1 #3): routed NJ through `structure_mo_audit` and deleted the loose `parse_nj_findings`/`structure_nj_audit` that had harvested **477 garbled TOC-leader "findings"** (JCP&L 183, ACE 252, NJNG 42). PSE&G's Overland listing now parses to **16 findings / 60 recs** (was 0 — misrouted); JCP&L/ACE/NJNG + the 4 rate orders correctly → metadata-only.
- **Overland runaway-row bug fixed:** the parser's final row had absorbed 1.8 MB (the whole trailing document); now bounded to the listing region + end markers + a 6000-char cap.
- Net corpus findings 1794 → **1348** (−446 garbage, +267 verbatim recs). 157 tests pass (9 new state-parser tests + a comprehensive-M&O snapshot covering PSE&G/NY/LIPA). See ISSUES.md.

## ▶ Done 2026-06-23 — P0 #2: recovered findings from 14 of 26 zero-finding FERC reports

- **+67 findings across 14 reports** (corpus 1727 → **1794**); FERC zero-finding reports 26 → **12**, and the 12 remaining each *state* they found none (small-entity letters + "A. Conclusion" reports) — the FERC parser-coverage gap is effectively closed.
- **How:** re-fetched all 26 (eLibrary), re-extracted, added an **additive** `recover_zero_finding_specs` to `pipeline/structure.py` that runs ONLY when the primary path finds 0 real findings. It re-extracts with **PyMuPDF** (linearizes multi-column Exec-Summary lists pdfplumber scrambles) and parses four formats: numbered `N. Title – summary`, bulleted `• Title – summary`, the legacy body "IV. Finding(s) and Recommendations" section (findings vs. interleaved recs split by each finding's "Pertinent Guidance" block), and order-style inline `(1)…(2)…` lists.
- **Validation gate:** accept a recovered list only if its count equals the report's own stated count ("Audit staff identified N areas of noncompliance"); a partial/garbled parse is rejected (stays 0), so no wrong verbatim text ships. Recovered, e.g.: SDG&E FA19-3 (11), Idaho PA17-7 (10), PacifiCorp FA16-4 (9), WEC FA21-2 (8), National Grid FA16-2 (7), Dominion FA15-16 (6), CAISO PA17-3 (5), Kinder Morgan FA14-10 (4), KCP&L PA17-4 (2), + 5 singles.
- **Zero regression:** git confirms only the 14 recovered `report.json` changed; the 94 validated reports are byte-identical. Tests: 9 synthetic parser tests + the (previously orphaned, now wired) `structure_snapshot_validated.json` guard. **151 tests pass.**
- **Discovered + logged:** pdfplumber extraction is nondeterministic — a blind whole-corpus re-structure drifts validated reports (Cleco 12→1). Re-structure targeted ids only; new `[high]` backlog item to fix. See ISSUES.md.

## ▶ Done 2026-06-22 (cont.) — P0 #1: purged 166 WA+IN crawler-junk records

- **Purged all 166 WA+IN crawler-junk `state_audit` records** (BACKLOG P0 #1; precedent: the 2026-06-08/06-19 crawler-junk removals). ~25% of the corpus was off-theme tier-1/tier-2 scrape noise: **WA** 111 (pipeline/hazmat **safety-inspection** reports + closure/follow-up letters + telecom reporting-requirement nav pages + media advisories; `company` = a URL-encoded *filename*); **IN** 55 (weekly **filing-lists** + `Utility-Articles` newsletters + IURC **annual reports** + `ord_UA` order lists). All `industry: unknown`, 0 findings, `structured: false`.
- **Removed from the two crawler seeds** (`state_puc.json` −66, `state_puc_tier2_extended.json` −100) + `git rm` 166 processed dirs + rebuilt. Corpus 660 → **494** reports; `state_audit` 387 → **221**; `industry: unknown` 330 → **173**; **findings unchanged at 1727** (the junk carried none); `findings.csv` byte-identical. 142 tests pass (== baseline).
- **Genuine WA/IN coverage untouched** — WA 7 (PacifiCorp/PSE/Avista, `wa_utc.json`), IN 4 (Duke/NIPSCO/AES/CenterPoint, `in_iurc.json`). WA & IN now hold **0** `state_audit` records (honest: they never had genuine state *audits*, only fuel/rate/prudence orders, which remain).
- **Still open (out of WA+IN scope):** the broader `[med]` crawler-seed quality audit of `state_puc.json` (131 left) + `state_puc_tier2_extended.json` (43 left) — still carry an AK `Report an Environmental Crime` row and other NON_PDF nav/asset survivors. See [memory: corpus-depth-vs-breadth].

## ▶ Done 2026-06-22 — +5 NY DPS M&O audits; faithful themes regen; WA/IN junk found

- **+5 NY DPS comprehensive M&O audits** (all page-1-verified, `fetch=true`, PROVEN; corpus 655→660): two NorthStar audits — **NYSEG/RG&E** Case 23-M-0103 (439-pp final report / 128 recs + initiating order, releasing order, 716-pp implementation plans) and **LIPA/PSEG-LI** Matter 21-00618 (569-pp final report / 49 recs). `data/seeds/ny_dps_audits.json`. Commits `9f44c17`, `53d7abd`.
- **FERC non-gap confirmed (2026-06-22):** no audit reports issued since FA24-3 (2026-05-07); all FY25/FY26 `FA*/PA*` hits are "commencing an audit" start notices. Recorded in `docs/data-sources.md`.
- **`docs/AUDIT_THEMES.md` regenerated faithfully from `patterns.json`** — replaced a fabricated theme set (PROCUREMENT/PENSION/TAX/INSURANCE/… with invented counts) that never matched the pipeline's THEME_RULES; now auto-generated with the real 25 keyword-mined themes + true counts.
- **Tooling/docs:** cracked the **scriptable NY DPS DMM doc-list** (`/search/Home/DocumentSearch2/?searchCriteria=`, supersedes "browser-harvest"); added the **verify-by-download** pattern to the `refresh-ferc-data` skill. See `docs/data-sources.md`.
- **Finding (parked as P0 above):** ~166 WA+IN `state_audit` records are crawler junk; real parsed findings concentrate in PA(11)/NJ(6). See [memory: corpus-depth-vs-breadth].

## ▶ Done 2026-06-18 — PA M&O expansion (+4 audits, +29 findings) + 2 data-integrity fixes

**+4 verified PA PUC Bureau-of-Audits docs** (all page-1-caption-verified, PROVEN by `verify_sources`):
two **Management & Operations audits** parsed into findings via the existing Exhibit I-2 parser —
**Pike County Light & Power / Leatherstocking Gas** (1886204, 10 findings/25 recs) and
**Citizens' Electric / Wellsboro Electric / Valley Energy** (1648244, 4/5); plus two 2023
**Management Efficiency Investigations** (Duquesne Light 1799646, UGI Utilities 1785721) kept
**metadata-only** because they use an Exhibit II-1 follow-up format the M&O parser doesn't handle.
Corpus baked 655 reports / 1715 findings.

**Two pre-existing bugs surfaced + fixed** (see ISSUES.md): (1) the **PGW M&O seed pointed at the wrong
pcdocs id** (a Koloko Transportation data-request letter) — corrected to the real 95-page audit
`1775875.pdf`, restoring **11 findings/32 recs**; (2) **`verify_sources` crashed** on the non-list
`tier3_targets.json` planning file — added a shape guard + regression test.

**MEI Exhibit II-1 parser — assessed 2026-06-19, NOT a cheap win → deferred [low].** Examined the
extracted text of both MEIs. The Exhibit II-1 "Summary of … Recommendations and Follow-Up Findings"
is a **3-column table** (prior-audit rec | MEI follow-up finding `III-1 – …` | MEI follow-up rec)
that linearizes per row as `col1 → label+col2 → col3`. The col2/col3 boundary is **unmarked**: when
col3 is "None" (≈32 of 46 rows) it terminates cleanly, but the ~14 rows carrying a real new
recommendation merge col2+col3 (and bleed into the next row's col1) with no delimiter — three cells
concatenated, unrecoverable as clean verbatim. The `{ROMAN}-{N}` labels also appear in the TOC/List
of Exhibits as *exhibit* numbers, so they can't anchor rows without strict body-only scoping. Net
yield (~14 recs across 2 docs) doesn't justify a fragile parser that would garble per the verbatim
discipline. **Both MEIs stay metadata-only.** Revisit only if many more MEIs accumulate AND a
layout-aware (column-bbox) extractor replaces the linear-text one. New **M&O** audits (clean
Exhibit I-2, one rec per row) remain the cheapest reliable findings.

---

## ▶ Done 2026-06-19 (cont.) — FERC audit refresh: +3 new audits since the Feb-2026 snapshot

The live `/audits` page is Cloudflare-walled, but the **eLibrary AdvancedSearch API is scriptable from
here** (warm the F5 cookie, POST AdvancedSearch by `FA{YY}`/`PA{YY}` docket prefix, filter
`documentType:"Audit Summary"` + "issuing audit report"). Enumerated FA18-25/PA18-26 → **3 completed
FERC audits issued after our 2025-09-29 latest**, all electric, all fetched + structured into findings:
- **DC Energy Holdings** (PA23-11, 2026-01-08, non-financial) — 1 finding / 5 recs
- **Southwestern Electric Power** (FA24-2, 2026-03-19, financial) — 7 findings
- **Southern Electric Generating Co.** (FA24-3, 2026-05-07, financial) — 4 findings (AFUDC, depreciation, minor-property)

Corpus 652 → **655** reports, total_listed 120 → 123, findings 1715 → **1727**. **#2 (gas/oil depth)
confirmed a non-gap:** zero new gas/oil audits issued in the window — FERC simply hasn't issued any.
Reusable discovery recipe + the "bare extract/structure re-processes the whole corpus → revert via
`git checkout HEAD -- data/processed/`" gotcha are in [docs/data-sources.md](docs/data-sources.md).
**To stay current**, re-run the AdvancedSearch enumeration each refresh (no browser needed).

---

## ▶ Done 2026-06-19 (cont.) — +2 concluded fuel-reconciliation docs (TX/IL); CA/MO dups caught

Batched a CA/TX/MO/IL fuel-prudence finder agent. Net **+2** PROVEN metadata-only records:
**TX** SPS (Southwestern Public Service) fuel & purchased-power cost reconciliation **Order**, PUCT
29801 item 432 (21 pp — a *concluded* contested fuel case, complements the still-open El Paso 57149),
and **IL** Mt. Carmel PGA gas-cost reconciliation order, ICC 22-0639 (3 pp, `prudence_review`).
Corpus 650 → **652**. Dedup caught two would-be duplicates: the agent's **CA** PG&E 2023 ERRA doc was
D.25-06-045 with a "PROPOSED DECISION" header — we already hold the *adopted* D.25-06-007 for the same
review (skipped); the **MO** Ameren Tenth FAC Prudence Review (EO-2024-0053, doc 772394) was an exact
already-seeded record. (Lesson reinforced: dedupe agent output by docket AND doc-id before seeding.)

CA ERRA reasonableness reviews + MO Ameren FAC prudence + TX fuel reconciliations remain deep, mostly
well-covered seams; further adds there are increasingly near-duplicates — prefer a *different*
utility/year and always dedup first.

---

## ▶ Done 2026-06-19 (cont.) — +4 verified SC PSC Duke fuel-prudence docs

Added 4 page-1-verified, PROVEN metadata-only SC PSC records (all `dms.psc.sc.gov`, plain-GET
`/Attachments/{Order|Matter}/{guid}`): the annual **fuel-cost reasonableness** proceedings for the
two Duke utilities (we already had Dominion SC 2024-2-E) — **Duke Energy Carolinas 2024-3-E** Order
2024-727 (30 pp) + ORS audit-staff testimony (25 pp); **Duke Energy Progress 2024-1-E** Order 2024-500
(58 pp) + ORS proposed order (25 pp). Corpus 646 → **650**. Same proceeding exists annually for both
Duke utilities + Dominion if more breadth wanted. **NC NCUC** (Duke E-7/E-2 fuel riders) stays
browser-walled (`starw1.ncuc.gov` 403s scripts). **GA PSC** fuel orders (FCR-26/27) are **image-only
scans with no extractable text** — fetchable but can't be caption-verified per the quote discipline;
need OCR before seeding.

---

## ▶ Done 2026-06-19 (cont.) — +5 verified thin-state docs (NM/DE/NE/KS/SD)

Added 5 page-1-verified, PROVEN metadata-only records to under-covered states (each fetched 200 +
%PDF, page counts confirmed): **NM** PNM rate-case Recommended Decision (22-00270-UT, 384 pp, new
`nm_prc.json`), **DE** Delmarva Order No. 8589 (13-115, 163 pp), **NE** Black Hills NG-109 rate order
(14 pp), **KS** Evergy winter-storm **fuel-prudence Staff audit report** (21-EKME-329-GIE, 134 pp —
a 2nd doc in an existing docket, the substantive auditor report alongside the seeded stipulation),
**SD** NorthWestern EL23-016 amended settlement order (2 pp). Corpus 641 → **646** reports.
The parser-ready *findings* seam (PA Exhibit I-2, Overland "Comprehensive Listing") is confirmed
exhausted for scriptable `.gov` access — a research pass found the remaining Overland findings-rich
audits (NY NYSEG/RG&E 2018 ~81 recs, ME Versant) are behind JS portals needing browser capture; and
the Overland house format is per-chapter prose, not the consolidated listing, on most reports.

**[low] Orphan MS MPUS annual-report records lack a seed + source URL.** `data/processed/2024-06-30…`
and `…2025-06-30_mississippi-public-utilities-staff_ms-annual-report` exist (20/27 pp, baked) but have
**no seed file and `pdf_url: null`** — they can't be re-ingested or verified. The real 2024 URL is
`psc.ms.gov/sites/default/files/2024-MPUS-Annual-Report.pdf` (verified; the 2025 follows the same
pattern — confirm before seeding). Recreate a small `ms_psc.json` with proper metadata for both so
they're regenerable + provenance-complete. Fold into the crawler-seed quality audit below.

---

## ▶ Done 2026-06-19 — MEI parser assessed (deferred) + 14 crawler-junk records purged

Assessed the MEI Exhibit II-1 parser (see the dated note above — deferred [low], 3-column boundary
is unrecoverable from linear text). PA M&O corpus confirmed **exhausted** for the clean Exhibit I-2
format (a research pass verified all qualifying audits are already seeded; older 2008-2016 cycles use
a contractor "Stratified" format with no I-3 recs table). Then ran `verify_sources` and **removed 14
DEAD records** — crawler false-positives (AK traffic-crash page, GA website assets, MS PSC homepage)
and unresolved MS/LA/TX placeholders (`pdf_url` = a docket-search page; `source_note` = "requires
manual docket search"). All 0-page/0-finding. Corpus 655 → **641** reports, findings unchanged (1715).
See ISSUES.md.

**[med] Crawler-seed quality audit — `state_puc.json` (now 131) + `state_puc_tier2_extended.json` (now 43).**
These two tier-1/tier-2 web-crawl seed files are the junk source (the 14 DEAD and the 166 WA+IN purged
2026-06-22 all came from here or their per-state offshoots). The WA+IN slices are now fully cleaned; the
remaining states (TX/PA/WV/ME/AK/MT/DC/ID/OK/TN/GA…) still need the same per-record pass — e.g. an AK
`Report an Environmental Crime` row survives. `verify_sources` still shows **NON_PDF** — records whose URL returns
200 but isn't a PDF; some are intentional (CA `.htm` decisions, OH/NC browser-capture `fetch=false`),
but the crawler ones point at HTML landing/index pages and several survivors are off-theme by name
(media advisories, fact sheets, eFiling memos). Do a per-record pass over these two files: keep only
records that (a) are genuine utility audit/prudence/rate documents AND (b) resolve to a real fetched
PDF or a deliberately-captured `.htm`/`fetch=false` source; drop nav-link/website-asset/placeholder
rows. Guard against regression by tightening the crawler or adding a seed-quality test (e.g. reject a
`pdf_url` that is a search/`?`-query or directory index for `parse`/`fetch` records).

---

## ▶ CURRENT STATUS — 2026-06-08

**Corpus (verified real):** 290 documents — 120 FERC audits + 26 prudence reviews + 35 state PUC audits + 109 state rate cases. ~1168 findings. State PUC Audits span **12 jurisdictions** (PA NJ NY CA OH MD MI CT MO MS TN UT) and the tab now surfaces **13 patterns of noncompliance** (was 1) mined from the parsed M&O-audit recommendations. Source of truth: `docs/data/meta.json`.

**Done this session (findings extraction):** Built an Overland Consulting parser (`parse_overland_recommendations`) for the NJ PSE&G affiliate/management audit’s "Comprehensive Listing of All Recommendations" → **17 findings / 61 verbatim recs** (868 pp). Investigated the other 12 large metadata-only audits: the Liberty Consulting docs (NJ JCP&L/ACE/NJNG, MI ×4) and the IL/CT orders have NO consolidated recommendation list — recs are prose-embedded ("We recommend …") and would garble if force-parsed, so they stay metadata-only (per the quote discipline). 1234 findings total.

**Done this session (multi-state expansion wave 2, all verified):** +14 net real records via a 2nd parallel-agent wave (VA SCC biennial/fuel, IL ICC Peoples-Gas management-audit order + Nicor PGA, IN IURC FAC/GCA, MN OAH ALJ reports, WI PSC fuel reconciliations, GA Vogtle construction-monitoring, PA Peoples 2021 M&O audit → 13 findings/47 recs). 3 agent-found duplicates of existing records caught + removed; added `test_committed_seeds_have_unique_pdf_urls` (same-URL dedup guard) and a no-clobber guard in `pipeline.sources` (fired 6× preventing re-runs wiping ComEd/MN/IN findings). Corpus → 290 records, 1217 findings.

**Done this session (multi-state expansion wave 1, all verified):** +17 real state audits/prudence orders via parallel research agents (each candidate independently re-fetched + page-1-caption-verified before seeding): NY DPS M&O orders + Central Hudson billing investigation (3); NJ BPU affiliate+management audits PSE&G/JCP&L/ACE/NJNG (4, 326–868 pp); CA CPUC Balancing-Account audits + ERRA decision (3); OH PUCO Daymark/Blue Ridge audits (2, `fetch=false`/Wayback-verified); MD BGE gas-safety order (1); WA UTC power-cost/hedging prudence orders (4). Pattern mining expanded to scan recommendation text (state M&O audits have generic functional-area titles) + 10 new THEME_RULES; `verify_sources` false-positives fixed (accession + browser-captured → CHECK, not DEAD/NON_PDF).

> **⚠️ 2026-06-08 — removed 70 FABRICATED records** (invented dockets + guessed URLs, `fetch=false`, never verified). They had inflated the count to a phantom 322. See ISSUES.md + AUDIT_STATUS.md. The old "322 / 73 state audits" numbers below are pre-cleanup and wrong.

**Done this session (real-expansion, all verified):**
- ✅ **MI Liberty distribution audits (4)** now fetched — added an honest-first browser-UA fallback to `fetch_doc` (informative UA first, browser UA only on 401/403). Consumers/DTE part1+2, 487 pp total, fully text-extractable. (was 0-page stubs)
- ✅ **PA M&O audits +2 with findings** — PECO Energy (7 findings/22 recs) + National Fuel Gas Distribution (11/23). Generalized the Exhibit-I-2 parser to handle NFG's "III Title"/"IV – 1"/Exhibit-I-3 variant without regressing the 4 existing.
- ✅ **Real rate cases restored** — IL ComEd P2024-0087 + Ameren, LA SWEPCO, NJ ACE (all fetch=true, real page counts).
- ✅ **Fabrication + phantom guards** — `pipeline.verify_sources` live sweep; offline tests for placeholder/future-date, FERC-listing trace, and **git-tracked report.json** (the gitignore-phantom trap).

## FERC Form 1 Analysis (2026-06-15 plan)

**[HIGH] Scope: Add time-series financial analysis, Part-101 account mapping, and deterministic error-flag engine to surface rate-base anomalies against audit findings.**

✅ **Phase 0 COMPLETE (2026-06-15):** Download path verified. See `docs/FORM1_PHASE0_RESULTS.md` for full findings.

🔶 **Phase 1 RECONNAISSANCE done (2026-06-19), parse/ETL still to build.** Browser-mapped the exact UI: forms.ferc.gov → "Form 1 Data" → year grid (**DBF 1994–2020 + 2021 Q1&Q2**; **XBRL 2021+**); each year is an ASP.NET `__doPostBack` that streams the DBF zip (no stable FileID URL for DBF years). **Download is browser-gated** — scripted `requests` postback replay does NOT render the year grid (ASP.NET WebForms state), and the MCP click didn't land a file. Remaining Phase-1: reliably fetch one year (2021 XBRL = stdlib-parseable/no dep, or 2020 DBF needs `dbfread`/`simpledbf` — not installed, advisory-check first) via a short Playwright download, then validate 1–2 tables. **Treat Phases 1(parse)→3 as a dedicated multi-session build, not a refresh increment — don't ship a partial ETL.** Full notes in `docs/FORM1_PHASE0_RESULTS.md`.

**Key discovery:** Access confirmed at `https://forms.ferc.gov/` (Cloudflare-bypassed). Download mechanism identified: `forms.ferc.gov/DownloadFile.aspx?FileID={id}` (302 redirect). Both `.DBF` (pre-2021) and XBRL (2021+) formats available. **No blockers.** Recommended next: browser-capture Form 1 2023 for 1 utility (PG&E) to extract FileID pattern + validate DBF parsing.

**Remaining phases:** Phase-1 (browser-capture + DBF parse validation) → Phase-2 (time-series ETL) → Phase-3 (error-flag engine).

This leverages the **602 audit findings** we already hold as ground truth; the work is mostly ingesting Form 1 data + joining to assets we have. Three asks:

1. **Time-series rate inputs** (medium effort): ingest N years/utility; extract rate-base + COS schedules (Form 1 pages 110-117, 320-351, 930.2); per-utility time series + YoY anomaly flags.
2. **Stated reasoning per field** (structural + case-specific): Part-101 USoA (18 CFR 101) mapping + join state rate-case testimony for case-specific treatment; surfaces cost classification disputes.
3. **Error-flag engine** (high ROI): deterministic rules seeded by the 13 themes + **validated against 602 findings**:
   - Below-the-line leakage: flag Account 426.x / EEI dues in rate rollups (53 + 11 findings → top yield).
   - Ratio/anomaly: AFUDC rate, depreciation rate, affiliate charges, capitalize-vs-expense, YoY spikes (62 + 46 + 34 findings).
   - Reporting-consistency: Page 700 ↔ Form 1 cross-foots (183 findings).

**Phased path:** ✅ Phase-0 (verify download path) → Phase-1 (Part-101 table) → Phase-2 (time series) → Phase-3 (flag engine, validated against audit findings). See `docs/form1-analysis-plan.md` and `docs/FORM1_PHASE0_RESULTS.md` for details. **Owner:** high-value, deterministic, ground-truth-backed (never speculative).

**Note:** Form 1 is FERC wholesale; retail rate cases are state — state findings + Form 1 anomalies together give the full picture.

---

## High-Impact Next Work — Detailed Phased Plans

### 2. PA Audit Expansion (2 hours, HIGH priority)

**[HIGH] Scope: Add 3–5 new PA M&O audits, expected 30–100 findings.**

See detailed plan: `docs/PA_AUDIT_EXPANSION_PHASED_PLAN.md`

Current: 9 M&O + 1 MEI seeded, all with parse=True, covering major electric + gas.  
Target: Identify 3–5 additional utilities not yet seeded.  
Method: Scrape PA PUC press-release archive; verify page-1 captions; seed + parse.  
Parser: PA Exhibit-I-2 ready (both layouts working, no regressions).  
Success: 3–5 audits → 30–100 findings, zero test regressions, 1 commit.

**Phases:**
1. Discovery (30 min): Scrape PA PUC press releases for candidate audits
2. Verification (30 min): Page-1 caption checks
3. Seed & Parse (1 hour): Add to data/seeds/pa_puc.json, run pipeline.sources
4. Commit & Docs (15 min): Single commit + documentation

---

### 3. Scale to 3 New States (5 hours, MEDIUM priority)

**[MEDIUM] Scope: Expand Deep South coverage — Louisiana, Mississippi, Arkansas. Target 9–15 new documents, 50–150 findings.**

See detailed plan: `docs/SCALE_THREE_STATES_PHASED_PLAN.md`

**Target states (recommended cluster):**
- **Louisiana (LPSC):** 3–5 docs (fuel-cost reviews, Entergy audits)
- **Mississippi (MPSC):** 3–5 docs (MPLS/Dominion audits, rate cases)
- **Arkansas (APSC):** 3–5 docs (Entergy AR, Empire District)

**Rationale:** Adjacent utilities (multi-state footprint), high regulatory activity, minimal current coverage (high value), similar to existing corpus.

**Method:** Per-state 1.5-hour cycles:
1. Discover 3–5 high-value docs (audits + fuel-cost orders)
2. Verify page-1 captions (official .gov sources only)
3. Seed + run pipeline.sources
4. Spot-check extraction quality

**Success:** 9–15 new docs, 50–150 findings, 3 state-specific commits, full pipeline green.

---

### 4. ~~MI Liberty Findings Parser Refinement~~ (retired 2026-12-07)

The MI parser harvested chapter and table-of-contents lines, and no committed MI record used it; it was removed and the 4 MI seeds are metadata-only. A future MI parser should start from a structural anchor in the Liberty reports (see `docs/MI_PARSER_REFINEMENT_PHASED_PLAN.md` for the earlier analysis) and register in `state_structure.SEED_PARSERS`.

**Optional expansion:** Apply same method to NJ Liberty audits (4 docs, currently metadata-only) → additional 50–100 findings.

---

## Scale to Full State Coverage — Strategic Plan (2026-06-15)

**[MEDIUM] Scope: Systematically expand from sampling few docs per jurisdiction to exhaustive per-jurisdiction coverage.**

Current state: ~35 state PUC/audit docs across 12 jurisdictions (mostly 2-5 docs/state for validation). Full coverage would mean:

1. **Per-jurisdiction audit census** — gather all available state audit reports (M&O, rate-case, prudence, affiliate) per regulator/state. Start with the 12 we touch: PA (bureau press releases), MI (MPSC news), CA (CPUC decisions index), NJ/OH/MD/CT/NY/MO/MS/TN/UT.
2. **Targeted rate-case sampling** — not *all* rate cases (too many), but 3–5 high-value ones per state: (a) contested fuel-cost/prudence, (b) base-rate reset with affiliate scrutiny, (c) tariff/cost-recovery dispute. Filter for relevance to audit themes.
3. **Access map maintenance** — per-regulator web recipes in `docs/data-sources.md` (already started: CA CPUC, TX PUCT, IL ICC, SC PSC patterns documented). Extend to cover OK, MA, NH, WY, HI, VT, ME, AL, NM, NC, IA (the "walled" states requiring browser-capture or alternative sources).
4. **Verify→seed→ingest→commit workflow** — a repeatable agent-driven cycle (proven in prior sessions) to onboard new docs: (a) agent finds candidate, (b) verify against official source (page-1 caption), (c) seed with metadata, (d) run pipeline.sources, (e) commit per-state with provenance.

**Effort estimate:** ~2–3 docs/state × 50 states = ~150 new seeds; phased per regulator (do 5 at a time). **Owner:** bulk-ingest, pattern-scalable. **Priority:** medium (corpus depth matters for pattern confidence; breadth matters for "audit-my-doc" coverage).

**Governance:** all .gov sources only; metadata-only for non-PDF legal docs; `pipeline.verify_sources` before commit (guards against fabrication).

---

**Remaining real-expansion work (only REAL, verified docs — never fabricate; run `python -m pipeline.verify_sources` before committing):**
- **[high] More PA Bureau of Audits M&O audits** — the parser now handles both layouts, so each new one is cheap findings. Energy-scope only (skip water cos). Find via the PUC press-release archive → `pcdocs/{id}.pdf`. NY DPS focused-operations audits next (DMM guids + caption verify).
- **[med] Browser-capture genuinely-walled states** (no real data at all now): OK, MA, NH, WY, HI, VT, ME, AL, NM, NC, IA — per-state walls in docs/data-sources.md. The new browser-UA fallback may unblock some (try first).
- **[low] Browser-confirm 2 OH FirstEnergy 20-1502 records** — real but the F5 WAF blocks script re-verification (CMIDs authentic, provenance documented).

---

**[STALE — pre-2026-06-08-cleanup, kept for history]** Corpus: 322 documents, 46 states/territories, 120 FERC audits + 7 prudence + 73 state audits + 115 rate cases + 7 prudence orders.

**Latest work (extraction pipeline complete - session fix):**
- ✓ Fixed `pipeline.extract` --limit to filter before limiting (was taking first N from all docs) — commit 47fc000
- ✓ Fixed PDF lookup: try {id}.pdf before {accession_number}.pdf — commit 57aa78c  
- ✓ Fixed seed document loading in extract.main() — commits 127749d, 34757f6
- ✓ Chunked extraction strategy fully working with --limit N
- ✓ 222 text.json files extracted (39 more than session start, +5% corpus)
- ✓ 239 documents structured (up from 172)
- ✓ 44 rate cases with regulatory findings (up from 25)
- ✓ 3 state audits with findings (first-time extraction)

**Tests added & passing (95 total):**
- test_extract_limit_fix.py — validates --limit applies to documents needing extraction, not the full list
- test_extract_pdf_lookup.py — validates PDF filename lookup order ({id}.pdf before {accession_number}.pdf)
- test_extract.py — validates extraction coverage across all documents (FERC + seeds)

**Status:** Extraction pipeline now working end-to-end for seed documents. Rate Cases and State Audits tabs now display real findings.

---

> ## ▶ RESUME HERE — paused 2026-06-02 (PJM + prudence + queued asks)
>
> **Where the corpus is:** 196 records on `main` — **120 FERC audits**, **7 prudence reviews**, **69 state PUC audits across 22 jurisdictions** (incl. **expand-within-existing** work begun: +2 MO Ameren FAC docs — Staff surrebuttal on the FAC sharing mechanism (ER-2011-0028) + Commission FAC true-up order (EO-2022-0027); full next-run roadmap in the *State-PUC roadmap* section below) (PA MI VA TX IL SC OH NJ MD DE KY IN WV DC GA LA MS AR MO MN WI + **CO** — Public Service Co. of Colorado/Xcel sampler: electric rate-case advice letter (22AL-0530E) + electric decision (24AL-0275E) + gas rate hearing transcript (22AL-0046G); `dora.state.co.us` E-Filings, recipe in [docs/data-sources.md](docs/data-sources.md). Deeper CO testimony sets need the docket→filing→document 2-level walk) — incl. **Ameren Missouri Staff prudence reviews** added to MO: the Tenth FAC Prudence Review (EO-2024-0053) + Taum Sauk construction audit (ER-2011-0028), via `efis.psc.mo.gov`. **IA deferred** — efs.iowa.gov WAF-403s all non-browser clients (browser-capture + `fetch=false` next; MidAmerican RPU-2023-0001). **WI** — PSCW ERF: We Energies Very Large Customer/data-center tariff (Sierra Club testimony) + NSPW 4220-UR-127 + MGE 3270-UR-125 rate-case testimony; `apps.psc.wi.gov/ERF`, recipe in [docs/data-sources.md](docs/data-sources.md)). **MN** — Northern States Power/Xcel: ALJ report in the gas rate case (G002/GR-23-413) + ALJ findings on the 2023 electric fuel forecast (E-002/AA-22-179); `mn.gov/oah` PDFs since eDockets is WAF-walled, recipe in [docs/data-sources.md](docs/data-sources.md)). **MO** — Empire District Electric/Liberty 2024 rate case ER-2024-0261, 3 MoPSC Staff direct-testimony panels; `efis.psc.mo.gov` EFIS, recipe in [docs/data-sources.md](docs/data-sources.md). MO gold for later: Ameren Missouri FAC **prudence reviews** (EO-… cases) + the Ameren large-load/data-center tariff docket). First MISO-Midwest state; **AR** — Entergy Arkansas 2025 Rider FRP, Docket 16-036-FR: EAL application + Staff evaluation-report testimony + **Order No. 74** (Dec 12 2025); `apps.apsc.arkansas.gov` olsv2, recipe in [docs/data-sources.md](docs/data-sources.md)). Deep South sweep done **except AL** (psc.alabama.gov = scanned minutes + stale URLs + no clean per-utility orders → deferred, needs OCR/browser; recipe noted). GA = Georgia Power 2025 IRP (Docket 56002); LA = Entergy U-36959 FRP + Lake Charles prudence review; MS = MPUS staff annual reports (per-utility InSite docs cert-blocked → Kemper/$300M Grand Gulf are browser-capture targets). All gov-sourced (a corpus-wide test guards it); a `test_is_official_gov` case now asserts the new GA/LA/MS/AR hosts. Per-finding `source_page` shipped; `llms.txt` grouped by collection w/ grounded insights.
>
> **Session learnings already folded in** (see [docs/data-sources.md](docs/data-sources.md) for the per-regulator access map): the **UA no longer carries a `python-requests` token** (WV's IIS filtered it; `config.USER_AGENT`); the **eLibrary AdvancedSearch JSON API is cracked** (docket in `searchText`, accession in the typo'd `acesssionNumber`) — unblocks prudence discovery; the **gov-guard admits a narrow `.org` allowlist** (`_OFFICIAL_GOV_ORG_DOMAINS = {dcpsc.org}`, user-approved). All agent-sourced citations were **verified against the source PDFs** (MAPP ¶61,156 corrected; everything else confirmed).
>
> **QUEUED for the next session (user asks, not yet built):**
> 1. **CSV export** of files + findings → `docs/data/*.csv` (one row per finding/rec w/ provenance), **linked from `llms.txt`**. A `pipeline.build` step; add tests.
> 2. **Deep South + MISO states** — a few on-theme docs each (rate cases / fuel-cost reviews) for AL, MS, LA, GA, AR + other MISO-footprint states; same verify→seed→ingest→commit-per-state workflow. (MISO ROE complaint dockets also feed the prudence backlog.)
> 3. **FERC Form 1 raw-data analysis** — the big strategic eval is written up in [docs/form1-analysis-plan.md](docs/form1-analysis-plan.md) (3 asks: time-series of rate inputs; per-field reasoning via the Part-101 USoA; a flag engine validated against our 602 findings). Gated on a Phase-0 download-path check.
> 4. **NC NCUC** (Cloudflare — browser-capture + `fetch=false`, like OH) and **TN** (mostly TVA/federal — thin, low priority) to finish the PJM set.
> 5. **Phase 2 — "get all docs across states"**: scale each state from the validation few to full coverage.
> 6. **3 prudence candidates to pin** (NETO Opinion 531 `EL11-66`, MISO Opinion 569 `EL14-12`, NCEMC `EL18-192`) — consolidated dockets don't resolve cleanly via `searchText`; pin the order accession by date+description or browser, then seed.
> 7. **[DONE 2026-06-02] Moved all Clean Water Act content out of this project.** `docs/cwa-data-center-enforcement.md`, the `llms.txt` "Optional" link, its generator code in `pipeline/llmstxt.py`, and the BACKLOG "External research — CWA" section have all been removed and `llms.txt`/`llms-full.txt` rebuilt (done by `claude/sharp-euler`, the worktree that originally introduced it). The research was relocated to the separate **Data Center Water Use Tracker** project. The deep-research cost guardrails in `CLAUDE.md`/`AGENTS.md` were intentionally kept here — they're general tool-cost discipline, not CWA content.
>
> ---
>
> ### (historical) multi-source expansion — phase 1–3 (paused 2026-06-01)
>
> **Goal:** add FERC prudence reviews + state PUC/PSC/SCC audits (VA, OH, MI, IL, TX, SC, PA, NC) as new tabs. Get 3–5 docs/source to validate, then collect all. **Official `.gov` sources ONLY** (user constraint — enforced in `pipeline/sources.load_seed`, raises on non-gov). Non-fitting legal docs are **metadata-only** (source link + provenance, `structured=False` → "Listed for reference"; no findings parse, no LLM).
>
> **DONE & committed (phase 1 — 5 commits on this branch):** 3 tabs (FERC Audits / Prudence Reviews / State PUC Audits), each with own baked stats/patterns (`docs/data/patterns_by_collection.json`). Sources: **PA** (4 PA PUC Bureau of Audits), **MI** (4 Liberty Consulting U-21305), **FERC prudence** (5 eLibrary formal-challenge/ALJ orders 2015–2025). Tabs = 120 / 5 / 8 (State PUC → 13 VA → 17 TX → 21 IL → **24 SC; phase 2 complete**, below). Pipeline: `pipeline/sources.py` ← `data/seeds/*.json`; `python -m pipeline.sources --seed <file>` then `python -m pipeline.build`.
>
> **DONE (phase 2) — VA SCC shipped (commit `3d2fe3e`).** 5 Virginia SCC orders, metadata-only, each page-1-read & labelled: biennial review `PUR-2025-00058` (89g601), Rider T1 transmission RAC `PUR-2025-00076` (873b01), Rider DIST distribution RAC `PUR-2024-00137` (816l01, an Order for Notice & Hearing), Appalachian net metering `PUR-2024-00161` (87nd01), Chesterfield CPCN+Rider CERC `PUR-2025-00037` (89g501). Dominion ×4 + APCo ×1; tab now **13**. `data/seeds/va_scc.json`. **Gotchas for the next state:** (a) bare `scc.virginia.gov` **307-redirects to `www.scc.virginia.gov`** — seed the `www.` URL so the fetch doesn't bounce; (b) the SCC DocketSearch **search API is a hash-routed SPA, not curl-resolvable**, so the companion fuel-factor order `PUR-2025-00059` (referenced inside the biennial review) was **not** added — grab it via a browser/Chrome MCP if wanted.
>
> **DONE (phase 2) — TX PUCT shipped (commit `e7db1d8`).** 4 docs from one contested **El Paso Electric fuel-cost reconciliation** (PUC Docket 57149 / SOAH 473-25-05084, period Apr 2022–Mar 2024) — the adversarial structure of a fuel-prudence case: Preliminary Order (item 34) + OPUC, City-of-El-Paso, and Commission-Staff direct testimony (items 113/114/118). All metadata-only. `data/seeds/tx_puct.json`; tab now **17**. Of the 3 candidate doc IDs above, only `57149_114` was on-theme — `55999_168` (ERCOT large-load presentation) and `58211_13` (OPUC SGIA rulemaking comments) were **off-collection, dropped**. **How to find more TX docs:** the **PUCT Interchange filings search IS scriptable** (unlike the VA SPA) — `GET interchange.puc.texas.gov/search/filings/?ControlNumber={N}` (follow the 302, keep cookies) returns an HTML table of items; each row's `…/search/documents/?controlNumber={N}&itemNumber={M}` page exposes the real `Documents/{control}_{item}_{docid}.PDF` link. The pipeline `python-requests` UA fetches PDFs fine (the WebFetch 403 in ISSUES is a tool quirk); `interchange.puc.texas.gov` ends in `.gov` → guard passes. Note: item-1 "Application" filings are often **multi-part** (12 PDFs) and page 1 of every filing is a "Filing Receipt" cover — read page 2+ for the real caption. Case 57149 is still **open** (status reports through 2026, no Final Order yet); concluded fuel cases would yield a more authoritative order.
>
> **DONE (phase 2) — IL ICC shipped (commit `06f5741`).** 4 docs from one concluded contested **ComEd Rider CFRA (Carbon-Free Resource Adjustment) reconciliation** (ICC Docket 24-0087): Verified Petition (doc 346818, 2024-02-02) + ICC Staff and Chemical Industry Council intervenor direct testimony (docs 354448/354464, 2024-08-20) + **Final Order** (doc 370165, entered 2025-09-04). All metadata-only; `data/seeds/il_icc.json`; tab now **21**. **ICC access (server-rendered, NOT an SPA — easiest state yet for metadata):** `…/docket/P{YYYY}-{NNNN}/documents` lists filings; each doc detail page `…/documents/{docId}` exposes **Date Filed + Type** (authoritative — no page-1 read needed) and per-file links `…/documents/{docId}/files/{fileId}.pdf`. Gotchas: a doc can bundle many files — the *first* file may be a "Notice of Filing" cover (the real testimony was the 2nd file); the `www.` host serves PDFs to browser UAs but **307s the pipeline UA → non-www**, which briefly **throttled a request burst with 404s then cleared** — the pipeline's `requests` GET got all 4 on the ingest run. If throttled, back off (don't hammer) and re-run ingest later.
>
> **DONE (phase 2) — SC PSC shipped (commit `b3b0f6d`).** 3 docs from Dominion Energy South Carolina's **2024 Annual Review of Base Rates for Fuel Costs** (PSC Docket 2024-2-E) — SC's annual fuel-cost-prudence proceeding: DESC direct testimony (Hua Fang/Black & Veatch, 69p) + **Corrected Settlement Agreement** among ORS/DESC/SCEUC (25p; ORS = SC's audit/advocacy arm) + **Joint Proposed Order** on fuel-cost reasonableness (41p). `data/seeds/sc_psc.json`; tab now **24**. **SC DMS access:** docket search is a GET — `dms.psc.sc.gov/Web/Dockets/Search?Summary=fuel%20cost&NumberType=E` or `?OrganizationName=…` → results link `/Web/Dockets/Detail/{id}` → detail page lists filings (date + `/Attachments/Matter/{guid}` PDF; pipeline UA fetches directly, no cookies). Gotchas: a filing labelled "adjustment fuel electric rates" was actually a **DSM program update** (verify-before-seeding paid off again); the formal **final order is in a separate, unfiltered `/Web/Orders` index** (couldn't isolate the 2024-2-E one quickly) — the Commission-approved settlement + joint proposed order stand as the on-theme disposition. Same annual fuel docket exists for Duke Energy Carolinas (`2024-3-E`) and Duke Energy Progress (`2024-1-E`) if breadth wanted.
>
> **▶ PHASE 2 COMPLETE (VA + TX + IL + SC); PHASE 3 OH SHIPPED.** State PUC Audits tab = **26** across **7 states** (OH 2 + PA 4 + MI 4 + VA 5 + TX 4 + IL 4 + SC 3). **Phase-3 WAF mechanism built & proven:** `SourceSeed.fetch=False` (commit `c39815a`) writes a record metadata-only straight from the seed — for sources whose PDF URL is captured in a **real browser** (Chrome MCP) because scripts are WAF-rejected. **OH PUCO DIS** done (commit `e4ef85c`): 2 docs from the FirstEnergy Ohio political/charitable-spending review (Case 20-1502-EL-UNC) — URLs captured via browser (`dis.puc.state.oh.us/ViewImage.aspx?CMID=…`), `fetch=false`, 0-page. **NEXT — NC NCUC** `starw1.ncuc.gov`: confirmed **accessible** (its Cloudflare check auto-resolves in the Chrome-MCP browser — do NOT solve interactive CAPTCHAs); the docket search (`/NCUC/page/Dockets/portal.aspx`) posts back without inline results, so the remaining step is to drive that search to a docket → order → `ViewImage`-equiv URL, then seed `fetch=false` like OH. NC fuel-cost riders (Duke Energy Progress E-2, Duke Energy Carolinas E-7) are the on-theme target.
>
> **Loose ends:** (1) ~~4/5 prudence records 0-page~~ **DONE** (commit `68b0707`) — re-ran the prudence ingest with eLibrary quiet; all 5 now have page counts (Constellation 60p, Delmarva 25p, ITC Midwest 26p, Potomac-Appalachian 61p, ISO-NE 34p). (2) PA/MI **findings parser** for the clean management-audit subset is high-priority below. Full detail in the *Multi-source expansion* section. Access map per regulator in [ISSUES.md](ISSUES.md).

---

> **Policy-analyst review (2026-06-01).** Read through the eyes of a load-growth / data-center / affordability / speed-to-power analyst. Verdict: the corpus answers **affordability only, and only indirectly** — the over-recovery / costs-wrongly-charged-to-ratepayers angle. It is **silent** on load growth, data centers, co-location, and queue/speed (`data center` 0, `queue` 0, `Order 2023` 0 across all 599 findings). Items tagged *(policy 2026-06-01)* below either sharpen the affordability angle the data *can* support, or record the scope gap.

## Multi-source expansion (prudence reviews + state PUC audits)

*Added 2026-06-01. The explorer now spans three collections/tabs — FERC Audits, Prudence Reviews, State PUC Audits — each with its own baked stats/patterns. Prudence + state docs are ingested metadata-only via `pipeline/sources.py` (see [DATA_STRUCTURE.md §8](DATA_STRUCTURE.md) and [AGENTS.md](AGENTS.md)).*

- **[med] Systematic fuel-adjustment-clause / ERRA fuel-cost prudence harvest across states.** *(Added 2026-06-22.)* Only **18** fuel/FAC-prudence records today, yet every state with a fuel-cost-recovery clause runs an **annual** prudence/reconciliation proceeding (CA ERRA, SC fuel dockets, AR FR, KS RECA/ACA, IL/IN FAC/GCA, …) — the most *recurring, on-theme* (cost recovery) document type a state corpus can hold, and a natural recurring-refresh cadence. Many sources are already cracked (SC DMS, AR olsv2, KS estar, CA `PublishedDocs`, IL e-Docket) — this is a focused breadth wave: one fuel docket per electric utility per state-year, verified page-1, metadata-only. Pairs with the dollar-impact lens (a fuel disallowance is a clean `$` figure).
- **[med] "Make one state complete" — a depth showcase (CA or NY).** *(Added 2026-06-22.)* Rather than thin coverage everywhere, take one major jurisdiction end-to-end across **all** its on-theme doc types: comprehensive M&O audit + base-rate case + fuel/ERRA prudence + reliability/service-quality + any billing/enforcement investigation. NY (now 14 records incl. 2 NorthStar M&O audits) and CA (CPUC ERRA + balancing-account audits) are the strongest candidates. Demonstrates what "complete" looks like and stress-tests the multi-collection model on one well-understood state before scaling the pattern.
- **[done] Collections + tabs foundation.** `collection`/`jurisdiction`/`source`/`doc_type`/`structured` on `AuditReport` (defaulted so FERC stays valid); 3 UI tabs with per-tab KPIs/patterns/trends/facets + honest per-tab empty + "Listed for reference" states; `patterns_by_collection.json`.
- **[done] State PUC: PA + MI.** PA PUC Bureau of Audits (4 management/focused audits, 2022–2025) and MI MPSC Liberty Consulting U-21305 distribution audits (Consumers + DTE, 2024). Metadata-only, verified against PA/MI press releases.
- **[done] FERC prudence (seed).** eLibrary `Search/AdvancedSearch` full-text discovery → 5 formal-challenge orders + an ALJ initial decision (2015–2025), fetched via the F5 cookie dance, metadata-only.
- **[done] Findings parser — PA M&O audits (Exhibit I-2).** `pipeline/state_structure.py` parses the PA Bureau of Audits **Management & Operations** audits' Exhibit I-2 "Summary of Recommendations" verbatim (no LLM) → Finding per chapter + numbered Recommendations; gated by a synthetic + real-report no-regression snapshot (`tests/test_state_structure.py`); `parse=True` flipped for PPL / PGW / FirstEnergy in `pa_puc.json` (commits `34d4d29`, `61fe023`; 30 findings / 77 recs). Uses `extract.pymupdf_pages` (fitz linearizes the table; pdfplumber interleaves it). Plan: [docs/pa-findings-parser-plan.md](docs/pa-findings-parser-plan.md).
- **[med] Findings parser — remaining state formats (`parse=False` today).** Extend the per-seed parser to: **PA focused audits** (multi-column summary tables that linearize messily), the **PA Management Efficiency Investigation** (FirstEnergy 2025 — different structure), and **MI** Liberty Consulting reports (consultant format). Each needs its own table/prose handler behind the same `parse=True` + no-regression-snapshot pattern; flip per-seed as coverage proves out. Don't emit garbled "verbatim" text — fall back to metadata-only when a format isn't cleanly handled (the parser already does).
- **[done] Phase-2 states — VA / TX / IL / SC (metadata-only).** All shipped: VA SCC (5 orders, `3d2fe3e`), TX PUCT (4, El Paso Electric fuel reconciliation, `e7db1d8`), IL ICC (4, ComEd Rider CFRA reconciliation, `06f5741`), SC PSC (3, Dominion Energy SC fuel-cost review, `b3b0f6d`). State PUC Audits tab = 24. Access mechanics per state captured in [ISSUES.md](ISSUES.md) and the *resume here* note above.
- **[done→med] Phase-3 states — OH done, NC remaining (WAF-blocked).** Mechanism shipped: browser-capture (Chrome MCP bypasses the WAF) + `SourceSeed.fetch=False` (metadata-only, no scripted fetch). **OH PUCO DIS** ingested (2 docs, `e4ef85c`). **NC NCUC** `starw1.ncuc.gov` (Cloudflare) is accessible in the browser; remaining work is driving its docket search to a doc URL (see the resume note above for specifics) then seeding `fetch=false`. OH also has far richer **consultant management/financial audits** beyond the one case seeded — DIS Full-Text/Advanced Search by purpose can surface them (each is a browser-capture + `fetch=false` record, or a future parser target if the F5 fetch is ever cracked).
- **[med] Automate FERC prudence discovery.** The `AdvancedSearch` JSON recipe is now cracked (docket in `searchText`, `categories:["Issuance"]`, accession in `acesssionNumber`; see [docs/data-sources.md](docs/data-sources.md)) and added 2 prudence reviews (MAPP `ER13-607`, PATH Opinion 554 `ER12-2708`, `4d…` batch). Remaining: a `pipeline/prudence.py` that queries it by date range + `ER`/`EL` docket, filters incidental mentions, and emits the seed — discovery is still the hard part (a month of "imprudent" returns ~2,900 hits, mostly incidental; consolidated ROE dockets bleed siblings).
- **[low] Verified prudence candidates to resolve + ingest.** Found 2026-06-02 (well-documented, but the consolidated ROE/complaint dockets don't resolve cleanly via the `searchText` API — pin the exact order accession by date+description or via a browser before seeding): **NETO Opinion 531** (`EL11-66`, 2014-06-19, 147 FERC ¶ 61,234 — base-ROE found unjust, refunds); **MISO Opinion 569** (`EL14-12`/`EL15-45`, 2019-11-21 — ROE cut + refunds); **NCEMC v. Duke Energy Progress** (`EL18-192`, 2019-01-17 — formula-rate complaint denied); plus Transource IEC abandonment and SERI/Grand Gulf refund (dockets/dates need pinning).

### ▶ State-PUC roadmap — next runs (added 2026-06-02; corpus at 22 state jurisdictions / 67+ state records)

*This session added 8 jurisdictions (GA LA MS AR MO MN WI CO) + MO Ameren FAC prudence, all metadata-only, `.gov`, verify-before-seeding, each with an access recipe in [docs/data-sources.md](docs/data-sources.md) and a `test_is_official_gov` assertion. Per-state mechanics + traps live in data-sources.md. Below is what's left.*

**Per-state completeness audit (2026-06-07): [docs/state-coverage.md](docs/state-coverage.md)** — 25 jurisdictions / 83 docs, rated Complete/Good/Partial/Thin with each state's top gap. Use it to pick the next run: single-IOU samplers needing a 2nd IOU (IL+Ameren, LA+SWEPCO, SC+Duke, NJ+ACE, CO+Black Hills) and the thinnest/highest-upside (TX 1-of-7, MS generic, DE 1-doc, MN/OH 1-IOU) are the cheapest wins; CA/NY are the big untapped portals.

- **[high] Expand within the 22 existing jurisdictions** (the cleanest near-term value — portals already cracked, recipes proven). Concrete per-state on-theme targets:
    - **GA** (FACTS, search-harvest): Georgia Power's *own* 2025 IRP direct testimony + the **July 15, 2025 IRP final order** (Docket 56002); the 2025 rate case.
    - **MO** (EFIS, scriptable): more Ameren **FAC prudence reviews** (earlier `EO-2013-0407`…`EO-2019-0257` Staff Reports; the **EO-2024-0053 Commission order** completing the Tenth-review pair) + the **Ameren large-load / data-center tariff docket** (`ET-…`, doc 848430); Evergy/KCP&L FAC (doc 68073).
    - **WI** (ERF, scriptable): the **We Energies "Very Large Customer & Bespoke Resources Tariffs"** decision + WEPCO's own filing (the data-center docket) — only intervenor testimony seeded so far.
    - **MN** (`mn.gov/oah`): the **GR-24-320** electric rate-case ALJ report (only gas rate case + fuel forecast seeded).
    - **AR** (olsv2, scriptable): more EAL FRP years; the **26-001-U** 2026 base rate case.
    - **LA** (ViewFile): the **Grand Gulf / SERI $300M-class refund** + more Entergy LA; pin the Lake Charles review docket (font-obscured).
    - **CO** (E-Filings): deeper PSCo rate-case **testimony** sets via the docket→filing→document 2-level walk (only a sampler seeded).
    - **Earlier states** (VA TX IL SC PA MI OH NJ MD DE KY IN WV DC): scale each from the validation few to fuller coverage (old "Phase 2 — get all docs across states").
- **[med] WAF-walled new states — browser-capture + `fetch=false`** (OH/NC pattern; scripts get 403/Cloudflare/cert errors): **IA** (`efs.iowa.gov` 403s all non-browser — MidAmerican RPU-2023-0001), **NC** (NCUC `starw1.ncuc.gov` Cloudflare — Duke Energy Progress/Carolinas fuel riders), **AL** (`psc.alabama.gov` scanned minutes + stale URLs — Dec 2025 rate-freeze/Lindsay Hill data-center minutes), **MS InSite** (`psc.state.ms.us` broken TLS — **Kemper IGCC** + **$300M Entergy Grand Gulf** settlements — highest remaining prudence value).
- **[partly done 2026-06-07] New states beyond the original set.** **CA + NY done** (33 jurisdictions / 101 docs). CA: 3 ERRA fuel/purchased-power prudence decisions (PG&E/SCE/SDG&E), `fetch=false` HTML (`ca_cpuc.json`). NY: 3 §66(12)(l) rate-case summaries (National Grid/Con Ed/NYSEG, static `dps.ny.gov/system/files` PDFs; `ny_dps.json`). *Remaining (recipes in [docs/data-sources.md](docs/data-sources.md)):*
    - **KS done** — Evergy 25-EKCE-294-RTS base-rate Order (88 pp, approving settlement) + Winter Storm Uri cost-investigation stipulation (21-EKME-329-GIE); `ks_kcc.json`. *Deepen:* a RECA/ACA fuel-true-up order; Evergy Metro.
    - **NY DMM partly done** — harvested the National Grid rate-case Joint Proposal (149 pp, guid `90E66D96`) via `ViewDoc.aspx?DocRefId=%7B{guid}%7D` (fetchable). *Deepen:* the final "Order Adopting Terms of Joint Proposal" — its guid lives on the SPA `MatterManagement/CaseMaster.aspx?MatterCaseNo={case}` (browser-harvest); Google-indexed guids for a case are mostly off-theme (securities, Article VII siting, testimony). RG&E / O&R / Central Hudson; fuel.
    - **OK** (OCC `imaging.occ.ok.gov/AP/CaseFiles/occ{id}.pdf`, `.ok.gov` ✓): search-indexed ids **404**; harvest live ids from the OCC cause-search. OG&E/PSO Fuel Cost Adjustment + 2021 Winter Storm Uri.
    - **MA** (`eeaonline.eea.state.ma.us/DPU/Fileroom`, `.state.ma.us` ✓): fileroom is a **SPA** — reverse-engineer its download API (OGAF/PGAF gas-adjustment dockets).
    - **CA deepen:** recent (2020+) ERRA decisions are real PDFs under the opaque `docs.cpuc.ca.gov/PublishedDocs/Published/G000/M.../K.../{id}.PDF` paths.
    - **UT done** — Rocky Mountain Power base-rate Report & Order (24-035-04) + EBA fuel-cost audit (24-035-01); static `pscdocs.utah.gov/electric/{YY}docs/{docket}/…pdf`. *Deepen:* recent ECAM/EBA orders.
    - **CT done** — PURA Tropical Storm Isaias performance decision (20-08-03) + rate-design decision (17-12-03RE011); static `portal.ct.gov/-/media/pura/…pdf`. *Deepen:* Eversource base-rate (22-08-01) + RAM cost-recovery decisions.
    - **RI done** — RI Energy 2024 Gas Cost Recovery (24-29-NG) + PUC Order 25247 (24-38-GE); static `ripuc.ri.gov/sites/g/files/…pdf`. *Deepen:* a GCR Report & Order; base-rate case 25-45-GE.
    - **NH** (`puc.nh.gov/VirtualFileRoom/ShowDocument.aspx?DocumentId={guid}`, `.nh.gov` ✓): **Akamai WAF** ("Access Denied" to scripts) → browser-capture + `fetch=false` (Eversource Energy Service DE 24-046, distribution DE 24-070).
    - **WY** (`dms.wyo.gov` DMS) + **HI** (`dms.puc.hawaii.gov` DMS, `.hawaii.gov` ✓): both behind Docket-Management-System search portals — harvest the download-URL pattern (browser). On-theme: WY RMP **ECAM** (20000-671-ER-24); HI Hawaiian Electric **ECRC** (D&O 40044). High fuel-prudence value.
    - **VT** (`epuc.vermont.gov` ePUC / `greenmountainpower.com`): orders are in ePUC or on the (non-gov) utility site; `puc.vermont.gov` static PDFs are plans/procedures only. Harvest from ePUC.
    - **ME** (`mpuc-cms.maine.gov/CQM.Public.WebUI/Common/ViewDoc.aspx?DocRefId={guid}`, `.maine.gov` ✓): the CMS viewer **returns an HTML "Message" page to a plain GET** (needs a session/browser). CMP `2025-00218`, Versant 2023 rate case, CMP/Versant service-quality `2022-00279`.
    - **AL** (`psc.alabama.gov` WAF; only `alabamapower.com` non-gov copies): Alabama Power Rate ECR / RSE. Browser-capture.
    - **NE done** — Black Hills gas-cost hedge agreement DENIED (NG-0086) + SourceGas contract-buyout cost recovery (NG-0088); static `nebraska.gov/psc/orders/natgas/NG-{docket}.{seq}.pdf`. NE rate-regulates only its **gas** IOUs (electric is public power). *Deepen:* Gas Supply Cost Review NG-119.
    - **TN done** — Kingsport (AEP) rate case (21-00107) + Atmos WNA gas audit (25-00044); static `tpucdockets.tn.gov/archive/filings/{yr}/{docnum}.pdf`. Mostly gas IOUs + small electric. *Deepen:* TPUC orders; Piedmont.

> **Boundary (2026-06-07, corrected):** static-`.gov`-PDF states are seeded out to **39 jurisdictions** (NE/TN included — gas-only-IOU states a first pass wrongly dismissed). The genuinely walled remainder — **OK, MA, NH, WY, HI, VT, ME, AL, NM, NC, IA** — each sits behind a DMS/CMS viewer, SPA, WAF, or login wall → the next expansion is a **browser-capture pass (Chrome MCP)**, exact wall per state in [docs/data-sources.md](docs/data-sources.md). Only **AK** (tiny IOUs) + US territories remain out of scope.
- **[done 2026-06-07] ND + SD seeded — plain-GET `.gov`, no WAF.** MISO-footprint coverage now 12/~14 states (AR IL IN LA MI MN MS MO WI KY + **ND SD**); remaining gaps **IA** (WAF) + **MT** (unprobed). Shipped **ND ×4** (`nd_psc.json`: NSP/Xcel rate-case testimony PU-24-376, Otter Tail Dual Fuel Riders PU-23-342, Montana-Dakota RRCA PU-25-279 + TCA PU-25-225) and **SD ×3** (`sd_puc.json`: Otter Tail Phase-In Rider EL25-026, MidAmerican TCR reconciliation EL25-004, Montana-Dakota TCR EL25-006); `test_is_official_gov` assertions added for both hosts; state tab 76→83. Recipes (verified live, HTTP 200 / real `%PDF` / pipeline UA / `is_official_gov` ✓) in [docs/data-sources.md](docs/data-sources.md):
    - **ND PSC** — fully predictable PDF path `https://www.psc.nd.gov/webdocs/case/{CASE}/{NNN-010}.pdf` (`{CASE}` = `YY-NNNN`, e.g. `23-0342`; `{NNN}` = per-case sequential doc number; the docket index lists them). On-theme: Otter Tail Dual Fuel Riders (PU-23-342), Xcel/NSP fuel cost rider (PU-24-376), Montana-Dakota RRCA/TCA riders (PU-25-279 / PU-25-225). IOUs: Montana-Dakota, NSP/Xcel, Otter Tail.
    - **SD PUC** — per-year docket index `puc.sd.gov/Dockets/Electric/{YEAR}/default.aspx` → docket page `…/{DOCKET}.aspx` → document PDFs at `puc.sd.gov/commission/dockets/electric/{YEAR}/{DOCKET}/…pdf` (filenames are descriptive, harvested from the docket page; docket = `EL{YY}-{NNN}`). On-theme: Xcel/NSP fuel-clause + transmission-cost-recovery riders, MidAmerican TCR reconciliation, Otter Tail energy-adjustment rider, Black Hills, NorthWestern. Next: seed 3–5 on-theme docs each + a `test_is_official_gov` case per host, verify page-1 before labelling.
- **[med] Remaining MISO gap — IA (WAF).** **IA** `efs.iowa.gov` 403s all non-browser → browser-capture + `fetch:false` (OH/NC pattern; MidAmerican RPU-2023-0001) — see WAF-walled item above. (**MT** now cracked — see the Western item below.)
- **[done 2026-06-07] Southwest + Pacific Northwest (Western Interconnection) — 5 states seeded.** Investigated all 7; recipes in [docs/data-sources.md](docs/data-sources.md). Shipped **7 docs across 5 states** (state tab 83→90), all page-1 verified, metadata-only, `test_is_official_gov` per host:
    - **WA UTC** (`apiproxy.utc.wa.gov/cases/GetDocument`) — **deepened to 3** (PSE Order 38 UE-220066; Avista order UE-220053; PacifiCorp order UE-230172). Harvest order docIDs from `utc.wa.gov/casedocket/{yr}/{dk}/orders`.
    - **OR PUC** (`apps.puc.state.or.us/orders/{YEAR}ords/{ORDER}.pdf`) — **deepened to 3** (PGE PCAM 21-457, PacifiCorp PCAM 18-449, Idaho Power APCU 22-191). *Deepen:* Avista.
    - **ID PUC** (`puc.idaho.gov/Fileroom/.../OrdNotc/…pdf`) — Idaho Power PCA orders 36618 + 35421. *Deepen:* Idaho Power 2024 PCA (36133); Rocky Mountain Power (PAC). NB: Avista's recent `AVU-E-24-13` is an IRP (off-theme) — pick an AVU PCA/GRC case instead.
    - **NV PUCN** — **stuck at 1 (deepen-blocked).** The annual **DEAA** order (explicit fuel-prudence review, NRS 704.187) is the high-value target, but NV's docket PDFs (`pucweb1.state.nv.us/PDF/AxImages/…`) are **scanned/image-only** (no text layer) — can't page-1-verify a caption without OCR; the born-digital `pdf/CS{id}.pdf` files are sparse. Needs an OCR pass or the newer `puc-onbase.nv.gov` search.
    - **MT PSC** — **stuck at 1 (deepen-blocked).** Only the 2023 rate case (Final Order 7860y) is a static `News/Special` PDF; the **2024/25 NWE rate case** (docket 2024.05.061) final order lives in the **browser-only eDocket** (no static link surfaced). Needs the eDocket doc-search (browser) or a `_docs/Documents/{slug}_DOC-{id}.pdf` id.
- **[done 2026-06-07] AZ ACC — cracked (valid-cert host alias).** The broken-TLS `images.edocket.azcc.gov` has a valid-cert sibling **`docket.images.azcc.gov/{DOCID}.pdf`** (path without `/docketpdf/`) that serves the real born-digital docs (verified). Shipped `az_acc.json`: APS rate-case order (E-01345A-03-0437) + TEP Decision 79065 (E-01933A-22-0107). *Deepen:* APS Decision 79293 / recent PSA prudence; UNS; more TEP. Harvest `{DOCID}` via `WebSearch site:images.edocket.azcc.gov/docketpdf` then swap host.
- **[med] NM PRC — still blocked (login wall).** PRCe360 (2026-01) at `edocket.prc.nm.gov` 302-redirects to `Login.aspx`; the old `edocket.nmprc.state.nm.us` is dead. No anonymous document access — needs a Public Guest Account + browser (then `fetch=false`), or a public URL pattern to surface. PNM/EPE/SPS; FPPCAC fuel prudence. This is the last unseeded Southwest state.

## Pipeline & data

- **[DONE 2026-06-22] Purged the ~166 WA+IN crawler-junk `state_audit` records.** All 166 removed (WA 111 + IN 55) — off-theme tier-1/tier-2 scrape noise (WA pipeline/hazmat safety-inspection letters; IN filing-lists/annual-reports), 0 findings each. Corpus 660 → **494**; findings unchanged at 1727. Genuine WA/IN coverage (`wa_utc.json` 7, `in_iurc.json` 4) untouched; no targeted re-seed needed (those sources already represented by real fuel/rate/prudence orders). See the Done section above + ISSUES.md. The remaining crawler-seed cleanup (other states, NON_PDF survivors) is the `[med]` item below.
- **[high] Generalize a comprehensive M&O-audit findings parser (NorthStar / Overland / Liberty).** *(Added 2026-06-22.)* The single biggest *parsed-findings* depth lever after the 26-report recovery. The richest documents in the corpus are metadata-only because no parser handles their format: the NorthStar **NY 23-M-0103** (439 pp / 128 recs) + **LIPA 21-00618** (569 pp / 49 recs) just added, plus NJ (JCP&L/ACE/NJNG) and MI (Liberty). These consulting firms audit many jurisdictions with a **consistent structure** (a consolidated "Comprehensive Listing / Summary of Recommendations" + per-area findings), so one parser scales across states. The NJ PSE&G **Overland** parser already exists (`parse_overland_recommendations` in `pipeline/state_structure.py`) — extend it to the NorthStar layout, **gated by a no-regression snapshot** of current per-report finding counts (the documented overfit trap), flip `parse:true` on those seeds, re-ingest, rebuild, verify. Falls back to metadata-only if a parse garbles. Directly feeds "audit-my-document."
- **[med] Partial-date (year/month-known) support for metadata-only records.** *(PR #6 review, 2026-06-07.)* Some legal docs publish only a year+month, not a day — e.g. CPUC decisions, whose number `D.YY-MM-NNN` authoritatively encodes the adoption *month* but whose HTML doesn't carry the adoption-*day* caption (D.06-01-007, D.03-12-063). Today `issued_date` is a full `date`, so these are seeded **null** (no fabricated day) — which **drops them out of the by-year facet / timeline sort**. Add an `issued_date_precision` (`day`|`month`|`year`) or a derived `issued_year`/`issued_month` so the year facet and chronological sort can include month-known docs without implying a false day. Touches `models.AuditReport`, `pipeline/patterns.summarize` (by_year), and the site's year facet. Until then these records carry the month in `source_note`.
- **[low] Surface the per-collection doc-type breakdown in the site tabs.** `llms.txt` now derives a grounded doc-type histogram per collection (e.g. State PUC: direct testimony ×6, RAC order ×2, …) directly in `pipeline/llmstxt.py`. The site tabs only facet by industry/year/theme — adding a doc-type facet/insight chip (from a `by_doc_type` Counter, computed like the others in `pipeline/patterns.summarize`) would give the metadata-only collections, whose main signal IS doc_type, a real "insights" panel like FERC's themes. Keep it mechanical (counts only).
- **[low] Absolute URLs in `llms.txt`/`llms-full.txt`.** Links are relative to the site root (the deploy domain isn't pinned). Once the GitHub Pages domain is fixed, make them absolute per the llmstxt.org convention (`pipeline/llmstxt.py` has the note).

- **[DONE 2026-06-23 — P0 #2] Recovered findings from 14 of the 26 zero-finding FERC reports.** Additive `recover_zero_finding_specs` in `pipeline/structure.py` (PyMuPDF re-extract + 4 format parsers + stated-count validation gate), gated so the 94 validated reports never enter it. **+67 findings, corpus 1727 → 1794**; the 12 still at 0 each *state* they found none (genuinely clean). Tests: 9 synthetic + wired snapshot guard. See the Done section above + ISSUES.md. **Spawned [high] item below (extraction determinism).**
- **[DONE 2026-11-28] Make PDF text extraction deterministic (or the exec-vs-TOC choice robust to a stray "1.").** *(Discovered 2026-06-23 during P0 #2.)* Re-extracting an already-validated report with pdfplumber yields slightly different text that can re-structure to a different finding count (Cleco FA18-3 12→1, Kern FA23-10 6→5 — a spurious "1." in the exec summary wins over the TOC fallback). So a blind whole-corpus `extract`+`structure` silently drifts validated reports; today the rule is **re-structure targeted ids only**. Fix the nondeterminism (pin extractor behavior) or make `structure_report`'s exec-summary-vs-TOC preference robust to a single stray leading number, so a full rebuild is safe and reproducible. Resolved for the reproduced cases by sequential/count-gated parsing and targeted overwrite safeguards; independent Cleco extraction matched, and its reviewed 12/59 correction was promoted. Kern is five findings plus one Other Matter. Cross-library-version extraction identity is not claimed. Guard: `tests/test_structure.py::test_committed_ferc_finding_counts_match_snapshot`. → *Pipeline & data*
- **[OLD — superseded by the DONE above] Recover findings from the 26 zero-finding reports.** A corpus audit (2026-05-31) found **26 of 120 reports (22%) structure to 0 findings** despite being born-digital and text-extractable. The site now renders an honest *"No findings extracted — read the source PDF"* state on these (so they no longer look like broken empty cards); **this item recovers the underlying data**, which is the whole "more documents" lever now that FERC has published no new audits since Sept 2025 (re-verified 2026-05-25). Two tracks, **both gated by a no-regression snapshot test** of current per-report finding counts so the 42 validated reports cannot break (the documented overfit trap: Cleco 12→1, MISO 3→7):
    1. **~15 FY2014-2018 (backfill) reports** (e.g. CAISO PA17-3 — has 5 findings, PacifiCorp FA16-4, Dominion FA15-16). Older format: combined "Summary of **Compliance** Findings and Other Matter" exec-summary + `(cid:9)` tab-leader TOCs, vs the 2019+ "Summary of **Noncompliance** Findings" + dotted-leader layout. Add a **separate** `structure_report_legacy()` path in `pipeline/structure.py`, selected by docket era, that **cannot alter** the validated 2019+ output. ~half of these are genuinely brief/clean small-entity letters (expected 0).
    2. **~11 live 2019+ reports** — *newly identified*, not previously documented: e.g. **SDG&E FA19-3 (85pp)**, **WEC Business Services FA21-2 (65pp)**, National Grid USA (53pp), NYISO PA19-1, MidAmerican FA19-2 (full list in [ISSUES.md](ISSUES.md)). These share the validated path, so fixing them is regression-prone — extend header/TOC variants **additively** and re-validate against the snapshot. The large ones near-certainly contain findings.
  - **Re-run:** eLibrary is reachable from here (filelist `GET` → 200), so re-fetch the 26 PDFs (`pipeline/fetch.py`, cached/idempotent, 2 s rate-limit) → `extract` → `structure` → `patterns` → `build`. Keep the seed and baked `docs/data/*.json` in the **same** commit ([AGENTS.md](AGENTS.md)).
- **[done] Process the full corpus — all forms, all years.** Every report — electric (Form 1), gas (Form 2), oil (Form 6), FA + PA — is extracted → structured → mined. FY2014-2018 (49 reports) were backfilled from a Wayback /audits snapshot via `pipeline.backfill` (ferc.gov-origin only); the live page covers 2019+.
- **[med] Improve `_body_summary` precision.** For TOC-fallback reports it occasionally grabs a nearby regulatory citation instead of the finding's opening sentence (titles that recur in cited orders). Anchor more tightly on the section heading.
- **[low] Handle remaining no-TOC report formats.** A few reports lack a parseable TOC "Findings and Recommendations" block (different wording) and show 0 findings even if they have some.
- **[high] OCR fallback for scanned reports.** Born-digital PDFs extract cleanly with pdfplumber/PyMuPDF. Older/scanned reports need real OCR. Add a tesseract-based fallback (`brew install tesseract` + `pytesseract`) behind an `--ocr` flag. **Run the security sweep before installing.** Pages under `MIN_TEXT_CHARS_PER_PAGE` are already flagged as image-only.
- **[med] Incremental listing refresh.** Re-capture `/audits` and append only new reports (idempotent by docket number).
- **[done] eLibrary docket resolution.** Backfill resolves docket → accession via the eLibrary Docket Search API, then downloads via the existing DownloadPDF path (`pipeline/backfill.py`; recipe in ISSUES.md).
- **[high] Detailed-section (Section IV) parsing → dollar impacts.** *(promoted from med — policy 2026-06-01: the single most decision-relevant fact an audit yields is "$X disallowed / refunded to customers," and the site currently surfaces **zero dollars** despite 1,000+ "refund" mentions in the corpus.)* v1 parses the Executive Summary (clean + consistent). The *detailed* findings carry dollar impacts, CFR / USofA-account citations, and "Pertinent Guidance" — extract these into `amount_usd`, `regulations[]`, and richer per-finding text. Inputs aren't committed (`data/raw/` PDFs + `data/processed/*/text.json` are gitignored, regenerable), so it's a **re-fetch → re-extract → parse-detailed-section** pass on the same idempotent path as the 26-report recovery — not a local-only job. The structured `report.json` (committed) is findings-only.
- **[med] Capture the company-response section.** Each report ends with the audited entity's response (agree/disagree + remediation plan). Parse it onto each report/finding.
- **[done] Listing freshness vs. live.** Re-checked the live /audits page via a real browser on 2026-05-25 — byte-identical to the 2026-02-03 snapshot (no audits issued since Sept 2025). Re-run when FERC publishes new reports (incremental by accession).
- **[low] Multi-docket reports.** The listing parser captures one docket per report; some reports cite several. Handle the multi-docket case.
- **[low] Pull related Commission orders.** Audit reports cite related orders; fetch and cross-reference them.

## Analysis

- **[done] Audit-type facet (FA vs PA).** Two types per FERC: **FA = Financial Audit**, **PA = Non-Financial Audit** (compliance/operational). Derived from the docket prefix; shipped as `audit_type` + a site filter.
- **[done] Form/industry mix → broad explorer.** Decision: keep the broad explorer covering electric (Form 1), gas (Form 2) and oil (Form 6) rather than scoping to Form 1 only. Industry is parsed and shipped as a site filter (Electric / Gas / Oil).
- **[low] FERC-form facet lists incidentally-cited forms.** `detect_forms()` captures every "FERC Form No. X" mention, so the site's Form filter shows forms a report merely *cites* (No. 549, 552, 714, …) next to the audited form — noisy and a bit confusing. Distinguish the report's primary/audited form from cited forms and facet on the former.
- **[done] Finding taxonomy + ratepayer-harm axis.** Shipped 2026-06-01 (commits e212be1, dc5de5e). Every finding is tagged with its `themes` (the existing keyword rules, now baked per-finding) and a `cost_to_customers` flag; reports carry the union + an OR flag. Site: per-finding theme chips + an amber "Cost to customers" badge, and a "Ratepayer impact" filter (69/120 reports, 207/602 findings). The harm axis is a conservative curated subset in `patterns.py` (`RATEPAYER_HARM_THEMES`): below-the-line, membership dues, affiliate, depreciation, AFUDC, cost-of-service. *(Excess-ADIT isn't a theme yet — a future THEME_RULES entry could add it.)*
- **[done] Cross-report trend charts.** Shipped 2026-06-01 (commit c6d239e): a "How the corpus breaks down" section charting reports by year issued, by industry, and by function — vanilla CSS bars over the baked aggregates, no deps, responsive + reduced-motion-safe. *(Per-company chart not done; low-value follow-up.)*
- **[low] Recommendation-outcome tracking.** Did the company implement the recommendation? (Annual Reports on Enforcement note status.)
- **[low] Technology/asset tag (nuclear, hydro, storage, RTO/ISO) — NOT a new sector.** Q raised 2026-06-07: should sectors expand to nuclear/batteries? **No** — `industry` tracks the FERC accounting *form* (1→electric, 2→gas, 6→oil), and nuclear/hydro/storage/solar/wind are *generation technologies within electric*, not FERC audit categories (FERC audits the Form-1 filer's books/tariff; reactor safety is NRC). Confirmed in-corpus: scanning all 120 audit captions returns **0** nuclear/battery/solar/wind, **6** RTO/ISO (MISO, PJM, NYISO, CAISO, ISO-NE — all Form 1 → electric), **16** pipeline. So a generation-technology *sector* would have ~no signal and isn't source-grounded. The legitimate version is a **secondary asset/entity tag** (RTO-ISO vs vertically-integrated vs transmission-only; nuclear/hydro *only if* the audit text names it verbatim) layered on the existing `functions` facet (generation/transmission/distribution) — keyword-derived like `themes`, never LLM-judged. Weak caption signal means it needs full-text scanning; low priority.
- **[low] Reclassify the 3 `industry: unknown` FERC audits.** Emera Maine (PA15-4, an electric transmission utility), Cargill (FA14-6) and Occidental Energy Marketing (FA14-8) — the latter two are market-based-rate power/commodity **marketers** that don't file a clean Form 1/2/6, so `primary_industry()` scores 0. They're FERC electric-jurisdiction MBR sellers; either add an MBR-seller signal to `forms._INDUSTRY_SIGNALS["electric"]` or relabel the bucket "electric (power marketer)" so the UI doesn't show a bare "unknown."
- **[med] Full-text search across report bodies.** v1 search covers titles/summaries; index the full extracted text for deeper queries.
- **[high] Ratepayer-impact lens — dollar magnitude.** *(promoted from low — policy 2026-06-01. **Count-based half shipped** 2026-06-01: the "Cost to customers" filter + badge + a 69/120-report stat — see Finding taxonomy above. This item is now the **$ magnitude**.)* Once `amount_usd` is extracted (Section IV parsing), sum quantified impacts by theme / company / year and lead with a headline stat — e.g. *"$X improperly recovered from customers 2014–2025; $Y of it below-the-line lobbying/charity/dues."* Turns the count into a quantified over-recovery dataset — the one affordability story this corpus can actually tell. Depends on Section IV parsing above.
- **[med] Interconnection & transparency facet.** *(policy 2026-06-01.)* 27 findings touch interconnection — but as *transparency-posting* compliance ("Posting of Generator Interconnection Study Times," capability info, short-circuit data), **not** queue speed or interconnection cost. Tag + facet them so the narrow question *"do utilities even comply with the postings meant to support interconnection?"* is answerable. Honest ceiling: says nothing about how fast anyone connects.
- **[med] Filtered CSV export + stable per-report cite URLs.** *(policy 2026-06-01: analysts cite and re-analyze.)* Let a user download the currently-filtered finding set as CSV, and give each report a stable anchor/URL to cite. Pure presentation over the already-baked `docs/data/*.json`; pairs with the `[low]` per-report markdown pages under LLM-readability.

## The bigger vision

- **[high] "Audit-my-document" mode.** The longer-term goal: feed in an application/filing and flag likely issues using the pattern library mined from historical audits. v1 builds that library; this feature consumes it.
- **[med] Ingest the underlying FERC Form 1 financial data (via PUDL).** The audits scrutinize the *numbers* in Form 1/2/6. FERC publishes that data in formats needing special software — Visual FoxPro `.DBF` (1994–2020) and XBRL (2021+) — painful on macOS. Use **PUDL** (catalystcoop, pip-installable, SQLite/Parquet output) to ingest it with **no FERC installer**, then cross-reference audit findings against the reported figures.
- **[high] New collection: FERC Office of Enforcement actions (the real "other type of FERC stuff").** *(Q raised 2026-06-07: are there FERC categories beyond electric/gas/oil audits?)* The honest answer to "what else does FERC produce that flags noncompliance" isn't a new *sector* — it's a new *document type*: **OE civil-penalty settlements, Show Cause orders, market-manipulation cases, and self-reports** (the annual *Report on Enforcement* + the underlying eLibrary issuances). This is the most mission-aligned expansion — literally "issues a FERC regulator raised," complementing the audit pattern library — and it's where technology-specific matters (a battery/storage market-manipulation case, a nuclear cost dispute) would actually surface. Fits the existing multi-collection model (a 4th tab, metadata-only "Listed for reference", same `pipeline/sources.py` + eLibrary `AdvancedSearch` discovery). Adjacent but lower-priority cousins: **NERC reliability Notices of Penalty** (NERC-authored, filed at FERC) and **hydropower (Part I) license-compliance** matters (Office of Energy Projects, not DAA audits — niche).
- **[high — large] Second module: forward-looking FERC dockets (not audits).** *(policy 2026-06-01: the audit corpus is **silent** on load growth, data centers, co-location and queue/speed.)* Those decisions live in *proceedings*, not audits — Order 2023 (interconnection queue reform), Order 1920 (long-term transmission planning), large-load / co-location dockets (e.g. the PJM–Susquehanna/AWS ISA proceeding), data-center tariff filings. A **separate** module that ingests those eLibrary dockets, **not** a tweak to the Audit Explorer (the audit pattern-library doesn't transfer). Big scope; fits the multi-module north star.

## Competitive analysis & improvement themes

- **[med] Learn from similar regulatory/audit document projects.** *(Added 2026-06-07.)* Research identified 8 comparable public-interest tools (see [About — Related Projects](docs/about.md#related-projects)): PUDL (energy data integration), FERC eLibrary (official archive), ProPublica Data Store (curated datasets), LegiScan (legislative tracking), Ballotpedia (agency reference), State PUCs (fragmented filing centers), InvestigateWest (investigative journalism). Key improvement themes to extract:
    - **Multi-source corpus integration** — PUDL's approach to unifying data from multiple agencies (like our planned FERC + state PUC + prudence expansion) — how they handle schema mismatch, update cycles, deduplication.
    - **Narrative accessibility** — ProPublica + InvestigateWest's story-first framing (connect findings to impact, not just metrics); apply to our findings summary cards.
    - **Investigative scaffolding** — how journalism-backed tools guide users from a pattern to deeper investigation (bill tracking, donor links, related cases). Our "audit-my-document" feature needs this.
    - **API + machine-readability** — PUDL's Python API + llms.txt sufficiency; is there a programmatic access pattern users expect?
    - **State/regional expansion** — how state PUC centers fragment access; our metadata-only multi-state expansion should learn from their access patterns + pain points.
    - **Update discipline** — PUDL's quarterly cadence + FERC's real-time + legiScan's live polling. Our refresh strategy (FERC dormant since Sept 2025; state runs ad-hoc) should be documented with expectations.
    - **Visualization & trends** — how these tools rank/chart (ProPublica's explainers, Ballotpedia's tables). Our trends band is a start; deepen with narrative context.
- **[low] Cite inspiration in About + footer.** Link [About — Related Projects](docs/about.md#related-projects) from the footer, so users see the ecosystem. Not a competing list, but an honest "if you want more context, also read X."

---

## Design / UI — theme variants to A/B (user wants to test which sticks)

- **[✅ PHASE 1 DONE 2026-07-16 — `c498b53`] Analyst-grade UX spec, Phase 1: analyst quick wins + perf floor + entry layer.** Shipped: **B2** payload split — `reports_index.json` (card/filter fields + `rec_count`/`amount_max` rollups) + lazy per-collection `findings_<collection>.json`; first-paint data **1.96 MB → 295 KB raw** (index 241 KB / 25 KB gz), losslessly reversible (`split_reports`/`merge_split` + a corpus round-trip parity test); stale 3.4 MB `reports_pre_cost_extraction.json` deleted. **B1** 20-card IntersectionObserver paging + threads built on first expand only. **A2** card scent (mechanical subject, 3 theme chips +N, report $ pill, amber harm tick) and the **F2** "0 recs" fix. **E1** hero search + mechanically-derived corpus trust line (`meta.jurisdictions_covered` added to the bake), year presets anchored on the corpus's newest year, "See an issue? Report it". **A3** sort, **A11** 150 ms debounce, **B3** phone bottom bar + tablet left panel + wrap/date fixes, **B4** pill sizing + retry states. 188 tests pass. **Still open from the spec:** Phase 2 (identity), Phase 3 (permalinks/ledger/lenses/data page/feeds), Phase 4 (dollar lens/Edition briefing). Deferred decision: `cross_links.json` (363 KB, still baked, still consumed by nothing) — surface it in the A4 company lens or stop shipping it.
- **[high — SPEC READY 2026-07-16; Phase 1 shipped, Phases 2–4 open] Analyst-grade UX, interaction model & visual identity refresh.** Full spec: [docs/analyst-ux-identity-spec.md](docs/analyst-ux-identity-spec.md). Evaluated the live site at 375/768/1280px from two personas (FERC/regulatory analyst; general energy-sector reader), mined LBNL EMP (emp.lbl.gov) data-product conventions, and ran a comparative CTA/flow/JTBD study of ten enforcement & civic-data explorers (Violation Tracker, EPA ECHO, SEC EDGAR FTS, OSHA/DOL, FERC eLibrary as the pain baseline, ProPublica Nonprofit Explorer, CourtListener/RECAP, LegiScan, OpenSecrets, PUDL) — distilled into an 11-job JTBD map (§1.1), six core flows with acceptance tests (Part E2: orient, research-a-pattern, background-a-company, cite-&-share, take-the-data, monitor), and a per-surface CTA system (Part E1: hero search + corpus trust line, question-card router, source-triplet thread CTAs, "Get the data"/"About the data"/"What's new" nav, RSS follow CTAs; hard rules: no login walls, no export gates, no multi-field entry forms). 15 current-state findings (F1–F15), the load-bearing ones: collapsed cards carry no information scent (no subject/themes/$); the "0 recs" pill misreads as "no recommendations"; no shareable URL state/permalinks; whole-corpus DOM render janks scrolling; reports.json (1.9 MB raw) is the first-paint payload; stale 3.4 MB `reports_pre_cost_extraction.json` + unconsumed `cross_links.json` ship in docs/data; no sort, no compact ledger view, no company lens; identity reads generic-AI-pastel and rec-blue collides with brand periwinkle. Spec keeps periwinkle as anchor and derives the full palette by hue relationships (finding=near-complement amber, rec=split-complement teal, categorical wheel for charts), system-stack typography with mono dockets + serif finding titles, "stamp" pills, ledger surfaces. 4 phases with acceptance criteria; Phase 4 (dollar lens, annual Edition briefing) gated on the amounts scale-out (P1 #4). Absorbs/updates existing items: filtered CSV export + stable cite URLs, doc-type facet insight, per-report pages, accessibility/Lighthouse pass, "editorial + periwinkle" variant (this spec IS that variant, applied as default).
- **[high — NEXT] Analyst-UX spec Phase 3, remainder: A7 · A10 · E1 CTA build-out.** Shipped so far: A1 permalinks (`34d42ff`), A5 theme panel + A4 company lens (`69afe96`), A3 ledger (`f2bbb0f`). **Left:** **A7** a `data.html` access-mode matrix (bulk JSON / CSV / llms.txt / per-record), a data dictionary covering every `findings.csv` column, suggested citation, and a changelog; plus a **filtered** CSV export in the toolbar (export what you're looking at, not the whole corpus — the Violation Tracker pattern). **A10** `feed.xml` (global + per-collection + per-company) from `build.py`, with **stable GUIDs** (the report id, never a hash of mutable fields) — the no-account monitoring path. **E1** slim header nav (Get the data · About the data · What's new — provenance-as-navigation), and the OpenSecrets-style question-card router ("Has my utility been audited?" → Search by company). Acceptance for each is in the spec's Phase 3 block; flows F-B…F-F have interaction budgets to meet.
- **[high — needs maintainer, blocks nothing] Phase 2 identity: the "doesn't feel like Claude" sign-off.** The palette/type/surface work is built, verified and committed (`e17f01a`); the one acceptance criterion left is a human aesthetic read, which the spec explicitly reserves. Before/after screenshots at 375/768/1280 × light/dark were produced. If the answer is "still too soft", the two levers are (a) C2's deferred self-hosted serif (~35 KB Source Serif subset, behind a measured before/after — the decision gate is written and untriggered), and (b) pushing the surface further toward ledger.
- **[✅ PHASE 2 BUILT 2026-07-16 — needs the user's visual sign-off] Analyst-UX spec Phase 2: "public record, periwinkle" identity.** C1 palette derived by hue relationship from the periwinkle anchor (finding = near-complement ochre, rec = split-complement **teal** — retires the 212° steel blue that read as brand at dot size (F15); new `--rule`, `--cat-1…5`, `--on-accent`, `--on-status` tokens). C2: serif finding titles, mono dockets/$ figures, uppercase eyebrows. C3: hairlines over boxes, radius 12→8, no resting shadow, **stamps** replacing pastel pills (outline default; only the two semantic states fill), square monogram replacing the circle avatar, categorical chart bars. **`tests/test_palette.py` is the new durable guard** (+42 tests → 230): WCAG ≥4.5:1 on every text/bg pair in both themes, no hardcoded hex outside `:root`, ≥45° semantic-vs-brand hue distance. It immediately caught a **pre-existing dark-mode bug** (white on light-periwinkle `.pill.solid`/skip-link = 2.73:1) and that the spec's own `#A8690A` amber missed AA at 4.48:1. **Open:** the user's "doesn't feel like Claude" check — before/after screenshots at 375/768/1280 × light/dark. C2's self-hosted-serif gate remains deferred (not triggered).
- **[med] Filter-chip touch targets miss the 44px floor (fold into the spec's Phase-2 B4 a11y pass).** CLAUDE.md calls ≥44px "non-negotiable on touch devices", but `.filter-chip` is ~28px and `.preset-chip` ~32px, and both live inside the mobile bottom-sheet / tablet slide-in — finger-only surfaces. Pre-existing for `.filter-chip` (Phase 1 only added `.preset-chip` alongside it at the same scale, and raised `.sort-select` to 44px across the whole ≤1023px touch band). Fixing chips in isolation would leave them visually inconsistent with the pill scale, so do it with B4's pill-size/contrast pass, not before. Caught by code review of the Phase-1 diff (2026-07-16).
- **[med] Wave-style threaded theme.** Google Wave inspiration: findings as threaded/conversational items with an inbox-like reading flow. Swappable.
- **[med] Editorial + periwinkle theme.** Restrained FT/ProPublica public-record look, periwinkle accents. Swappable.
- **[low] Runtime theme switcher.** Toggle Plus-stream / Wave-threaded / Editorial to decide which the user prefers (chosen v1 = Plus-stream).
- **[done] Verify the mobile layout visually.** Confirmed at **375px** on 2026-05-31 via the Preview MCP — single-column, collapsed how-to, KPI + Top-patterns **horizontal scroll-snap** rails, bottom-sheet filters. Shipped with the trends/clarity/mobile redesign.
- **[low] "Compare two reports" view.** Side-by-side findings/themes for two selected reports.

## Quality & testing

- **[low] Reusable `verify-by-download` helper (kill the throwaway verify scripts).** *(Added 2026-06-22 — the "fix" for the exit-144 "Download + verify page 1" failed task.)* Source verification is currently ad-hoc one-off scripts that **block-buffer stdout and have no size cap**, so a large-PDF download looks like a hang and gets `pkill`-ed (exit 144 — what the screenshot showed). Wrap the proven pattern — streaming `requests.get` + ~45 MB cap + `%PDF-` magic check + `fitz` page-1 caption + `page_count`, with `flush=True`/`python3 -u` — into a committed `scripts/verify_pdf_url.py` or a `python3 -m pipeline.sources --check-url <url>` flag, so checking a candidate source is one repeatable, non-hanging command. The pattern is already documented in the `refresh-ferc-data` skill and `docs/data-sources.md`; this just makes it a tool. Pairs with the existing `pipeline.verify_sources` sweep (that checks *seeded* records; this checks a URL *before* seeding).
- **[med] Listing↔PDF integrity check.** A test/CLI confirming every `listing.json` entry resolves to a downloadable PDF — catches eLibrary API changes early.
- **[low] Accessibility / Lighthouse pass.** Audit contrast, focus order, and performance once the site is deployed.

## LLM-readability (llms.txt)

- **[med] Absolute URLs in llms.txt once a deploy domain exists.** `llms.txt`/`llms-full.txt` currently use site-root-relative links (no domain fixed yet). The llmstxt.org convention prefers absolute URLs for portability — switch when the GitHub Pages URL is known (thread it through `pipeline/llmstxt.py`).
- **[low] Per-report markdown pages + an llms.txt link section to them.** Static `report/<id>.md` pages would give LLMs (and humans) stable per-report URLs to cite.

## Infra

- **[done] GitHub Pages deploy.** `.github/workflows/deploy.yml` publishes `docs/` to Pages on push to `main`. Repo: github.com/pranava0x0/FERCforms. (Next: revisit absolute llms.txt URLs now that the domain is known — pranava0x0.github.io/FERCforms.)

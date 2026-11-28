# Virginia and South Carolina: source depth and recurring issues

Captured November 28, 2026. This is a source-grounded research note, not a set of machine-extracted audit findings or a statement that any past ruling controls a future case. The additions are 16 metadata-only documents: 10 Virginia SCC documents for Dominion and Appalachian Power, and six South Carolina PSC documents for Duke Energy Progress, Dominion Energy South Carolina and Duke Energy Carolinas. Virginia grows from seven to 17 held documents; South Carolina grows from seven to 13. Each new PDF returned HTTP 200 using the pipeline User-Agent, passed the `%PDF-` check, and had pages 1–3 read to verify its caption, docket, utility, public version and date. PDFs and page text are cached locally; strict seeds and `report.json` records are the reproducible inputs.

`data/topic_evidence_curated.json` contains 23 curated, page-cited paragraphs for the topic-evidence pipeline. Their themes are reading aids. A staff recommendation, applicant proposal, or quotation of a position inside an order is not automatically an adopted commission determination. The new records remain `structured:false` with no audit findings.

## Why these two states

Virginia is the requested jurisdiction. Its SCC materials supply related documents at different procedural stages: public staff testimony, final rate and financing orders, and a current notice-and-comment proceeding. Two utility systems permit comparisons rather than treating one utility's tariff as statewide practice.

South Carolina has accessible docket pages with direct government-hosted PDFs. Its three annual electric fuel reviews permit comparisons across utilities and across the already-held 2024 cycle and newly captured 2025 cycle. The final orders also contain useful billing-correction and reporting obligations that generic fuel metadata misses.

## Virginia: what to examine before the next case

| Recurring issue | Evidence and distinction | Concrete review question |
| --- | --- | --- |
| Large-load cost allocation and cost shifting | Dominion's July 31, 2026 Rider T1 final order, PUR-2026-00056, PDF pp. 6–13, approves amended allocation assumptions and directs a further line-extension-policy filing. APCo's June 1, 2026 final order, PUR-2025-00057, PDF pp. 6–9, addresses minimum billing demand, collateral, contract length and exit fees. Staff's earlier July 25, 2025 report, PDF pp. 2–3 and 10–14, is a recommendation-stage source, not the final tariff. | Does the filing identify which customer causes each investment, explain forecast and minimum-demand assumptions, and reconcile collateral, exit fees and contributions without collecting the same risk twice? |
| Current proposal versus adopted rule | Dominion's November 24, 2026 notice-and-comment order in PUR-2026-00131, PDF pp. 1–3, describes proposed contributions for direct-connect transmission, credits for expected revenues and collateral offsets. It provides for investigation and comments. It does not approve those proposed amendments. | Which provisions are already effective, which are newly proposed, and which remain open for review? |
| Fuel/base-rate recovery boundary | Dominion's February 3, 2026 fuel-factor order, PUR-2025-00059, PDF pp. 7–9, retains purchased-capacity recovery in base rates. It does not disallow must-run or coal-contract costs in that order; it directs reasons for future must-run decisions and continues the matter pending audit of actual fuel expenses. Public combined staff testimony of July 30, 2025 spans PUR-2025-00058 and PUR-2025-00059. | Are capacity, energy, prior-period deferrals and base-rate recovery kept separate? Does the next initial filing explain must-run decisions and distinguish an allegation of imprudence from an actual disallowance? |
| Grid benefit attribution and continuing prudence review | APCo's January 15, 2026 grid-transformation final order, PUR-2025-00098, PDF pp. 4–8, adopts a report supporting selected projects, denying three new substation projects without prejudice, and approving Year 1 cost deferral for selected projects. PDF pp. 5–6 require separation of vegetation-program and grid-plan benefits. PDF p. 8 states project approval does not automatically approve future cost overruns. The September 17, 2025 public staff testimony, PDF p. 4, discusses project-level cost-benefit analysis and allocation of benefits among customer classes. | Are reliability benefits measured by project, using suitable local assumptions, and separated from overlapping vegetation programs? Are overruns explained and deferral distinguished from final cost recovery? |
| Securitization with customer-benefit safeguards | APCo's November 24, 2025 financing order, PUR-2025-00116, PDF p. 7, identifies an eligible securitizable balance and requires certification of lower bill impacts and positive net present value before issuance. The source includes storm-restoration and plant balances, not just storm expenses. | Do final bond terms satisfy the order's conditions, and do base-rate reductions and securitized charges reconcile without duplicate recovery? |

Source PDFs:

- [Dominion 2026 Rider T1 final order](https://www.scc.virginia.gov/docketsearch/DOCS/8dt001%21.PDF).
- [Dominion 2026 Rider T1 public staff testimony](https://www.scc.virginia.gov/docketsearch/DOCS/8cvy01%21.PDF).
- [Dominion November 2026 notice-and-comment order](https://www.scc.virginia.gov/docketsearch/DOCS/8fy601%21.PDF).
- [Dominion February 2026 fuel-factor order](https://www.scc.virginia.gov/docketsearch/DOCS/8%40dv01%21.PDF).
- [Dominion July 2025 combined public staff testimony](https://www.scc.virginia.gov/docketsearch/DOCS/871201%21.PDF).
- [APCo large-load final order](https://www.scc.virginia.gov/docketsearch/DOCS/8chs01%21.PDF) and [staff report](https://www.scc.virginia.gov/docketsearch/DOCS/86xf01%21.PDF).
- [APCo grid-transformation final order](https://www.scc.virginia.gov/docketsearch/DOCS/8%401l01%21.PDF) and [public staff testimony](https://www.scc.virginia.gov/docketsearch/DOCS/882701%21.PDF).
- [APCo securitization financing order](https://www.scc.virginia.gov/docketsearch/DOCS/89fl01%21.PDF).

## South Carolina: what the annual fuel record adds

| Recurring issue | Evidence and distinction | Concrete review question |
| --- | --- | --- |
| Billing exemptions, refunds and corrective-action follow-through | DEP Order 2025-477, PDF pp. 11–12, addresses DERP charges on lighting accounts, refund efforts, proration, billing-system changes and reporting in the next annual review. DEC Order 2025-691, PDF pp. 31–33, discusses the related account/refund experience, automatic billing changes, standalone lighting treatment and further reporting. Staff or company evidence narrated in those paragraphs remains attributed to that speaker. | Has the utility demonstrated completion, affected-account coverage and testing of the correction, rather than merely describing a planned system change? |
| Actual, estimated and forecast periods | The final orders and ORS Thompson testimonies identify different actual periods for the three utilities. DEP testimony PDF p. 3 uses March 2024–February 2025; DESC corrected testimony PDF p. 3 uses calendar 2024; DEC testimony PDF p. 3 uses June 2024–May 2025. | Are comparisons aligned to review periods and units? Is an over/under-recovery balance being mixed with a forecast charge or a separate DERP component? |
| Fuel procurement, hedging and dispatch | DEP ORS testimony, PDF pp. 10–12, describes proposed adjustments, hedging and coal dispatch. DEC ORS testimony, PDF pp. 11–14, describes hedging, dispatch, fuel factors and quarterly forecasts. DEC's final order, PDF p. 23, adopts a forecast-reporting requirement. | Do assumptions for gas, coal, uranium and purchased power reconcile to dispatch, contracts and the proposed factor? Are forecast updates available before the next case? |
| Closed outage review versus reserved review | DESC corrected ORS testimony, PDF pp. 5–6, distinguishes reviewed outages from a still-open McMeekin outage and reserves review of operations and maintenance, capitalized costs and outage durations. Its final order discusses plant performance and audit scope. | Are unfinished outages or unavailable reports mistakenly treated as finally cleared, and are replacement-power costs tracked for later review? |
| Adjustments are not interchangeable | DESC Order 2025-242, PDF pp. 5 and 20, narrates a one-time lime-cost disallowance and a separate prior-period DERP recording correction. DEP ORS testimony, PDF p. 10, identifies two distinct recommended fuel-related adjustments. These are not a single comparable “harm” amount and are not summed. | For every amount, who proposed it, what account and period does it concern, and what did the final order actually adopt? |

Source PDFs:

- [DEP 2025 final fuel order, Order 2025-477](https://dms.psc.sc.gov/Attachments/Order/047c29a2-fbcd-45cf-9e1b-89fd8d92dfa5) and [public ORS Thompson testimony](https://dms.psc.sc.gov/Attachments/Matter/6931d1ce-2984-4f4e-9a97-1d3ef251abc2).
- [DESC 2025 final fuel order, Order 2025-242](https://dms.psc.sc.gov/Attachments/Order/fe74af96-e8b8-486b-9145-800da8bd0353) and [corrected ORS Thompson testimony](https://dms.psc.sc.gov/Attachments/Matter/cc1b2ba7-6e79-4c70-8f26-41d5da9d9c23).
- [DEC 2025 final fuel order, Order 2025-691](https://dms.psc.sc.gov/Attachments/Order/c35e8976-b61f-4637-b92a-4d94ccd37204) and [public ORS Thompson testimony](https://dms.psc.sc.gov/Attachments/Matter/9ad8d0d0-6c07-400f-9cae-35799fca8a15).

## Repeatable access recipes and stopping points

**Virginia API discovery.** The public DocketSearch application's `App/services/model.js` names `/DocketSearchAPI/breeze`. `services/searchContext.js` and `services/caseDetailsContext.js` document the requests actually used by the UI:

1. GET `https://www.scc.virginia.gov/DocketSearchAPI/breeze/CASES_ESTABDATE/GetCasesEstDate`, query `$filter=Case_Number eq 'PUR-2025-00059'`, returns the actual `MATTER_NO` (146026 for this case).
2. GET `https://www.scc.virginia.gov/DocketSearchAPI/breeze/CaseDetails/GetDocuments`, query `$filter=MATTER_NO eq 146026` and `$select=Document_Name,Date_Filed,DocID,FileName`.
3. Download the *returned* `FileName` from the application's documented `/docketsearch/DOCS/` prefix; URL-encode reserved characters such as `@`, `#`, `%`, `$` and `!`. No filename or document ID is guessed. Public versions only; never fetch a filename labeled confidential or extraordinarily sensitive.
4. Verify the actual PDF caption/date and pages 1–3. API document names are useful discovery metadata, but not a substitute for reading the source. Some returned filenames contain a whole testimony volume despite a part-specific document name.

Known case document lists used here: PUR-2025-00059 (146026), PUR-2026-00056 (146917), PUR-2026-00131 (147127), PUR-2025-00057 (146024), PUR-2025-00098 (146145), PUR-2025-00116 (146259). The seam remains productive; it is not exhausted.

**South Carolina.** Direct docket pages [2025-1-E](https://dms.psc.sc.gov/Web/Dockets/Detail/118834), [2025-2-E](https://dms.psc.sc.gov/Web/Dockets/Detail/118835) and [2025-3-E](https://dms.psc.sc.gov/Web/Dockets/Detail/118836) expose actual attachment URLs and filing dates. The final disposition is in each page's Orders table; proposed orders in the filings table must not be mistaken for final orders. Select corrected/clean or public/redacted testimony where offered. The general `/Web/Dockets/Search` route returned “Security verification failed” to scripts on this run; no challenge-solving was attempted. Use already-indexed docket pages or a real browser for new docket discovery. The three 2025 fuel cases are complete for this bounded selection, not for every witness or exhibit.

**Metadata corrections for the existing corpus.** The previously seeded VA May 12, 2025 document `85$601!.PDF` is an “ORDER ESTABLISHING 2025-2026 FUEL FACTOR PROCEEDING,” not the final fuel-factor disposition. The February 3, 2026 order added here is a distinct document. Likewise, the September 4, 2024 Rider DIST document is an “ORDER FOR NOTICE AND HEARING.” Preserve the original records and accurately label their procedural role.

## Verification and next bounded pass

Both seed files pass `SourceSeed` validation and the official-source guard. `pipeline.sources` completed sequentially: Virginia 10/10 and South Carolina 6/6, with no missing PDF and no new findings. `pipeline.verify_sources --seed va_scc_depth` and `--seed sc_psc_depth` both report zero DEAD/NON_PDF/WALLED/CHECK for the selected seed; the command's PROVEN totals also include the existing 123 FERC records. All 16 new reports validate as metadata-only with real page counts. Source validation here also includes the independent HTTP/PDF/caption checks above, not just that command's cached-page-count shortcut.

Next useful work is follow-through rather than unbounded breadth: check the next VA large-load policy disposition after the current notice-and-comment stage, compare cost-overrun reporting in APCo's next GT-RAC filing, and acquire the 2026 SC fuel-cycle documents to check the 2025 billing/refund/reporting commitments. Do not infer completion merely from a utility's description of intended corrective action. The five pre-existing untracked placeholder audit seeds were not used or validated in this work.

## Independent integration check

After the finder run, the primary agent independently re-fetched all 16 PDFs with the pipeline User-Agent. All returned HTTP 200, matched the pinned full-source SHA256, and matched their page counts; pages 1–3 were extracted again. Each canonicalized source URL appears exactly once across the full seed inventory. The durable result is `data/sources/state-depth-verification-20261128.json`. All 23 reviewed paragraphs are enforced by a corpus regression test and survive evidence regeneration.

## Agent review

Delegation fit this task: it combined open-ended discovery, two portal access mechanisms, caption verification, ingestion and source analysis while implementation proceeded separately. The local inventory was generated before discovery; every added URL came from a real search hit or regulator document list. All 16 added PDFs survived HTTP, caption and deduplication checks. The useful recurring lesson is to inspect the regulator's public app requests before declaring a portal browser-only: VA now has a documented, working API recipe. SC's newly challenged general search is recorded so the next pass does not repeatedly retry it. Token/tool usage metrics were not exposed by the agent tool, so no numeric cost estimate is invented.

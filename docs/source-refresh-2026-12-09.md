# Source refresh — December 9, 2026

Synced from main at `0cd01a9`. The refresh retains reviewed financial values and
adds two Virginia documents, ten exact annotations and seven large-load timeline
entries. The public corpus now has 529 reports; the timeline has 23 entries from
ten documents. South Carolina access checks remain incomplete.

| Source | Result and scope |
| --- | --- |
| FERC Form 1 dataset 44 | Fresh December 9 publisher export; all 18,670 held transmission-addition facts and 26 columns match the JSON API across 187 pages. Financial values are unchanged. This does not validate every Form 1 schedule or utilities’ accounting. |
| EIA GDPDIUS | Fresh numeric API replay matches 15 annual values and their 60 quarterly inputs. Existing values and original capture dates retained. |
| Completed transmission mileage | All 16 pinned official PDFs match recorded hashes and the published series. |
| BAAJA | Three pinned official sources and 20 exact excerpts pass. This is not an exhaustive search for later amendments or implementing rules. The introduced technical proposal remains distinct from enacted text. |
| Virginia large-load evidence | Five held PDFs and two newly added PDFs match fresh downloads. All 61 annotations across the 36-document VA/SC case brief pass local page/hash verification. |
| South Carolina large-load evidence | Three held PDF requests and the generic-docket lookup timed out. Prior verified bytes and quotations are retained. No source change or absence of later orders is inferred. |

The added [application](https://www.scc.virginia.gov/docketsearch/DOCS/8ffx01%21.PDF)
was filed October 29, 2026. Physical pages 25–27 contain proposed CIAC, collateral,
revenue-credit, allocation, true-up and applicability terms. The new filing's
effective date is literally `XX-XX-XX`; every proposed entry remains a request,
without adoption or a scheduled effective date. Relevant scope and exceptions are
included as context. The August 25
[order](https://www.scc.virginia.gov/docketsearch/DOCS/8%237%2501%21.PDF)
establishes the docket and continues the matter; it does not adopt the application.

These passages improve the evidence available for a BAAJA cost-allocation reading
tool. Current tariffs, site-specific costs, security and applicability evidence
are still needed for project-level assessments. See the updated
[tool assessment](baaja-tool-assessment.md) and [source methodology](large-load-methodology.md).

Refreshes use the existing bounded API/download scripts and caches. The reviewed
seed and discovery receipt permit deterministic replay without re-reading the
whole corpus. The new source hashes, independent download checks and failed SC
endpoints are recorded in `data/sources/*20261209.json`; the full Form 1 receipt
is `data/transmission/form1_validation.json`. Resume points are in
`data/ingest_manifest.jsonl`. Follow [REFRESH.md](../REFRESH.md) for commands.

Next expansion: revisit the named SC endpoints when accessible, watch
PUR-2026-00131 for final orders and compliance tariffs, and discover any later
official BAAJA implementation documents. None of those gaps is closed by this
refresh.

Local verification: 539 unit/data tests passed, ten skipped; 14 focused browser
checks passed, including proposal context and date cutoffs at 375, 768 and 1280px.
The public build, pattern generation and CSV export completed. Existing report
records did not change; only the two reviewed metadata records were added.
Full browser-suite and independent review results are recorded on the pull request.

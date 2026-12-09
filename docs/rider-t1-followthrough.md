# Virginia follow-through: tariffs, workpapers and coordination

Reviewed December 9, 2026. [Reproduced allocation table](rider-t1-workpaper.md) ·
[Numeric JSON](data/rider_t1_allocation.json) · [Large-load timeline](large-load.html)

Three new public Virginia SCC records extend the earlier evidence. All remain
metadata-only reports; separately verified passages are reading aids. The public
corpus has 532 reports, and the VA/SC case brief has 39 documents and 64 annotations.
The timeline has 24 entries from eleven documents.

| Record | What it establishes in this collection | Limit |
| --- | --- | --- |
| [August 11 Rider T1 filing and workpapers](https://www.scc.virginia.gov/docketsearch/DOCS/8dy101%21.PDF) | Filing date on physical pp. 1–2; forecast customer-class allocation on p. 10; tariff sheet on p. 4. | Forecast revenue requirements and recovery factors are not actual project spend, data-center costs or incremental tariff charges. |
| [August 12 staff acknowledgment and stamped tariff](https://www.scc.virginia.gov/docketsearch/DOCS/8dyt01%21.PDF) | Staff's letter states the sheet is effective for usage on and after September 1, 2026; p. 3 carries the stamped tariff. | An acknowledgment is not relabeled as a new commission approval. This historical Rider T1 sheet does not establish adoption of the later direct-connect proposal or today's tariff. |
| [November 30 coordination status](https://www.scc.virginia.gov/docketsearch/DOCS/8g0r01%21.PDF) | On p. 5 Dominion anticipates continued coordination toward potential agreements to present to FERC after resolution of the matter. | This is a party position, not an executed agreement or commission determination. |

The numeric parser handles only the reviewed page-10 format: caption/document ID,
period, seven named classes in order, printed totals and five numeric columns.
The source PDF hash and page count must match the reviewed receipt. Layout drift,
unknown rows, missing totals or arithmetic outside displayed precision stop output.
No findings parser is applied to the legal documents. Rotated/poor text on physical
pages 15–16 is excluded from numeric extraction.

The seven allocations reproduce the printed $1,538,974,037 jurisdictional revenue
requirement to displayed precision. Summed class amounts exceed the printed total
by $1; summed forecast kWh are 1 below the printed total; allocation factors sum
0.00000001 above the printed factor. All differences remain visible. Compatibility
with rounding does not establish the accuracy of forecasts or cost allocation.

## Repeatable commands

```sh
python -m pipeline.discover_state_portals discover --state VA --target PUR-2026-00056 --match 'Compliance|Tariff|Order' --limit 3 --output data/sources/va-rider-t1-next.json
python -m pipeline.discover_state_portals discover --state VA --target PUR-2026-00131 --match 'Status Update|Final Order|Compliance|Tariff' --limit 2 --output data/sources/va-direct-connect-next.json
python -m pipeline.rider_t1 --live
python -m pipeline.caseprep --verify
```

The first query is limited to three new candidates; it is not a complete filing
inventory. The October 1 ODEC participation motion was inspected but not ingested
because this expansion targets tariff and allocation evidence. The second API
response yielded the November 30 status filing and no matching final disposition
or compliance tariff; that bounded result is not proof that none exists elsewhere.

`pipeline.rider_t1 --live` sequentially re-fetches the three pinned PDFs, validates
their reviewed hashes and page counts, and checkpoints each result in the ingest
logs and `data/sources/rider-t1-verification.json`. Changed/inaccessible sources stop
publication and leave previous source/output bytes intact. A missing local cache
can be populated only after the pinned hash matches. Without `--live`, the command
reproduces the numeric JSON and this table's companion Markdown from cached bytes.

All three added PDFs and eight Virginia timeline sources matched fresh downloads.
South Carolina's three held PDFs and generic-docket lookup still timed out in this follow-up; prior verified evidence remains intact. The
bounded FERC/DOE/EIA/Federal Register web searches returned no relevant new BAAJA
implementation document; this is a search observation, not a complete rulemaking
inventory. Search scope and API receipts remain in `data/sources/`.

## Next tools and required evidence

- **Rate-design bridge:** reconcile total A4 recovery factors, base transmission
  rates and incremental Rider T1 charges. Requires a validated rotated-table or
  official spreadsheet extraction for pp. 15–16 and all unit/footnote mappings.
  Do not multiply the page-10 recovery factor by a customer's usage as a bill.
- **Forecast versus actual load:** compare these forecast classes with official
  realized sales over the same September–August period and unchanged class scope.
  GS-4/commercial totals are not a data-center proxy.
- **Retail/wholesale agreement tracker:** connect later final orders, compliance
  tariffs and executed FERC-filed agreements to the source chain. Keep prospective
  party statements distinct from completed agreements and federal implementation.

Local checks: 555 unit/data tests passed, ten skipped. Regressions cover changed
source bytes, wrong periods, missing/reordered classes, arithmetic mismatches,
preservation of prior output, and the distinction between staff acknowledgment,
party expectations and commission approval. Public build, patterns and CSV export
completed; three report objects were added and no existing report object changed.
Full browser-suite and independent review results are recorded on the pull request.

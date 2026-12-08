# Navigation review, 2026-12-07

A design review of the public explorer measured how many interactions it takes to reach each kind of leaf: a finding with its official source, a deep finding in an older report, a keyword match, a topic pattern, a state's documents, a company across collections, and the Transmission and Large-load pages. Measurements use `scripts/interaction_cost.py`, adapted from the interaction-cost harness in the data-center community-benefits project, at 375×812, 768×1024 and 1280×800. Raw numbers are in [navigation-review-2026-12-07.json](navigation-review-2026-12-07.json).

**Method.** Total = taps + typed queries + vertical scrolls (each 75% of the visible band, excluding the sticky header and the phone's bottom toolbar) + horizontal scrolls + page loads. Official links are checked but not followed. Before and after were measured the same day with the same script and settle time (900 ms); "before" is commit `e2412a1`.

## Shipped in this pass

| Change | Why |
| --- | --- |
| Each finding has its own **Source ↗** link | The only report-level source sat after every finding (6,865 px below finding 1 of a 7-finding report on a phone). Page numbers are shown only where a record states one. |
| The open report leads with View source / Copy citation / Copy link; **Document details** collapse to the end | The metadata grid (210–311 px) sat above finding 1. |
| Jurisdiction reads from the index record | No detail record carries `jurisdiction`, so every open report showed "Jurisdiction —" and FERC records never got the "View on eLibrary" label. |
| eLibrary's DownloadPDF address is never offered as "Read document" | It is a POST endpoint; a plain link to it does not open the document. |
| The closed filter sheet is `inert` below 1024 px | Its controls were in the tab order while hidden. |
| 44 px touch targets for filter chips and overview links below 1024 px; header links to Transmission and Large loads from 640 px | Chips measured 31 px and overview links 34 px at 768 px. |

## Before → after (mobile / tablet / desktop)

| Task | Before | After |
| --- | --- | --- |
| Read finding 1 of NiMo FA25-3 and open its source | 19 / 10 / 11 | 5 / 5 / 4 |
| Find a "membership dues" finding and its source | 15 / 9 / 10 | 11 / 7 / 7 |
| Check the page-cited quote behind the largest amount | 9 / 6 / 6 | 9 / 5 / 5 |
| Read the last finding of Georgia Power FA15-6 and its source | 16 / 9 / 10 | 16 / 9 / 9 |
| Tab presses to the first report | 76 / 77 / 75 | 14 / 17 / 77 |

First report (0), newest report's source (1), shared finding links (0), topic, state, company, Transmission and Large-load paths are unchanged. Desktop gains two Tab stops from the new header links; the filter rail still precedes the results there.

## Not yet done (recorded in BACKLOG)

1. Keep search, state and company across collections, with an "All" scope: Dominion across three collections costs 8 at every width, and all Virginia documents cost 14 / 12 / 6. Search covers only the active tab and resets on every tab switch.
2. Show which finding matched a search, with a direct link to it.
3. Make Topic a select next to State instead of a closed section and a sideways rail (16 / 6 / 4 → about 3).
4. Shorten what sits above results on phones: short tab labels (3 rows → 2), move summary numbers, trends, how-to and the coverage table to About, and drop `patterns.json` from first paint (used only for one count).
5. Put results before the filter rail in the desktop DOM (75 Tab presses).
6. One shared header and one product name across all pages. The name is a curator decision: the explorer says "FERC Audit Explorer" although most documents are state records.
7. A source column in the ledger.

**Not measured:** real devices, iOS Safari, screen readers, whether official links resolve, human reading time, and the case-brief and About pages.

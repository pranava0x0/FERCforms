# Navigation review, 2026-12-07

A design review of the public explorer measured how many interactions it takes to reach each kind of leaf: a finding with its official source, a deep finding in an older report, a keyword match, a topic pattern, a state's documents, a company across collections, and the Transmission and Large-load pages. Measurements use `scripts/interaction_cost.py`, adapted from an interaction-cost harness used in a sibling project, at 375×812, 768×1024 and 1280×800. Raw numbers are in [navigation-review-2026-12-07.json](navigation-review-2026-12-07.json).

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

## Follow-up, 2026-12-18: the three High items

Re-measured with the same script and settle time, before (`origin/main` 4e9aa03) and after on the same day. Raw numbers: [navigation-review-2026-12-18.json](navigation-review-2026-12-18.json). New task keys end in `_link`, `_select` or `_carry`; the original tasks keep their old paths so the two stay comparable. On `main` the new paths fail, because there is no match link or Topic select and a tab switch clears the search and jurisdiction.

| Change | Task | Before (mobile / tablet / desktop) | After |
| --- | --- | --- | --- |
| Search, jurisdiction and company carry across tabs; each tab shows its match count while one is active; an empty tab names the tabs that do match | Dominion across 3 collections | 8 / 8 / 8 | 4 / 4 / 4 |
| | All Virginia documents (2 collections) | 14 / 12 / 6 | 8 / 7 / 4 |
| A search names the first matching finding on the collapsed card and links to it | Membership-dues finding and its source | 11 / 7 / 7 | 6 / 4 / 4 |
| Topic select beside Jurisdiction | Membership-dues topic and first report | 16 / 6 / 4 | 8 / 5 / 2 |
| Topic list is vertical below 1024 px (names and plain counts; descriptions and bars hidden) | Same task, old path through the list | 16 / 6 / 4 | 7 / 4 / 4 |

On phones the vertical list (7) now beats the select (8), because the Filters button sits two swipes down. The old keyword path on desktop went from 7 to 8, because the match line makes each card a little taller; the new link path is 4.

**Kept:** collection keys and labels on every card; other collections' finding text loads only once a search runs; per-tab facets (year, topic, form and so on) still reset on a tab switch; topic counts are plain document counts, with the "not a finding of noncompliance" note beside the select.

**Not done:** a single "All" scope listing every collection in one stream.

## Follow-up, 2026-12-19: shorter phone header and simpler controls

At 375×812, short tab labels in three columns fit the five tabs in two rows instead of three (each still 44 px or taller). The page title is hidden visually because the header already names the site, but screen readers still read it. The trust line uses a short date. The first report moved from 491 px to 384 px (0.60 → 0.47 screens), and keyword → matched finding went from 6 to 4 steps on phones. First paint no longer requests `patterns.json`: it was used only for the document total, which is now summed from `meta.json`. The Topic dropdown now looks like Jurisdiction, with a 44 px target and a shorter caution. An empty tab reads "Nothing in this tab. Found in: …", and a tab with no matches drops its outlined count. Tablet and desktop layouts did not change.

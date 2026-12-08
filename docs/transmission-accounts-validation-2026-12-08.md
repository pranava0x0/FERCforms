# Transmission accounts and BAAJA source checkpoint

The account explorer uses the previously API-validated dataset-44 snapshot: 18,670
facts, 2,638 matching filings and 2,444 selected utility-years (234 CIDs). It adds
no inferred numeric observations. The December 4 financial capture/validation dates
remain visible; December 8 is the new view/source-assessment review date.

## Checks completed before PR review

- Full unit/data suite: 532 passed, 10 optional-cache skips. Five subsequently added
  BAAJA regressions also pass, including changed bytes, wrong physical pages,
  source-host spoofing, unknown citations and reproducible publication.
- Account browser suite: 11 checks pass. Actual Chrome covers 375×812, 768×1024 and
  1280×900, both themes, keyboard focus, touch-target height, URL state, exact
  denominator shares, negative totals, missing accounts, deferred loading, mixed
  data versions, error recovery and a delayed response after a newer selection.
- Shared palette checks pass. Mobile dark and desktop/tablet screenshots were
  inspected; chart/table overflow stays inside labeled keyboard-scrollable regions.
- Build preserves all 527 approved document records. Derived differences outside
  the new account files are generation dates only. The new exact-output regression
  checks overview/detail against the canonical financial snapshot and its hash.
- BAAJA: three official sources independently downloaded again with matching
  hashes; 20 exact excerpts verified against physical PDF pages or signing-page
  text. Captions/pages 1–3 and selected relevant provisions were read; this is not
  a full-act legal review. H.R. 11213 is a separately labeled introduced proposal.
  Canonical receipts retain original capture dates; live-check dates are in logs.

The full existing browser suite completed with 288 passes and 15 optional public-PDF
cache skips. Three added access-budget checks also pass (291 distinct browser checks
passed overall). Independent review is recorded on the PR before merge. Optional-cache
skips are not passes; financial API validation was
completed in the preceding merged work, not rerun or re-dated by this view change.

## Paths to useful information

Measured with real Chrome, after data load. Baseline is the existing transmission
page's expanded account table; the new page opens directly to account trends.
Document coordinates are actual visible table geometry, not estimates from an image.

| Viewport | Old table top (px) | New first value row (px) | Old / new scroll (px) | Utility selection (ms) |
| --- | ---: | ---: | ---: | ---: |
| 375×812 | 2605 | 1479 | 1813 / 1092 | 36 |
| 768×1024 | 1811 | 1205 | 1041 / 712 | 34 |
| 1280×900 | 1818 | 1223 | 1161 / 792 | 37 |

The former path needs one disclosure click; the new account page needs zero.
Both have one dataset-source link; the existing CSV remains one download click.
Utilities did not have an in-page drilldown before; now selection is one native
control action. Budgets: overview under 60 KB, first row above 2200 document px,
and local utility selection under 3 seconds. Measured overview: 38,713 bytes;
utility detail: 1,091,527 bytes, fetched only on selection. These are local
measurements, not hosted-network or human task-time guarantees.

## Limits retained

Account populations vary and negative additions are preserved. Shares use matched
respondents; shares across different populations cannot be added. Missing totals
exclude a utility from aggregates but do not erase its component facts in drilldown.
A zero component difference does not prove a complete filing. Later filings with
no matching facts and omitted footnotes remain source limitations.

BAAJA's proposed tools need project/tariff/site and engineering data before they can
answer the corresponding substantive questions. The six queued tools and their
source-specific acceptance gates are in [the assessment](baaja-tool-assessment.md)
and BACKLOG.md. Source refresh checks a pinned roster, not the completeness of
subsequent legislation, implementing rules or DOE/EIA releases.

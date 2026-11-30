# UAT Baseline — FERC Audit Explorer

_Created: 2026-05-31_
_Last run: 2026-11-28_

## Final state and navigation checks - November 28, 2026

The catalog now includes selected records in 36 states, DC and twelve held FERC form contexts: 443 documents, 256 verified PDFs and 2,197 passages. Four Massachusetts/Vermont orders add seven reviewed position/outcome annotations; all prior public reports and catalog entries are unchanged. [Validation](docs/state-coverage-validation-2026-11-28.md).

Both extractors passed 424 unit/data checks with 10 optional-cache skips. Browser suites passed 175 public and 97 private checks (272 total, no skips), including three new whole public inputs at all four viewports. Twenty source actions cover touch/Enter/mouse; four private return checks cover touch and history privacy. Fifty-five public-document/form replays passed; the five paired pinned-extractor cases retain the same draft and question fingerprints. The valid California PDF's CPU-limit failure was reproduced and corrected within the existing 45-second wall-clock deadline; failure diagnostics and cleanup are covered.

All five collection buttons are now visible on phones and tablets, removing sideways swipes. The first report stays 0.45-0.67 screens down. Index gzip is 43,922 bytes; the final local DNT-controlled run records 34-40 ms content readiness, ten first-party entries, one index fetch and zero full-corpus downloads. These are local DOM/payload measurements, not production transfers or physical-device results. [Measurements](docs/navigation-uat-2026-11-28.json). The earlier checkpoint below used a horizontal collection strip.

## Reports and return navigation — November 28, 2026

Reports now follow search and collection selection. Patterns, coverage, charts and help remain available in one closed disclosure. Official sources open directly from closed report cards, including when detail data cannot load. The case brief and private review have explicit explorer links; the private review also keeps an Explorer action in its sticky controls. Returning clears the packet and sends no draft, notes or referrer.

Twenty collection/viewport measurements at 375×812, 768×1024, 1280×800 and 1440×900 moved the first report from 1.04–2.04 screens down to 0.40–0.51. Report details and original sources each take one click; the case brief and return each take one navigation. All twenty source actions work without report-detail downloads. The full run passed 236 checks and exposed four offscreen return-link cases; the sticky return fix passed all seven focused navigation checks. The private-viewer rerun passed 82 checks; a California PDF parser stopped during concurrent heavy ingestion. Its isolated replay passed (27.24 seconds); resource limits remain unchanged and the failed run saved no review. The final serial run is recorded with the state expansion. Unit/data suite: 422 passed, 10 optional-cache skips.

Local DNT-controlled content readiness measured 43–91 ms before and 69–112 ms after; this is not a speed improvement or production benchmark. First-party resource entries remain 10, index fetches one, full-corpus fetches zero. Index gzip estimate grows 33,085→43,281 bytes to put official sources on closed cards. HTML/CSS/JS combined grow by under 1 KB compressed. [Measurements](docs/navigation-uat-2026-11-28.json). Browser viewport tests cover responsive layouts; physical phones/tablets and production network conditions were not tested.

## Seven-state expansion — September 24, 2026

Full suite: **375 passed, 15 skipped**, including **100 browser tests** (195.6 seconds).
After the live NY title-selector correction, **10 focused scraper/evidence checks passed**.
Fourteen added browser cases open each state's new metadata-only record at 375px and 1280px;
source links, loading, metadata-only labels and no horizontal overflow verified.
All 459 prior report objects unchanged; 14 new records bring the corpus to 473.
Repeat GA discovery: 0 new / 3 held / 0 failures; OR: 0 new / 2 held / 0 failures.
NY returned no matching final order in the sampled search results; the separately located
official order was caption/hash checked. This is not a completeness result.
PA repeat ingestion: 374 pages, 1.73 seconds, 87.3 MB peak RSS. Index gzip grew 873 bytes.
[Evidence and limitations](docs/state-expansion-2026-09-24.md).

## California expansion — September 24, 2026

Final full suite: **352 passed, 15 skipped** (uncached historical PDF/text fixtures).

Added 15 documents: state audits 92, rate cases 125, reference 87 (459 total).
All three expanded collections manually checked in the local browser: document roles, page counts,
metadata-only labels and direct document URLs. Six browser regressions cover the new audit,
application and reference report at 375px and 1280px, including horizontal overflow. Direct links
reuse existing button styles. Repeat audit discovery returned 0 candidates / 13 held / 0 failures.
Prior 444 report objects unchanged. No new findings claims or parsing were introduced.
Gzip estimates: index 26,041→26,585 bytes; state audit details 69,072→69,561;
rate-case details 23,213→23,768; reference details 4,186→4,699.
Rate-case ingest (233 pages): 34.6 seconds, 92.6 MB peak RSS; PDFs processed page-by-page.

## Earlier stocktake run — September 24, 2026

All five collection tabs checked at 1280×900 and 375×812: counts, cards, source links, desktop
Ledger, no page overflow or uncaught JavaScript errors. Full suite: **341 passed, 15 skipped**
(missing cached PDF/text fixtures). Finding permalink cold-load race fixed; regression exercises
both desktop and 375px. New data: 444 documents; FERC 126, state audits 83, prudence 29,
rate cases 122, reference 84. Hash routing, saved searches, report/finding links and lazy details
now exist. Historical June counts and “no client router” notes below are superseded.

### Performance — current baseline

About 91 KB gzip first-party runtime assets before details, 258 KB including active FERC details;
index about 25 KB gzip. Estimates from compressed local files, not measured production transfers.
Baseline local Resource Timing: 11 entries including Google Analytics and idle detail prefetch.
`reports.json` is not loaded; `reports_index.json` plus per-collection details are used. No framework
or font requests added. See [stocktake](docs/stocktake-2026-09-24.md) and its JSON measurements.

## Historical baseline — June 2026

## Project Info
- **Stack**: static vanilla HTML/CSS/JS (no framework, no build). Python CLI pipeline bakes `docs/data/*.json`.
- **Dev server**: Preview MCP, launch config `ferc-site` → `python -m http.server 8766 -d docs` (`.claude/launch.json`). Or `python -m http.server -d docs 8000`.
- **Entry point**: `docs/index.html` · logic `docs/js/app.js` · styles `docs/css/styles.css` · data `docs/data/{reports,patterns,meta}.json`.
- **Routes**: single page (the explorer). No client router.

## Critical Flows (run every time)
1. **Load** → KPIs (120 / 599 / 1505 / 13), Top-patterns band renders ranked cards, stream lists reports newest-first (Kern River, Sept 2025 first). No console errors.
2. **Pattern filter** → tap a band card (e.g. Depreciation) → stream narrows (40 reports), active chip appears, card shows `aria-pressed=true`, "Filters · 1".
3. **Active chip remove** → tap the chip's ✕ (or "Clear all") → resets to 120/599, band card un-pressed.
4. **Filter algebra** → within a group OR (Electric+Gas = 100), across groups AND (+Depreciation = 24).
5. **Empty state** → nonsense search → "No reports match…" card + "Clear filters".
6. **Zero-finding card** → open SDG&E (FA19-3) → muted "No findings extracted" pill + honest note + working eLibrary link (26 such reports).
7. **Mobile filter sheet** (≤1023px) → "Filters" opens bottom sheet; close via **backdrop tap**, **Done**, or **Escape**. (Regression guard for UAT fix below.)
8. **Theme toggle** → light/dark swap persists to `localStorage` (`ferc-theme`).

## Sections & Last Tested
| Section | Last Tested | Notes |
|---------|-------------|-------|
| Desktop (1280) | 2026-06-02 | Stable; load + pattern filter + empty state re-verified |
| Tablet (768) | 2026-05-31 | Stable; band = horizontal scroll-snap; bottom-sheet filters |
| Mobile (375) | 2026-06-02 | Stable; no horizontal overflow at 375px; dark mode renders cleanly |
| Top-patterns band | 2026-06-02 | Stable; Depreciation→40 reports, aria-pressed sync verified |
| Filters (rail + sheet) | 2026-06-02 | Empty state ("No reports match… Clear filters") verified |
| Theme toggle | 2026-06-02 | Persists (`ferc-theme`); light↔dark, `data-theme` flips |

## Known Stable Areas
Filter algebra (OR within / AND across), active chips, empty state, zero-finding rendering, default newest-first sort, theme persistence.

## Known Flaky / Unstable Areas
- None observed. (Preview MCP screenshots render blank at large scroll offsets — a tooling quirk, not a site bug; capture near scroll 0 or hide upper sections.)

## Exploration Notes
- **FERC-form facet is noisy** — lists incidentally-cited forms (No. 549/552/714…), not just the audited form. Low-pri BACKLOG item, not a UAT bug.
- The patterns band shows corpus-wide counts (not the filtered subset) by design — it's a global nav, per its heading.
- Next runs: try keyboard-only nav end-to-end; rapid pattern toggle; very long search strings; `prefers-reduced-motion`.

## Performance (audited 2026-06-02)
- **7 requests, no third-party/font/framework calls.** Wire payload ≈ **208 KB gzip** (raw ≈ 1.34 MB, 167 records): `reports.json` 1.26 MB→191 KB, `app.js` 29 KB→8.8 KB, `styles.css` 21 KB→5.2 KB, `index.html` 8.9 KB→3.1 KB, three small JSONs. GitHub Pages serves gzip, so the wire cost is fine for a data-heavy explorer. (Full repeatable procedure + baseline: the **perf-audit** skill, `.claude/skills/perf-audit/`.)
- **`reports.json` preload is correct — do NOT "fix" the `crossorigin`.** Resource Timing confirms it's fetched **once** (`initiatorType: "link"`); `app.js`'s same-origin `fetch()` reuses the preload (no double-download, no "preloaded but not used" warning). A static read of `index.html` makes the `crossorigin="anonymous"` preload look like a CORS mismatch, but the browser reuses it here — verified, leave it.
- Run perf the same way next time: serve docs, `performance.getEntriesByType('resource')` for fetch counts; `gzip -c <file> | wc -c` for wire sizes.

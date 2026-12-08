# DESIGN.md — FERC Document Analysis: Visual & UX System

> This project's design source of truth. **Part I** (the numbered sections below) is the portfolio's universal visual discipline — keep it. **Part II** ([§15, end of file](#15--ferc-document-analysis--project-identity)) is the FERC-specific identity: a **periwinkle** palette and a **Google+ "stream + threaded"** layout. When the two conflict, Part II wins for this project.
>
> [AGENTS.md](AGENTS.md) contains the engineering and agent rules. CLAUDE.md imports it.

---

## 1. Posture

Two sentences set every call below:

1. **The content is the product. Chrome earns its pixels.** Headers, filters, KPIs — anything that isn't the primary surface (map, feed, list, form, canvas) justifies itself by helping the user understand or narrow what they're looking at.
2. **Performance is a design constraint, not a follow-up.** Every "nice touch" (web font, blur, full-page animation) competes with the first paint and the 60fps pan/zoom budget. Choose perf when they conflict.

Aesthetic should follow the product. An editorial dashboard reads like the FT (serif headlines, citation footer, tabular numerals). A consumer app reads like its category (warm palette for food, dark + accent for tooling). A government data tool reads like a public record. Don't paste one product's voice onto another. Project-level `design.md` carries the *specific* visual identity; this file carries the *universal* rules every identity has to respect.

---

## 2. Typography — system stacks only by default

No web fonts unless the project specifically justifies one. A Google Fonts link costs a render-blocking RTT and ~50KB; the system stack approximates Charter / Inter / SF Mono on every target browser.

```css
--font-sans:  -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui,
              "Helvetica Neue", Arial, sans-serif;
--font-serif: "Charter", "Source Serif 4", "Source Serif Pro",
              "Iowan Old Style", "Apple Garamond", "Palatino", "Georgia",
              "Times New Roman", serif;
--font-mono:  ui-monospace, "SF Mono", "JetBrains Mono", Menlo,
              Consolas, monospace;
```

- **Serif for editorial display** (H1, hero H2, KPI numerals, verbatim quotes). Signals "this is content, not chrome."
- **Sans for body and UI** (everything else).
- **Mono for code, IDs, paths, share codes.** Anything that has to round-trip a copy/paste.
- **Tabular numerals.** `font-feature-settings: "tnum"` on `:root`. Any column of numbers (KPIs, table cells, dates, counts) lines up.

If the project genuinely needs a custom font (rare — most don't), audit the alternative system stack on target browsers before introducing a fetch.

---

## 3. Color tokens

**All colors live as CSS custom properties on `:root`, with `[data-theme="dark"]` overrides.** JS reads via `getComputedStyle()` — never hardcode a hex outside `:root`.

```css
:root {
  --bg: …;          /* page background */
  --surface: …;     /* cards, panels */
  --surface-2: …;   /* inputs, secondary surfaces */
  --border: …;
  --text: …;
  --text-muted: …;
  --accent: …;      /* primary CTA, focus ring */
}

[data-theme="dark"] {
  --bg: …;
  /* ... */
}
```

### 3.1 Semantic separation

When a project uses color to encode meaning (status, stance, category), keep *meaning* and *brand* in separate token families:

- **Brand / surface tokens** — neutral chrome (`--bg`, `--surface`, `--text`).
- **Semantic tokens** — meaning (`--status-{success,warning,error}`, `--stance-{positive,mixed,negative}`).
- **Category tokens** — distinguish without ranking (`--category-{a,b,c}`).

Never conflate them. Coloring "category" with the same palette as "status" tells the user "category A is bad," which is rarely what you mean.

### 3.2 Brand-adjacent colors are not brand colors

When showing third-party brands (companies, products, services), use **brand-adjacent but neutral** tones — desaturated versions that distinguish without implying endorsement. Using a company's actual brand color implies affiliation and invites legal questions.

### 3.3 Theme swap is JS, not filter

When users toggle light/dark, re-paint via the CSS variable swap and a JS pass over any canvas / SVG layers that read the variables. Never use `filter: brightness/contrast` on a tile pane or content layer — it recomposites every pan/zoom frame and tanks mobile perf.

---

## 4. Spacing scale

A 4 / 8 px ladder covers ~99% of cases:

`4, 6, 8, 10, 12, 14, 16, 18, 22, 24, 28, 32`

If you find yourself typing `7px` or `13px`, round to the nearest step unless you have a documented reason. A project usually doesn't need an explicit `--space-2` variable — keep values inlined until a refactor would actually save more LOC than it churns.

---

## 5. Radii, shadows, motion

- **Radii:** `4` (chips), `6` (small inputs), `8` (buttons, cards), `12` (modals), `14` (mobile bottom sheets), `999` (pills).
- **Shadows:** one soft (`0 1px 2px rgba(0,0,0,0.06)`) for at-rest cards; one elevated (`0 4px 18px rgba(0,0,0,0.08)`) for panels and toasts. Dark theme uses heavier alpha (`0.4–0.5`) because contrast against a dark `--bg` needs more.
- **Motion:**
  - `90ms` — table row hover, color swaps
  - `120ms` — button / input hover
  - `200ms` — panel slide-in/out, modal open
  - `300ms max` — toast, fade
  - **No motion above 300ms.** No CSS animations on hot paths (pan / zoom / scroll).
- **Respect `prefers-reduced-motion`.** When set, kill panel transforms and any non-essential transition.

---

## 6. Layout — mobile-first, three breakpoints

Default to three viewport bands, matched 1:1 with Tailwind defaults:

| Width band     | Name    | Tailwind prefix | Layout shape                                     |
| -------------- | ------- | --------------- | ------------------------------------------------ |
| `< 640px`      | Mobile  | (none)          | Single column, sticky toolbar, FAB, bottom sheets |
| `640–1023px`   | Tablet  | `sm:`, `md:`    | 2-up grids, full CTA labels, hamburger nav        |
| `≥ 1024px`     | Desktop | `lg:`           | 3-up / 4-up grids, inline nav, side panels        |

A fourth tier is rarely justified — desktop scales fine above 1280 if you cap content width (`max-width: 1280px; margin: 0 auto`).

**Don't use container queries unless an independent embedded component needs them.** Viewport media queries are simpler, work everywhere, and match how the rest of the layout reasons.

**Don't duplicate DOM trees for mobile / desktop.** A `<section class="hero-copy">` that's `display: none` on mobile is fine; rendering a separate mobile-only block is not.

---

## 7. Mobile patterns

- **Bottom sheets, not full-page overlays**, for detail panels and filters. A full overlay covers the primary surface and breaks the "tap a result → read → keep browsing" loop.
- **Carousels (scroll-snap), not stacked grids**, for KPI strips. Stacking pushes the primary surface below the fold.
- **Hide hero copy on mobile**, keep KPI / summary chips. The user already knows what they opened.
- **Bump input font-size to 16px on iOS** to suppress auto-zoom on focus.
- **Respect safe-area-inset.** Bottom-edge FABs, sheets, and bars use `bottom: max(1rem, env(safe-area-inset-bottom))` so they don't sit under the home indicator.
- **Sticky toolbars** so users can switch views from any scroll position; keep them slim (~52px).
- **Touch targets ≥ 44 × 44px.** Non-negotiable. Even for "small" admin actions.
- **The `<details>` primitive is preferred over JS accordions.** Native, keyboard-accessible, screen-reader-friendly; `open` toggle doesn't re-render the inner content.

---

## 8. Components

### 8.1 Buttons

| Variant   | Use                                  | Spec                                                 |
| --------- | ------------------------------------ | ---------------------------------------------------- |
| Primary   | The one CTA per view                 | Filled `--accent`, white text, rounded 8/12          |
| Secondary | Adjacent actions                     | Bordered, transparent bg, accent text                |
| Ghost     | Tertiary / inline                    | No border, no bg, accent text, hover bg `--surface-2` |
| Icon      | Toolbar (filters, theme, share)      | 32×32 (44×44 touch target), rounded 8, hover bg     |

Focus state is a 2px `--accent` outline with 2px offset via `:focus-visible` (not `:focus`) so mouse users don't see it on click.

### 8.2 Pills

A single base `.pill { padding: 1px 8px; border-radius: 999px; font-size: 10.5px; font-weight: 600 }` with semantic variants. Outline pills (`.pill.outline`) for "candidate" / "eligible" / "ready" signals; solid pills for status. Stack left-to-right as a readability ladder (program → status → readiness).

### 8.3 Cards

`background: var(--surface); border: 1px solid var(--border); border-radius: 12; padding: 16` is the safe default. Use shadow `0 1px 3px rgba(0,0,0,0.05)` at rest, `0 4px 12px rgba(accent, 0.15)` on hover.

### 8.4 KV grids (detail panels)

```html
<dl class="kv">
  <dt>Label</dt>
  <dd>Value <span class="dd-note">optional sub-line</span></dd>
</dl>
```

`grid-template-columns: 130px 1fr` on desktop, `110px 1fr` on mobile. Null values render as italic muted (`<dd class="muted-cell">Not available</dd>`), never blank.

### 8.5 Toasts

One at a time. Don't grow into a queue — if you need stacked toasts, swap in a real library. Lazy-mount a single `#toast` div, fade in via `.visible`, auto-fade after 4s.

---

## 9. Accessibility (baseline)

| Concern                | Implementation                                                                |
| ---------------------- | ----------------------------------------------------------------------------- |
| Skip to content        | `<a class="skip-link">` is the first focusable element; visually hidden until focused |
| Landmarks              | `<header role="banner">` · `<nav>` · `<main role="main">` · `<aside>` · `<footer role="contentinfo">` |
| Focus indicators       | `:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px }` on every interactive element |
| Live region for counts | `<span aria-live="polite">` so result counts and dynamic state changes announce |
| Filters as fieldsets   | `<fieldset><legend>` for grouped controls                                     |
| Tabs                   | `role="tablist"` / `role="tab"` / `role="tabpanel"` / `aria-controls` / `aria-selected` |
| Color contrast         | All text/bg pairs ≥ 4.5:1 in both light and dark themes (verify with audit tools) |
| Reduced motion         | `@media (prefers-reduced-motion: reduce)` kills non-essential transforms      |
| Touch                  | `touch-action: manipulation` on interactive elements                          |

---

## 10. Performance constraints on design

Design decisions that look like aesthetic calls but are actually performance calls:

| Choice                                      | Reason                                                      |
| ------------------------------------------- | ----------------------------------------------------------- |
| System fonts only (default)                 | Save a render-blocking RTT + ~50KB                          |
| No `backdrop-filter: blur` on map / overlay | Recomposites on every pan/zoom frame                        |
| No `filter:` on hot panes                   | Same                                                        |
| CSS-var theme + JS re-paint                 | Theme swap doesn't trigger a full re-style cascade          |
| Canvas markers, not SVG                     | SVG nodes melt mobile at 10k+                               |
| Pagination + IntersectionObserver           | DOM stays small; sentinel auto-appends only when needed     |
| Lazy-load non-default data layers           | First paint stays small                                     |
| `<link rel="preload">` for critical JSON    | Races the JSON behind defer-loaded JS                       |
| `priority: "low"` on enrichment fetches     | Browser deprioritizes behind first-paint resources          |
| `contain: layout paint` on heavy panels     | Bounds invalidation cost when content re-renders            |

If a proposal trades any of these for visual polish, it either (a) proves it works on a mid-range Android over throttled connection, or (b) gets explicit sign-off that the perf cost is acceptable.

---

## 11. Editorial / content rules

These apply to any project that surfaces data, claims, or content from external sources.

- **Cite primary sources.** Every numeric claim links to a primary or authoritative source. If a claim has no source, it doesn't ship.
- **Surface "why".** Boolean badges ("Eligible", "Candidate", "Verified") carry their qualifying criteria inline as italic sub-lines or tooltips — the badge alone is opaque.
- **Title-case CAPS source data on the way in.** Many federal / government / scraped feeds ship ALL CAPS or placeholder sentinels (`-- Not Defined --`, `_NULL_`). Run a `prettyPlace()` / `prettyName()` at ingest; preserve raw on `*_raw` for debugging. Maintain an acronym whitelist for words that should stay uppercase (NASA, NPS, USA, …).
- **"Not available", not blank.** Optional fields render as italic muted placeholders — never an empty cell.
- **"Adjacent", not "0.0 mi".** Pre-rounding bin edges are signals, not nulls. Render `n < threshold` as a meaningful word, not a misleading number.
- **No emojis by default.** Outline pills do the badge work. If the project's voice calls for emoji (consumer apps, social features), use sparingly and document in the project `design.md`.
- **Lowercase for prose, uppercase for labels.** Eyebrows, KPI labels, table heads, and outline-pill text are uppercase with `0.04–0.14em` letter-spacing. Everything else is sentence case.
- **AI-generated content is visibly distinguished.** A 3px accent left-border on the card plus a meta line crediting the model. The reader should never wonder whether they're looking at primary data or generated narrative.

---

## 12. Common pitfalls (the "scar tissue" list)

These are encoded across this folder's projects. If you're tempted to undo them, read the rationale.

### 12.1 The `[hidden]` trap

`display: inline-flex | block | flex` on an element that uses the `hidden` HTML attribute silently overrides the implicit `display: none`. The element renders despite `hidden` being set.

**Always** ship a `[hidden] { display: none }` rule alongside any `display: ...` override. If the element animates out (e.g. slide), use `visibility: hidden` + `transform` on `[hidden]` instead.

### 12.2 `text-overflow: ellipsis` no-ops on `display: inline`

A `<span>` defaults to `display: inline`; `overflow: hidden` + `text-overflow: ellipsis` silently does nothing. Always set `display: block | inline-block | flex | grid` on the element you're ellipsizing. Pair with `min-width: 0` on the parent grid item.

### 12.3 IntersectionObserver callbacks need a scroll-position guard

`isIntersecting === true` is necessary but not sufficient for "user scrolled near the bottom." During tab swaps and in headless contexts, layout can settle in multiple paint passes, firing the observer several times — each firing prefetches another page. Add an explicit `scrollHeight - scrollTop - clientHeight > 400` check to bail when the user hasn't actually scrolled.

### 12.4 Anything that enumerates a fixed list MUST iterate the source-of-truth array

Reset buttons, dropdown populators, persona buttons — anything that touches "all programs / themes / tiers / categories" must iterate from the canonical constant array, never a hardcoded subset. When the list grows, the iterating code picks up the change for free; the hardcoded subset silently drops the new entries.

### 12.5 No web fonts without sign-off (see § 2)

### 12.6 No CSS `filter` on hot paths (see § 10)

### 12.7 Pills do NOT fall back across columns

When a row has a "Program" column and a "Status" column, the Status cell must render Status-specific content (or `—`), never the Program pill as a fallback. Two identical pills doubles visual noise without adding signal.

---

### 12.8 A dense table dies by wrapping — one line per row, or it's just a worse card list

2026-07-16, building the ledger: the first cut rendered `Non-financial (PA)` in a Type column, which
wrapped to three lines and pushed rows to ~70px — the table was *less* dense than the cards it
existed to replace. Density is the only reason a table view exists, so it has to be defended
explicitly, not assumed:

- **Every cell is `white-space: nowrap`**, truncating with `text-overflow: ellipsis` and the full
  value in a `title`. Abbreviate in the cell (`FA` / `PA`), not in the tooltip.
- **Tune column widths so the table FITS the layout** (measure `table.scrollWidth` vs
  `wrap.clientWidth` — don't eyeball it). A ledger you scroll sideways to read defeats itself. The
  elastic columns (long names, tag lists) are the ones to cap.
- **Assert it**: `tests/e2e/test_ledger.py` fails if row height exceeds 40px or the table overflows
  at 1280/768. Measured result: 34px rows, ~26 reports/screen vs ~6 cards.

  **2026-08-09 update — both bullets above were insufficient, not wrong.** Verifying the ledger on
  every tab (not just the one this test happened to check) found it 1650px wide at a 1280px
  viewport for 4 of 5 collections. Two things this section didn't say:
  - **`table-layout: auto` (the default) sizes every column from its WIDEST cell across ALL rows,
    ignoring any width you set.** "Tune column widths" only works under `table-layout: fixed` with
    explicit per-column widths — auto layout treats a tuned width as a hint it's free to ignore the
    moment one row's content (a 95-char doc_type, a dual docket like `"OAH 21-2500-39686 / MPUC
    E-015/GRE-23-155"`) disagrees.
  - **`overflow: hidden; text-overflow: ellipsis` set directly on the `<td>` clips visually but the
    cell's intrinsic content width can still leak into the table's own `scrollWidth`** under fixed
    layout. Wrap the truncated value in a nested `display: inline-block` span instead (`<td><span
    class="cell-text">…</span></td>`) — the same fix §12.2 already prescribes for ellipsis-on-inline,
    generalized to table cells.
  - Corollary of §12.4: if the header `<th>` and body `<td>` for the same column don't share a
    class, a width rule targeting that class silently only ever matches the body — under
    `table-layout: fixed`, **column width is set by the header row**, so this is a no-op that looks
    like nothing changed. Build header cells from the same column-definition array as body cells
    (never a parallel hardcoded list), one more instance of "enumerate the source array."
  - The regression test only ever loaded the default tab. Widen any width/overflow test to
    parametrize the tab/collection too, not just the viewport — see AGENTS.md.

## 13. What's intentionally NOT in design

Decisions made by *omission*:

- **No icon libraries by default.** System emoji + outline pills cover most needs. Add Lucide / Heroicons only when a project genuinely needs ~30+ distinct glyphs.
- **No animation libraries.** CSS transitions and Tailwind's `animate-pulse` cover what we need without the bundle weight.
- **No marker clustering on maps** (when canvas markers + decimation handle the load). `leaflet.markercluster` is the right answer when interactive behavior demands grouping.
- **No multi-toast queue** (until a project actually needs it).
- **No infinite zoom / unconstrained pan.** Set `maxBounds`. Most projects have a meaningful viewport (US-only, city-only); enforce it.
- **No backend until profit / scale demands one.** Static-first is the default. JSON in `docs/`, GitHub Pages, no runtime. (levels.io: "you don't need a backend.")

---

## 14. When to revisit this document

- A new component pattern emerges across 2+ projects (promote from project `design.md` to here).
- A bullet in § 12 (pitfalls) repeats in a third project — that means it needs more emphasis or a different remedy.
- A new accessibility standard lands (WCAG update, platform-level mandate).
- A perf budget regresses across the portfolio (e.g. mid-range Android performance audit).

---

## Influences

- **FT, Bloomberg Businessweek, ProPublica, Greater Greater Washington** — editorial gravitas through typography and restraint, not dependencies.
- **Linear** — typography discipline, dark UI without losing readability.
- **Apple Human Interface Guidelines** — touch targets, safe areas, mobile-first ergonomics.
- **Pieter Levels (levels.io)** — "you don't need a backend, you don't need a CSS framework, you don't need a font, you don't need npm." When in doubt, ship the simpler thing.
- **Andrej Karpathy** — performance budgets are real constraints, not afterthoughts; measure before optimizing; the smallest version that works is the right starting point.

---

# Part II

## 15 · FERC Document Analysis — project identity

> Everything above is the universal discipline. This section is the *specific* identity for this project. It overrides Part I where they conflict.

### 15.1 Voice & references

This is a **public-record tool that reads like a feed.** FERC audit reports are dense legal/accounting documents; the job is to make their *findings* skimmable and shareable without dumbing them down.

- **Google+ (the "stream")** — the home view is a vertical **stream of report cards**. Clean white cards on a tinted background, generous whitespace, a left rail of facets (the "Circles" analogue → filter by company, year, topic), an optional right rail of aggregate stats.
- **Google Wave (the "threaded" part)** — a report expands **in place into a thread**: the report is the root "wave," each **finding** is a post in the thread, and each finding's **recommendation / company response** is a nested reply. This is the "stream + threaded" model the project is built around.
- **Restraint underneath the playfulness.** Tabular numerals, verbatim quotes, a citation to the source PDF on every card. The retro-Google warmth is in the chrome (rounded cards, soft periwinkle, gentle motion) — never in the data.

### 15.2 Palette — periwinkle, derived by hue relationship

Periwinkle (**hue 240°**) is the **brand/accent** family, and its usage is strict: **chrome,
interaction, and selection only.** Findings/recs/status/money never borrow it — a dollar figure in
accent reads as a link, and a "flagged" marker in accent reads as brand chrome ([§3.1](#31-semantic-separation)).
Every other colour is derived from the anchor by a deliberate hue relationship, so the palette is
reproducible rather than taste:

| Role | Hue logic | Light | Dark |
|---|---|---|---|
| Brand accent | anchor 240° | `#5B5BD6` | `#9393F2` |
| Ink / paper / hairline | anchor-tinted neutrals | `#191930` / `#F5F5FB` / `#D9D9EC` | `#ECECF6` / `#12121E` / `#31314A` |
| **Finding** | **near-complement ≈38°** (amber-ochre) — max hue distance from brand, so "flagged" reads instantly | `#A2650A` | `#E3A84E` |
| **Recommendation** | **split-complement ≈185°** (teal) | `#0E7A83` | `#5BC4CE` |
| Resolved | triadic ≈150° (green) | `#20794D` | `#6FC795` |
| Categorical (`--cat-1…5`) | even-spaced 240/185/38/300/150, ~45% sat — sits *between* brand and semantic saturation | periwinkle · teal · ochre · violet · green | lightened equivalents |
| Money | **ink + mono tabular numerals, NO hue** | `--text` | `--text` |

Live values: `docs/css/styles.css` `:root` / `[data-theme="dark"]`. Two tokens exist purely to make
filled surfaces legible in both themes — **`--on-accent`** and **`--on-status`** (see below).

**The contrast check is automated, not manual — `tests/test_palette.py`.** It parses the token
blocks, computes WCAG ratios for every text/bg pair the UI actually renders, and asserts ≥4.5:1 in
**both** themes; it also fails on any hardcoded hex outside the token blocks and on a semantic hue
drifting within 45° of the brand accent. Scars it encodes:

- **White-on-accent is a dark-mode bug.** `--accent` is *light* periwinkle on dark, so `#fff` on it
  is **2.73:1** — this is exactly how `.pill.solid` and the skip link shipped. Filled accent takes
  `--on-accent` (white on light, near-black on dark: 5.37:1 / 6.8:1). Same for `--on-status`: the
  dark semantic hues are light, so a filled stamp needs dark ink.
- **Reference values can be wrong.** The amber `#A8690A` this section originally specced measures
  **4.48:1** on white — just under AA despite being annotated "AA on paper". Shipped `#A2650A`
  (4.77:1). Don't trust an eyeballed hex; run the test.
- **Text on `--accent-weak` must use `--accent-hover`**, not `--accent` (4.40:1 — under AA). The
  brand-mark pylon may use `--accent` there because it's a non-text icon (1.4.11 → 3:1).

### 15.3 The stream card (collapsed)

One card = one audit report. Anatomy, top to bottom:

1. **Source line** (the "author" row): company name (title-cased from CAPS source — see [§11](#11-editorial--content-rules)), a **square monogram plate** with a serif initial, then muted meta: `Docket No. · Issued Mon D, YYYY`. A *circle* avatar is social-feed furniture; a square plate reads as a record stamp. The docket is **mono + `user-select: all`** — it's an identifier analysts copy, and it's the cheapest "records tool, not chatbot" signal in the whole UI.
2. **Headline**: serif, the report subject / audited program — composed mechanically from stated fields (audit type + period, or doc type), never a paraphrase of a finding.
3. **Stamps**, not pastel pills: uppercase, letterspaced, 1px-bordered, radius 3 (see [§8.2](#82-pills)). Outline by default; **only the two semantic states fill** (finding amber, resolved green), so a filled stamp always means something. The findings count fills with *ink*, not brand. Theme chips are outline taxonomy tags. A `$` rollup is mono ink.
4. **Action bar**: the whole summary toggles the thread; **Source PDF**, **Copy citation**, **See an issue? Report it** live in the thread footer. Touch targets ≥ 44px.

`background: var(--surface); border: 1px solid var(--rule); border-radius: 8px;` — **hairlines over boxes, and no resting shadow**: shadow appears only on hover/open. Radius 12 → 8 (a record, not a bubble). A ratepayer-harm card carries a 3px amber left edge tick.

### 15.4 The thread (expanded)

Expanding a card reveals the Wave-style thread **inline** (no full-page nav — preserves the browse loop, [§7](#7-mobile-patterns)):

- **Root** = the report summary (scope, period audited, overall conclusion).
- **Finding posts** = each finding, separated by a full-width `--rule` hairline and indented under the root with a `--accent-line` connector (the connector stays periwinkle — it's chrome, not meaning). Each shows: a `Finding` status dot (`--status-finding`), a **serif** finding title (the content is editorial; the chrome stays sans), the verbatim finding text (quoted, never paraphrased — [AGENTS.md](AGENTS.md)), and the citation (page/section).
- **Reply** = the staff **recommendation** and any company response, nested one level deeper with a `--status-rec` (teal) dot. Teal, not the old steel blue: at dot/pill size a 212° blue read as the 240° brand accent, so "staff recommendation" looked like a link.
- Use the native `<details>`/`<summary>` primitive for expand/collapse where possible ([§7](#7-mobile-patterns)) — keyboard- and screen-reader-friendly, no JS re-render.

### 15.5 Layout & motion

- **Desktop (≥1024px):** left facet rail (220px) · stream (max 720px) · right stats rail (260px, optional). Center the stream; cap content width.
- **Tablet:** facets collapse into a sticky filter button; stream full-width.
- **Mobile:** single-column stream; facets in a **bottom sheet** ([§7](#7-mobile-patterns)); stats become a scroll-snap KPI strip above the stream.
- **Motion:** thread expand 200ms ease; chip/+1 hover 120ms; row hover 90ms. Honor `prefers-reduced-motion` ([§5](#5-radii-shadows-motion)). No animation on scroll.

### 15.6 FERC content rules (extends [§11](#11-editorial--content-rules))

- **Cited dollar amounts (2026-11-28):** label a figure “Amount cited,” display its verbatim sentence and PDF page, and link to the original. A mentioned amount is not automatically a refund, disallowance, or customer harm. Do not sum the figures; periods and overlapping amounts require separate review. Incomplete citations stay hidden. Citation disclosure controls meet the 44px touch target in both themes.
- **Reference-document topics (2026-11-28):** page-cited source excerpts remain separate from findings. Non-audit tabs say recurring topics, distinguish page-cited coverage from descriptor tags, and make no claim that a quoted position was adopted. A jurisdiction selector scopes topic counts; the headline corpus counts remain collection-wide. Supplemental reference-topic terms use the existing theme labels and never change audit or customer-harm tagging. See `docs/topic-evidence-design.md` for the additive sidecar contract.

- **Title-case company names on ingest.** FERC data ships ALL-CAPS (`SOUTHERN COMPANY SERVICES, INC.`). Run a prettifier; keep `*_raw`. Whitelist acronyms (LLC, LP, FERC, PJM, MISO, ISO, RTO, NERC, USA).
- **Quote findings verbatim.** A finding's text is copied, never summarized. Summaries (if any) are visibly marked as generated ([§11](#11-editorial--content-rules) AI rule: 3px accent left-border + model credit).
- **No machine garbage in the findings stream.** Because findings are verbatim, a card must never show Table-of-Contents furniture (dotted/middle-dot leaders `…… 24`), glyph artifacts (`(cid:9)`), a contentless title (`s`, a page number), or a runaway block that absorbed half the PDF. These come from *loose marker-based parsers* and are forbidden — a structured record that can't be parsed cleanly stays metadata-only ("Listed for reference"). Enforced corpus-wide by `tests/test_sources.py::test_no_garbled_findings_in_committed_corpus` (2026-06-23).
- **Every card cites its source PDF.** No card ships without a working `source_url` and a `captured_at` ("as of YYYY-MM-DD").
- **Null → placeholder, never blank.** Missing docket / date renders as muted "Not stated" ([§8.4](#84-kv-grids-detail-panels)).
- **Don't compute a "compliance score."** Show findings; let the reader judge ([AGENTS.md](AGENTS.md)).

### 15.7 Theme variants (backlogged)

v1 ships **Plus-stream + threaded**. Two alternates are in [BACKLOG.md](BACKLOG.md) to A/B later: a **Wave-only threaded** reading mode and a **restrained editorial** mode. Build the CSS so the palette and card chrome are swappable (tokens + a `data-theme-variant` attribute) rather than hard-forking the markup.

### 15.8 Case-preparation pilot (2026-11-28)

The dedicated VA/SC brief page reuses the palette, system fonts and native controls. Every speaker, position and outcome annotation has a visible attribution-source link and expandable exact basis quote. Outcomes are passage-specific; an order caption never promotes a party request or examiner recommendation. Cutoff and scoped coverage remain visible above grouped source cards. Exports carry the same claims and citations. All primary controls and source links are at least 44px; the form stacks at 375px. See `docs/case-preparation-implementation.md`.

### 15.9 Private filing preflight (2026-11-28)

The private viewer lives outside the public site and reuses system fonts, periwinkle tokens and 44px controls. Draft/source passages render as text. Source claims stay read-only; reviewer questions, statuses and notes remain visibly separate. A draft link selects its exact physical/supplied page and scrolls to the original highlighted passage. Sticky review shortcuts and Back preserve context on mobile and in long text sections; private identifiers never enter navigation URLs. Render one draft page at a time for long filings; retain original labels in the page picker. Topic and status filters combine, while counts retain the full question denominator and any omitted matches. Limited-text sections remain visible as unsearched. Clear removes page/topic options as well as draft text and notes. Leaving the page clears state before history restoration; private text helpers and translation are disabled. Explicit local export is the only save action; edits made during an export remain marked unsaved. [Private tool](docs/private-filing-preflight.md).

## Entry and return navigation

Search, collection selection and reports appear before optional corpus summaries. Keep charts, patterns, coverage and help in the native “Patterns, coverage and help” disclosure. A closed report card provides its official source without loading details. All five collection choices stay visible on touch layouts; use two columns on phones and three on tablets. Both tools expose a clear explorer return; long private reviews retain it in sticky navigation. Preserve 44px controls and measure first-report depth across phone, tablet and desktop viewports.

### 15.10 Transmission view (2026-12-01)

Separate analytical page with stacked voltage-band bars and an ink spending line. Every axis states units. The nominal Form 1 line and the same population adjusted to 2023 dollars using the numeric EIA GDP deflator are separately labeled. Chart digitizations are retired; the derived line must never be labeled EIA’s published spending series. Missing years are gaps, never zero. Native controls, an accessible data table, source links and CSV provide alternatives to the SVG. Selected year details are available by keyboard and touch. Document matches are reading leads, not causal attribution. Reuse the existing category palette, serif headings and both themes.

Both additions options use the same Form 1 population with visible respondent counts; the dollar basis is explicit. Account details disclose missing totals, per-account coverage and reconciliation differences by utility. Never splice nominal and real dollar bases into one line.

### Large-load chronology (2026-12-01)

Use the existing editorial serif headings, semantic colors and native filters. One vertical entry per reviewed term, ordered by document date. Always show the original speaker/role, source page, and separately linked adoption passage when needed. Scheduled start dates are distinct from issuance dates; do not label an entry as current law. Context and exemptions travel with the entry and exports. Mobile uses a single column with no page overflow.

### Transmission account explorer — 2026-12-08

A separate account page follows the annual transmission view. Native account and
utility selectors, a zero-baseline chart and an exact-value table share existing
color tokens and typography. Negative amounts extend below zero; unreported years
have no bar. Match each account's denominator to its reporting utilities and show
both coverage counts. No pie/stack chart: missing account populations and negative
values would imply a decomposition the source cannot support. Utility details load
on demand and retain filing identity, source-vintage, footnote and reconciliation
context. BAAJA's separate, cited feasibility assessment proposes tools and new data;
it does not label utilities or tariffs compliant/noncompliant.

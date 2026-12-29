"use strict";

/* FERC Audit Explorer — vanilla JS. Loads docs/data/*.json and renders a
   Google+ style stream of report cards, each expanding into a thread of
   findings -> recommendations. No framework, no build step. */

/* The five collections, one per tab. Keys mirror pipeline/build.py COLLECTIONS
   (a Python test asserts the key sets stay in sync). `lead` is the per-tab intro
   sentence; `empty` shows when a collection has no documents yet. */
const COLLECTIONS = [
  {
    key: "ferc_audit",
    short: "FERC audits",   // phone tab label
    label: "FERC Audits",
    lead: "Findings from <strong><span class=\"intro-count\">—</span> FERC utility audits</strong> — electric, gas &amp; oil. Tap a <strong>pattern</strong> below to see an issue across companies, or open any card to read the findings, quoted verbatim.",
    empty: "No FERC audit reports in this build yet.",
  },
  {
    key: "prudence_review",
    short: "Prudence",   // phone tab label
    label: "Prudence Reviews",
    // Mixed collection (FERC + state prudence/reasonableness reviews, e.g. CPUC
    // ERRA decisions) — "FERC" was inaccurate before this label even accounted
    // for CA (2026-08-09). Most are free-form legal orders (metadata-only by
    // design); CPUC decisions carry an enumerated "Findings of Fact" section
    // that IS parsed verbatim (see pipeline/state_structure.py).
    lead: "<strong><span class=\"intro-count\">—</span> prudence &amp; reasonableness determinations</strong> from FERC and state proceedings — rate-case orders, formal challenges, fuel-cost disputes &amp; CPUC reasonableness reviews. Most are free-form legal orders, listed with their source; decisions with an enumerated Findings of Fact section are parsed into findings.",
    empty: "No prudence or reasonableness determinations in this build yet — coming soon.",
  },
  {
    key: "state_audit",
    short: "State audits",   // phone tab label
    label: "State PUC Audits",
    lead: "<strong><span class=\"intro-count\">—</span> state utility-commission audits &amp; prudence reviews</strong> (PUC / PSC / SCC). Management and focused audits are parsed into findings; orders &amp; testimony are listed with their source.",
    empty: "No state PUC audits in this build yet — coming soon.",
  },
  {
    key: "state_rate_case",
    short: "Rate cases",   // phone tab label
    label: "State Rate Cases (Reference)",
    lead: "<strong><span class=\"intro-count\">—</span> state regulatory rate-case documents</strong> — base-rate orders, fuel-cost decisions, settlements, and testimony. These are cost-recovery proceedings showing commission-approved/denied costs; listed with their source for regulatory reference.",
    empty: "No state rate-case documents in this build yet.",
  },
  {
    key: "state_reference",
    short: "Reference",   // phone tab label
    label: "State Reference Docs",
    lead: "<strong><span class=\"intro-count\">—</span> state PUC reference &amp; administrative documents</strong> — a commission's own internal/self-audits, recurring compliance or informational filings, and administrative reference pages. These are not audits of a regulated utility; listed with their source for reference.",
    empty: "No state reference documents in this build yet.",
  },
];

/* The fields the first-paint payload (data/reports_index.json) carries for every
   report — enough to render a collapsed card and run every facet/sort. Findings
   and thread metadata live in data/findings_<collection>.json, fetched lazily on
   first expand. Mirrors pipeline/build.py CARD_FIELDS (a Python test asserts the
   two lists stay in sync).

   Index entries also carry build.py's DERIVED_INDEX_FIELDS (`rec_count`,
   `amount_max`, `recs_stated` and others), set at bake time, which is why the sort
   and the ledger can show recs/$ without fetching a body. Don't add those here:
   merge_split() strips exactly the derived fields to reverse the split, and the
   build-parity test pins that. Anything outside both lists reads undefined until
   the detail file has loaded. */
const CARD_FIELDS = [
  "id",
  "collection",
  "jurisdiction",
  "company",
  "docket",
  "docket_full",
  "issued_date",
  "audit_type",
  "doc_type",
  "industry",
  "forms",
  "functions",
  "finding_count",
  "themes",
  "cost_to_customers",
  "structured",
  "source",
  "audit_period",
];

const state = {
  collection: "ferc_audit",
  reports: [],             // index entries (no findings — see CARD_FIELDS)
  details: {},             // { collection: { report_id: {findings, ...thread fields} } }
  detailFetches: {},       // { collection: Promise } — in-flight/settled, dedupes fetches
  patternsByCollection: {}, // { key: PatternsSummary }
  meta: null,
  sort: "newest",
  view: "stream",          // stream | ledger (A3) — desktop/tablet only
  open: null,              // report id deep-linked open (A1)
  finding: null,           // 1-based finding index to scroll to within `open` (A1)
  filters: { search: "", jurisdiction: new Set(), industry: new Set(), form: new Set(), audit_type: new Set(), functions: new Set(), year: new Set(), theme: new Set(), impact: new Set(), company: new Set() },
};

/* ---------- lazy detail loading ---------- */
/* Finding bodies are ~80% of the corpus text but are only needed to render an
   expanded thread (or to search finding text). Fetch each collection's detail
   file at most once; callers await the same promise. */
function ensureDetails(collection) {
  if (state.detailFetches[collection]) return state.detailFetches[collection];
  const p = fetch(`data/findings_${collection}.json`)
    .then((r) => {
      if (!r.ok) throw new Error(`findings_${collection}.json: HTTP ${r.status}`);
      return r.json();
    })
    .then((d) => {
      state.details[collection] = d;
      return d;
    })
    .catch((e) => {
      // Let the next caller retry rather than caching the failure forever.
      delete state.detailFetches[collection];
      throw e;
    });
  state.detailFetches[collection] = p;
  return p;
}

const detailOf = (r) => (state.details[r.collection] || {})[r.id] || null;
const findingsOf = (r) => (detailOf(r) || {}).findings || [];

/* Warm the active tab's detail file once the page is interactive, so expanding a
   card is instant in the common case. Low priority — never races the first paint. */
function prefetchDetails(collection) {
  const go = () => ensureDetails(collection).catch(() => {});
  if ("requestIdleCallback" in window) requestIdleCallback(go, { timeout: 3000 });
  else setTimeout(go, 400);
}

/* A11 — long enough to skip intermediate keystrokes, short enough to feel live. */
const SEARCH_DEBOUNCE_MS = 150;

/* A pending search is module state, not wireChrome-local, because every path that
   CLEARS the search (reset filters, clear-all, the chip ✕, a tab switch) has to be
   able to cancel one. A queued search doesn't just wait out the debounce — it also
   awaits a detail-file fetch, so the window it can fire in is the whole download,
   long enough to land after the user has moved on. */
let _searchTimer = null;
let _searchSeq = 0;
function cancelPendingSearch() {
  clearTimeout(_searchTimer);
  _searchSeq++; // also invalidates a run already past its timer, mid-fetch
}

/* Set the search box(es) directly — used by the reset paths, which must not go
   through the input handler. A query rather than a hard-coded id so the hero box
   isn't the only thing this can ever drive. */
function setSearchInputs(value) {
  document.querySelectorAll(".search-input").forEach((i) => (i.value = value));
}

/* ---------- URL state (A1) ---------- */
/* The codec is pure and lives in urlstate.js (round-tripped by tests/test_urlstate.py).
   This half is the DOM/state binding: read the hash on load, write it whenever the
   view changes, and re-apply it on back/forward. */

/* Guard against a hash-write loop: applying a hash mutates state, which would
   otherwise write the hash again and push a duplicate history entry. */
let _applyingHash = false;

/* Run a block that mutates state WITHOUT writing the URL — used when the URL is
   already the source of the change (first load, back/forward). */
function withUrlSuppressed(fn) {
  const prev = _applyingHash;
  _applyingHash = true;
  try { fn(); } finally { _applyingHash = prev; }
}

function currentUrlState() {
  return {
    collection: state.collection,
    filters: {
      search: state.filters.search,
      ...Object.fromEntries(URLState.FILTER_GROUPS.map((g) => [g, [...state.filters[g]]])),
    },
    sort: state.sort,
    view: state.view,
    open: state.open,
    finding: state.finding,
  };
}

/* Called after every state change. `push` distinguishes a navigation the user
   should be able to go BACK from (changing a filter/tab) from an incidental
   correction (restoring state on load). */
function syncUrl(push) {
  if (_applyingHash) return;
  const hash = URLState.encode(currentUrlState());
  if (hash === location.hash) return;
  if (push) history.pushState(null, "", hash);
  else history.replaceState(null, "", hash);
}

/* Apply a decoded URL state to the app. Unknown collections/sorts fall back to
   the defaults rather than rendering an empty tab for a typo'd link. */
function applyUrlState(u) {
  // Save/restore rather than force `false`: this runs INSIDE withUrlSuppressed,
  // and resetting the flag unconditionally re-armed URL writes for the rest of
  // that block — so the applyFilters() right after it pushed a history entry on
  // every fresh load, and Back stopped leaving the site.
  const prev = _applyingHash;
  _applyingHash = true;
  try {
    state.collection = COLLECTIONS.some((c) => c.key === u.collection) ? u.collection : URLState.DEFAULTS.collection;
    state.sort = SORTS[u.sort] ? u.sort : URLState.DEFAULTS.sort;
    state.view = u.view === "ledger" ? "ledger" : "stream";
    state.open = u.open || null;
    state.finding = u.finding || null;
    state.filters.search = u.filters.search || "";
    URLState.FILTER_GROUPS.forEach((g) => (state.filters[g] = new Set(u.filters[g] || [])));
    // A ledger row is not expandable, so `open` has no meaning there — drop it
    // rather than carry an id the view can't represent. Below the ledger
    // breakpoint the view falls back to the stream, where `open` still works.
    if (useLedger()) state.open = state.finding = null;
  } finally {
    _applyingHash = prev;
  }
}

/* Apply whatever the hash says and render it. Shared by first load and by
   back/forward, because both restore a view the app didn't author.

   The await is load-bearing: a saved query can match ONLY finding text, which
   lives in the lazily-fetched detail file. Filtering before that lands rendered
   "0 reports" for a perfectly good shared link (#/ferc_audit?q=lobbying showed 0,
   then 25 the moment the user retyped the same query), and nothing re-applied it.

   Note the await must sit BETWEEN the two suppressed blocks, never inside one:
   withUrlSuppressed is synchronous, so its `finally` would restore the flag the
   instant an async callback hit its first await — un-suppressing everything after
   it and pushing history entries for a state the URL already describes. */
async function restoreFromUrl() {
  const hash = location.hash;
  withUrlSuppressed(() => applyUrlState(URLState.decode(hash)));
  if (state.filters.search) {
    try {
      await ensureDetails(state.collection);
    } catch (e) {
      // Fall through: matches() degrades to index-only fields rather than
      // rendering an empty stream for a link that should work.
      console.error(e);
    }
    if (location.hash !== hash) return; // a newer navigation won the race
  }
  withUrlSuppressed(() => {
    renderCollectionSurfaces();
    syncControlsToState();
    applyFilters();
  });
  if (state.filters.search) loadSearchCounts();
  revealOpenReport();
}

/* Re-render every surface that depends on the active collection. Shared by the
   tab switcher and by a hash change that lands on a different tab. */
function renderCollectionSurfaces() {
  document.querySelectorAll(".tab").forEach((t) =>
    t.setAttribute("aria-selected", t.dataset.collection === state.collection ? "true" : "false")
  );
  const def = COLLECTIONS.find((c) => c.key === state.collection);
  const lead = document.getElementById("intro-lead");
  if (lead && def) lead.innerHTML = def.lead; // trusted static strings (COLLECTIONS)
  const descriptions = {
    ferc_audit: "Verbatim audit findings and recommendations.",
    prudence_review: "Cost reviews and decisions. Check each source for its role.",
    state_audit: "Utility audits; some reports have no extracted findings.",
    state_rate_case: "Rate-case filings and orders, listed for reference.",
    state_reference: "Administrative documents and reference material.",
  };
  const note = document.getElementById("collection-note");
  if (note) note.textContent = descriptions[state.collection] || "";
  renderKPIs();
  renderFilters();
  renderPatternsBand();
  renderTrends();
  renderJurisdictionCoverage();
}

/* A3 — the view toggle mirrors state.view, and hides itself where the ledger
   isn't offered (below 640px the ledger renders as the stream). */
function syncViewToggle() {
  const host = document.getElementById("view-toggle");
  if (!host) return;
  host.hidden = !ledgerAvailable();
  host.querySelectorAll(".view-btn").forEach((b) =>
    b.setAttribute("aria-pressed", b.dataset.view === state.view ? "true" : "false")
  );
}

/* Reflect the restored state back into the controls, so a deep link doesn't show
   a filtered stream above an empty-looking filter rail. */
function syncControlsToState() {
  document.getElementById("jurisdiction").value = [...state.filters.jurisdiction][0] || "";
  setSearchInputs(state.filters.search);
  syncViewToggle();
  const sortSel = document.getElementById("sort");
  if (sortSel) sortSel.value = state.sort;
  document.querySelectorAll("[data-group][data-value]").forEach((c) => {
    const set = state.filters[c.dataset.group];
    c.setAttribute("aria-pressed", set && set.has(c.dataset.value) ? "true" : "false");
  });
}

/* Patterns + reports for the active tab. */
const activePatterns = () => state.patternsByCollection[state.collection] || { report_count: 0, finding_count: 0, recommendation_count: 0, themes: [], by_year: {}, by_industry: {}, by_function: {} };
const collectionReports = () => state.reports.filter((r) => r.collection === state.collection);

/* The ratepayer-harm axis: finding types that, by their nature, over-recover from
   or wrongly charge customers. Curated single-source in pipeline/patterns.py. */
const COST_TIP =
  "Finding type that over-recovers from or wrongly charges customers — below-the-line costs, membership dues, affiliate transactions, depreciation, AFUDC, or cost-of-service errors.";

/* ---------- tiny DOM helper ---------- */
function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else if (k === "html") node.innerHTML = v; // only used with trusted static strings
    else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined) node.setAttribute(k, v);
  }
  for (const c of [].concat(children)) {
    if (c == null) continue;
    node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
  }
  return node;
}

const fmtDate = (iso, short) => {
  if (!iso) return "Not stated";
  const d = new Date(iso + "T00:00:00");
  return d.toLocaleDateString("en-US", { year: "numeric", month: short ? "short" : "long", day: "numeric" });
};
/* B3 — card sub-meta always uses the short date ("Sep 8, 2025") so it stays one
   line at 375px. The spec scoped this to <560px, but a viewport-dependent date
   has to be read at render time, which freezes the format at whatever width first
   painted unless the whole stream re-renders on every breakpoint cross (which
   would also collapse any open card). One format everywhere is simpler, has no
   stale-state failure mode, and reads more like the ledger the identity is aiming
   at. The full date still appears where formality matters: the thread's KV grid
   and the citation string. */
const yearOf = (iso) => (iso ? iso.slice(0, 4) : null);
/* Compact USD for the finding-level $ pill (amount_usd is the first dollar figure
   in a finding's own committed text — see pipeline/amounts.py). */
const fmtAmount = (n) => {
  if (n == null || !isFinite(n)) return null;
  const a = Math.abs(n), sign = n < 0 ? "-" : "";
  // Thresholds are 0.5% below each unit so values that round up across a
  // boundary (999,999 -> "$1M", not "$1000K") land in the higher unit.
  if (a >= 9.95e8) return sign + "$" + (a / 1e9).toFixed(a >= 1e10 ? 0 : 1).replace(/\.0$/, "") + "B";
  if (a >= 9.95e5) return sign + "$" + (a / 1e6).toFixed(a >= 1e7 ? 0 : 1).replace(/\.0$/, "") + "M";
  if (a >= 1e3) return sign + "$" + Math.round(a / 1e3) + "K";
  return sign + "$" + Math.round(a).toLocaleString("en-US");
};
const initials = (name) => (name || "?").replace(/[^A-Za-z ]/g, "").trim().charAt(0).toUpperCase() || "?";

/* ---------- data load ---------- */
const getJSON = (path) =>
  fetch(path).then((r) => {
    if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
    return r.json();
  });

async function load() {
  // patterns.json (the all-collection summary) is no longer fetched: first paint
  // used it for one number, the document total, which meta.by_collection holds.
  const [meta, byCollection, index] = await Promise.all([
    getJSON("data/meta.json"),
    getJSON("data/patterns_by_collection.json"),
    getJSON("data/reports_index.json"),
  ]);
  state.meta = meta;
  state.patternsByCollection = byCollection;
  state.reports = index;
}

/* ---------- KPIs ---------- */
function renderKPIs() {
  const p = activePatterns();
  document.getElementById("kpi-reports").textContent = p.report_count;
  document.getElementById("kpi-findings").textContent = p.finding_count;
  document.getElementById("kpi-recs").textContent = p.recommendation_count;
  document.getElementById("kpi-themes").textContent = p.themes.length;
  // The per-tab intro sentence carries one or more .intro-count spans.
  document.querySelectorAll(".intro-count").forEach((n) => (n.textContent = p.report_count));
}

/* ---------- tabs ---------- */
function renderTabs() {
  const host = document.getElementById("tabs");
  if (!host) return;
  const counts = (state.meta && state.meta.by_collection) || {};
  host.replaceChildren(
    ...COLLECTIONS.map((c) => {
      const tab = el("button", {
        type: "button",
        class: "tab",
        role: "tab",
        id: `tab-${c.key}`,
        "aria-selected": c.key === state.collection ? "true" : "false",
        "data-collection": c.key,
      }, [
        // Phones show the short label; the full one stays for screen readers.
        el("span", { class: "tab-label", text: c.label }),
        el("span", { class: "tab-short", "aria-hidden": "true", text: c.short }),
        el("span", { class: "tab-count", text: String(counts[c.key] != null ? counts[c.key] : 0) }),
      ]);
      tab.addEventListener("click", () => switchCollection(c.key));
      return tab;
    })
  );
}

/* While a search, jurisdiction or company is active, each tab's count is the
   number of that collection's documents matching it, so a reader can see where
   else a utility or keyword turns up before switching. Per-tab facets (year,
   topic, …) are not applied: they don't carry. A search needs that collection's
   finding text; until it has loaded the count reads "…" rather than a number
   that would silently undercount. */
function updateTabCounts() {
  const counts = (state.meta && state.meta.by_collection) || {};
  const filtered = carriedActive();
  document.querySelectorAll(".tab").forEach((tab) => {
    const key = tab.dataset.collection;
    const node = tab.querySelector(".tab-count");
    if (!node) return;
    const total = counts[key] != null ? counts[key] : 0;
    let text = String(total);
    let label = `${total} documents`;
    if (filtered) {
      if (state.filters.search && !state.details[key]) {
        text = "…";
        label = "counting matches";
      } else {
        const n = state.reports.filter((r) => r.collection === key && matchesCarried(r)).length;
        text = String(n);
        label = `${n} of ${total} documents match`;
      }
    }
    // The sr-only word keeps a screen reader from announcing a match count as
    // the collection's size ("FERC Audits, 8").
    node.replaceChildren(text, ...(filtered ? [el("span", { class: "sr-only", text: " matching" })] : []));
    node.classList.toggle("is-match", filtered);
    tab.classList.toggle("no-match", filtered && text === "0");
    node.title = label;
  });
}

/* A search counts matches on every tab, so fetch the other collections' finding
   text, but only once a search is actually running (never on first paint). */
let _countSeq = 0;
function loadSearchCounts() {
  const seq = ++_countSeq;
  COLLECTIONS.forEach((c) => {
    if (state.details[c.key]) return;
    ensureDetails(c.key)
      .then(() => { if (seq === _countSeq) updateTabCounts(); })
      .catch((e) => console.error(e));
  });
}

function switchCollection(key) {
  if (key === state.collection) return;
  state.collection = key;
  state.open = null;   // an open report belongs to the tab it came from
  // Per-collection facets start clean; search, jurisdiction and company carry.
  resetFilters({ keepCarried: true });
  renderCollectionSurfaces();
  // resetFilters already called applyFilters, but facet/intro DOM changed — re-run.
  applyFilters();
  syncUrl(true);       // a tab switch is a navigation — back should return
  scrollToTop();
  // A carried search can match finding text this tab hasn't loaded yet: re-run
  // the filter once it lands. Replace, not push — the tab switch already pushed.
  const search = state.filters.search;
  if (search && !state.details[key]) {
    ensureDetails(key)
      .then(() => {
        if (state.collection !== key || state.filters.search !== search) return;
        withUrlSuppressed(applyFilters);
        syncUrl(false);
      })
      .catch((e) => console.error(e));
  } else {
    prefetchDetails(key); // warm the new tab's finding bodies while the user reads
  }
}

function scrollToTop() {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  window.scrollTo({ top: 0, behavior: reduce ? "auto" : "smooth" });
}

/* ---------- filters ---------- */
function uniqueSorted(values) {
  return [...new Set(values.filter(Boolean))].sort();
}

/* A chip is born reflecting the CURRENT filter state, never hardcoded unpressed.
   The company facet rebuilds its chips on every keystroke of "Find a company…",
   so a hardcoded "false" made an active company announce itself as unselected
   while the stream stayed filtered and the active-filter bar still named it.
   Fixed here rather than in renderCompanyFacet: every facet rebuilds sooner or
   later, and only this helper knows how a chip is born. */
function chip(label, count, group, value) {
  const set = state.filters[group];
  const c = el("button", {
    type: "button",
    class: "filter-chip",
    "aria-pressed": String(!!(set && set.has(value))),
    "data-group": group,
    "data-value": value,
  });
  c.appendChild(el("span", { text: label }));
  if (count != null) c.appendChild(el("span", { class: "chip-count", text: String(count) }));
  c.addEventListener("click", () => toggleFilter(group, value, c));
  return c;
}

const _ABBR = { financial: "Financial (FA)", "non-financial": "Non-financial (PA)" };
const cap = (s) => (s ? s[0].toUpperCase() + s.slice(1) : s);

/* Facets are derived from the ACTIVE collection's reports, so each tab shows only
   the industries/forms/years that exist within it. A facet field with no values
   is hidden so empty filter groups don't clutter a tab. */
function fillFacet(boxId, chips) {
  const box = document.getElementById(boxId);
  if (!box) return;
  box.replaceChildren(...chips);
  const field = box.closest(".field");
  if (field) field.hidden = chips.length === 0;
}

function renderFilters() {
  const reports = collectionReports();
  const jurisdictions = uniqueSorted(reports.map((r) => r.jurisdiction));
  const select = document.getElementById("jurisdiction");
  select.replaceChildren(el("option", {value:"",text:"All jurisdictions"}), ...jurisdictions.map(j => el("option", {value:j,text:j})));
  select.value = [...state.filters.jurisdiction][0] || "";
  document.getElementById("jurisdiction-field").hidden = jurisdictions.length < 2;
  const industries = uniqueSorted(reports.map((r) => r.industry));
  const types = uniqueSorted(reports.map((r) => r.audit_type));
  const functions = uniqueSorted(reports.flatMap((r) => r.functions || []));
  const years = uniqueSorted(reports.map((r) => yearOf(r.issued_date))).reverse();
  const formsList = uniqueSorted(reports.flatMap((r) => r.forms || []));

  const harmCount = reports.filter((r) => r.cost_to_customers).length;
  const impactChips = harmCount
    ? [(() => { const c = chip("Cost to customers", harmCount, "impact", "cost_to_customers"); c.title = COST_TIP; return c; })()]
    : [];
  fillFacet("impact-options", impactChips);
  renderCompanyFacet(reports);
  fillFacet("industry-options", industries.map((i) => chip(cap(i), null, "industry", i)));
  fillFacet("type-options", types.map((t) => chip(_ABBR[t] || t, null, "audit_type", t)));
  fillFacet("function-options", functions.map((fn) => chip(cap(fn), null, "functions", fn)));
  fillFacet("form-options", formsList.map((fm) => chip("No. " + fm, null, "form", fm)));
  fillFacet("year-options", years.map((y) => chip(y, null, "year", y)));
  renderYearPresets(years);
  renderTopicSelect(reports);
}

/* Topic as a plain select beside Jurisdiction (navigation review 2026-12-07:
   reaching a topic took 16 steps on phones through a closed section and a
   sideways rail). Options are this tab's keyword topics with a plain document
   count, most common first. Never a score. Shares state.filters.theme with the
   patterns band, so either control drives the other. */
function renderTopicSelect(reports) {
  const select = document.getElementById("topic");
  const field = document.getElementById("topic-field");
  if (!select || !field) return;
  const counts = new Map();
  reports.forEach((r) => (r.themes || []).forEach((t) => counts.set(t, (counts.get(t) || 0) + 1)));
  const topics = [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  select.replaceChildren(
    el("option", { value: "", text: "All topics" }),
    ...topics.map(([t, n]) => el("option", { value: t, text: `${t} (${n})` }))
  );
  field.hidden = topics.length === 0;
  syncTopicSelect();
}

/* Several topics can be active at once (pattern cards toggle independently);
   the select then shows a disabled "N topics" entry rather than misreport one. */
function syncTopicSelect() {
  const select = document.getElementById("topic");
  if (!select) return;
  select.querySelector("option[data-multi]")?.remove();
  const active = [...state.filters.theme];
  if (active.length > 1) {
    select.appendChild(el("option", { value: "__multi", "data-multi": "1", disabled: "", text: `${active.length} topics selected` }));
    select.value = "__multi";
  } else {
    select.value = active[0] || "";
    // A carried or URL-restored topic this tab doesn't list still shows as active
    // in the filter bar; the select falls back to "All topics".
    if (select.value !== (active[0] || "")) select.value = "";
  }
}

/* A4 — the company facet. The same utilities recur across FERC audits, state
   audits and rate cases, so "which company" is a first-class lens, not a search
   string. Top 20 by report count (the recurring ones — the point of the lens),
   with a search-within box because the tail is long (hundreds of companies).
   A company selected from elsewhere (theme panel, "More on…") is always shown
   even if it isn't in the top 20, or the active filter would be invisible. */
const COMPANY_FACET_LIMIT = 20;
function renderCompanyFacet(reports) {
  const box = document.getElementById("company-options");
  if (!box) return;
  const counts = new Map();
  reports.forEach((r) => counts.set(r.company, (counts.get(r.company) || 0) + 1));
  const field = box.closest(".field");
  if (field) field.hidden = counts.size < 2; // a one-company tab needs no facet

  const search = document.getElementById("company-search");
  const q = (search && search.value.trim().toLowerCase()) || "";
  const ranked = [...counts.entries()]
    .filter(([name]) => !q || name.toLowerCase().includes(q))
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));

  const shown = ranked.slice(0, COMPANY_FACET_LIMIT);
  const shownNames = new Set(shown.map(([n]) => n));
  state.filters.company.forEach((name) => {
    if (!shownNames.has(name) && counts.has(name)) shown.push([name, counts.get(name)]);
  });

  box.replaceChildren(...shown.map(([name, n]) => chip(name, n, "company", name)));
  const more = ranked.length - Math.min(ranked.length, COMPANY_FACET_LIMIT);
  const note = document.getElementById("company-more");
  if (note) {
    note.textContent = more > 0 ? `+${more} more — type to find one` : "";
    note.hidden = more <= 0;
  }
}

/* E1 — date facets ship as PRESETS, never a blank date picker (EDGAR's pattern).
   A preset is a shortcut that selects the underlying year chips, so it stays one
   filter model — nothing new to encode in state. */
const YEAR_PRESETS = [
  { label: "Last year", years: 1 },
  { label: "Last 5 years", years: 5 },
  { label: "All years", years: null },
];
function renderYearPresets(years) {
  const host = document.getElementById("year-presets");
  if (!host) return;
  if (!years.length) { host.replaceChildren(); return; }
  const newest = Number(years[0]); // years is sorted newest-first
  host.replaceChildren(
    ...YEAR_PRESETS.map((p) => {
      // Anchor on the newest year the CORPUS has, not today's date: "last year"
      // must mean "the most recent year with audits", or a preset silently
      // selects nothing whenever the regulator has been quiet (A9's honesty rule).
      const wanted = p.years === null ? years : years.filter((y) => Number(y) > newest - p.years);
      const btn = el("button", { type: "button", class: "preset-chip", text: p.label });
      btn.addEventListener("click", () => {
        state.filters.year = new Set(wanted);
        document.querySelectorAll('[data-group="year"]').forEach((c) =>
          c.setAttribute("aria-pressed", state.filters.year.has(c.dataset.value) ? "true" : "false")
        );
        applyFilters();
      });
      return btn;
    })
  );
}

function toggleFilter(group, value, btn) {
  const set = state.filters[group];
  if (set.has(value)) set.delete(value);
  else set.add(value);
  // keep every control for this group/value in sync (filter chips + pattern band)
  document
    .querySelectorAll(`[data-group="${CSS.escape(group)}"][data-value="${CSS.escape(value)}"]`)
    .forEach((c) => c.setAttribute("aria-pressed", set.has(value) ? "true" : "false"));
  applyFilters();
}

function resetFilters({ keepCarried = false } = {}) {
  // A tab switch keeps search, jurisdiction and company (CARRIED_GROUPS); every
  // explicit reset clears everything.
  if (!keepCarried) {
    cancelPendingSearch(); // else a queued search re-applies itself after the reset
    state.filters.search = "";
    state.filters.jurisdiction.clear();
    state.filters.company.clear();
    document.getElementById("jurisdiction").value = "";
    setSearchInputs("");
  }
  renderPatternsBand();
  state.filters.industry.clear();
  state.filters.form.clear();
  state.filters.audit_type.clear();
  state.filters.functions.clear();
  state.filters.year.clear();
  state.filters.theme.clear();
  state.filters.impact.clear();
  // The facet's own "Find a company…" query is part of what a reset resets: left
  // behind, renderCompanyFacet keeps hiding every company that doesn't match the
  // stale text, so a freshly-reset (or newly-switched) tab shows an empty
  // Company rail until the user notices and clears that box separately.
  // Clearing the box isn't enough — the chip list is rebuilt by renderCompanyFacet,
  // which applyFilters() below does not call.
  const coSearch = document.getElementById("company-search");
  if (coSearch) {
    coSearch.value = "";
    renderCompanyFacet(collectionReports());
  }
  // Only FACET controls — `[data-group][data-value]` is exactly the filter chips
  // and pattern cards. A blanket `[aria-pressed="true"]` also unpressed the A3
  // view toggle, leaving the ledger rendering with neither Stream nor Ledger
  // marked selected (visually and for a screen reader).
  document
    .querySelectorAll('[data-group][data-value][aria-pressed="true"]')
    .forEach((c) => {
      const kept = keepCarried && state.filters[c.dataset.group]?.has(c.dataset.value);
      c.setAttribute("aria-pressed", kept ? "true" : "false");
    });
  applyFilters();
}

/* Search, jurisdiction and company describe WHAT the reader is looking for, not
   how one collection is shaped, so they carry across tabs (navigation review
   2026-12-07: "Dominion across three collections" cost 8 at every width because
   a tab switch reset them). Every other facet is per-collection. */
const CARRIED_GROUPS = ["jurisdiction", "company"];
const carriedActive = () => !!state.filters.search || CARRIED_GROUPS.some((g) => state.filters[g].size);

function matchesCarried(report) {
  const f = state.filters;
  if (f.jurisdiction.size && !f.jurisdiction.has(report.jurisdiction)) return false;
  if (f.company.size && !f.company.has(report.company)) return false;
  if (f.search && !searchHay(report).includes(f.search.toLowerCase())) return false;
  return true;
}

/* Everything a search looks at, lowercased. Finding bodies and topic excerpts come
   from the lazily-fetched detail file; callers await it before filtering, and if
   a fetch failed the index fields still match rather than dropping the report. */
function searchHay(report) {
  return [
    report.company,
    // BOTH docket fields: 199 of 440 records (most state ones) have a `docket`
    // and NO `docket_full`, and `docket` is what their card prints — so
    // searching the docket a user can see returned nothing, while the hero
    // promises "Search a utility, docket, or keyword".
    report.docket,
    report.docket_full,
    report.audit_period,
    report.doc_type,
    detailOf(report)?.source_note,
    ...(detailOf(report)?.topic_evidence?.excerpts || []).map(e => e.quote),
    ...findingsOf(report).map((x) => x.title + " " + (x.summary || "")),
  ]
    .join(" ")
    .toLowerCase();
}

/* Where a search hit lands inside one report, so the card can link straight to
   it: the matching findings (1-based indexes) and, failing those, the first
   matching topic excerpt. Company/docket hits are already visible on the card. */
function searchHits(report) {
  const q = state.filters.search.toLowerCase();
  if (!q) return null;
  const findings = findingsOf(report).filter((x) => (x.title + " " + (x.summary || "")).toLowerCase().includes(q));
  const excerpt = findings.length ? null
    : (detailOf(report)?.topic_evidence?.excerpts || []).find((e) => (e.quote || "").toLowerCase().includes(q)) || null;
  return { findings, excerpt };
}

function matches(report) {
  const f = state.filters;
  if (report.collection !== state.collection) return false;
  if (!matchesCarried(report)) return false;
  if (f.impact.size && !report.cost_to_customers) return false;
  if (f.industry.size && !f.industry.has(report.industry)) return false;
  if (f.form.size && !(report.forms || []).some((x) => f.form.has(x))) return false;
  if (f.audit_type.size && !f.audit_type.has(report.audit_type)) return false;
  if (f.functions.size && !(report.functions || []).some((x) => f.functions.has(x))) return false;
  if (f.year.size && !f.year.has(yearOf(report.issued_date))) return false;
  if (f.theme.size && !(report.themes || []).some((t) => f.theme.has(t))) return false;
  return true;
}

/* ---------- sort (A3) ---------- */
/* Every comparator is a total order with a stable id tiebreak, so the stream
   never reshuffles between renders. Null issued_date / no cited $ sort last. */
const SORTS = {
  newest: { label: "Newest first", cmp: (a, b) => (b.issued_date || "").localeCompare(a.issued_date || "") },
  oldest: { label: "Oldest first", cmp: (a, b) => (a.issued_date || "￿").localeCompare(b.issued_date || "￿") },
  findings: { label: "Most findings", cmp: (a, b) => b.finding_count - a.finding_count },
  amount: { label: "Largest $", cmp: (a, b) => (b.amount_max || -1) - (a.amount_max || -1) },
  company: { label: "Company A–Z", cmp: (a, b) => a.company.localeCompare(b.company) },
};

function sortReports(list) {
  const { cmp } = SORTS[state.sort] || SORTS.newest;
  return list.slice().sort((a, b) => cmp(a, b) || a.id.localeCompare(b.id));
}

/* ---------- top patterns band ---------- */
/* Bring the (now-filtered) stream into view. JS-driven smooth scroll isn't
   covered by the reduced-motion CSS rule, so honor the preference here. */
function scrollToResults() {
  const main = document.getElementById("main");
  if (!main) return;
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  main.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
}

function renderPatternsBand() {
  const rail = document.getElementById("patterns-rail");
  if (!rail) return;
  rail.replaceChildren();
  let p = activePatterns();
  const scoped = collectionReports().filter((r) => !state.filters.jurisdiction.size || state.filters.jurisdiction.has(r.jurisdiction));
  if (state.filters.jurisdiction.size) {
    p = { ...p, report_count: scoped.length, themes: p.themes.map((t) => ({
      ...t,
      report_count: scoped.filter((r) => (r.themes || []).includes(t.theme)).length,
      evidence_report_count: scoped.filter((r) => (r.evidence_themes || []).includes(t.theme)).length,
      finding_count: scoped.reduce((n,r) => n + (r.finding_theme_counts?.[t.theme] || 0), 0),
    })).filter((t) => t.report_count) };
  }
  const audits = state.collection === "ferc_audit";
  document.getElementById("band-title").textContent = audits ? "Top patterns of noncompliance" : "Recurring topics in these documents";
  const note = document.querySelector(".patterns-band .band-note");
  if (note) note.textContent = audits ? "What FERC's auditors flag most often. Tap one to filter the stream below."
    : "Topic mentions in source excerpts and document descriptions. A match does not establish noncompliance or an adopted position.";
  // Hide the whole band when the active tab has no mined patterns yet.
  const band = rail.closest(".patterns-band");
  if (band) band.hidden = !p.themes.length;
  if (!p.themes.length) return;
  const total = p.report_count || 1;
  const themes = p.themes.slice().sort((a, b) => b.report_count - a.report_count);
  const max = Math.max(1, ...themes.map((t) => t.report_count));
  themes.forEach((t) => {
    const pct = Math.round((t.report_count / total) * 100);
    const card = el("button", {
      type: "button",
      class: "pattern-card",
      "aria-pressed": state.filters.theme.has(t.theme) ? "true" : "false",
      "data-group": "theme",
      "data-value": t.theme,
      title: `${t.report_count} of ${total} reports (${pct}%)${t.finding_count ? ` · ${t.finding_count} findings` : ""} — tap to filter`,
    }, [
      el("span", { class: "pattern-name", text: t.theme }),
      audits && t.description ? el("span", { class: "pattern-desc", text: t.description })
        : el("span", { class: "pattern-desc", text: `${t.evidence_report_count || 0} documents with page-cited topic excerpts${t.finding_count ? ` · ${t.finding_count} audit findings` : ""}` }),
      el("span", { class: "pattern-stat" }, [
        el("span", { class: "pattern-count", text: String(t.report_count) }),
        el("span", { class: "pattern-of", text: ` of ${total} ${audits ? "audits" : "documents"} · ${pct}%` }),
      ]),
      el("span", { class: "pattern-track", "aria-hidden": "true" }, [
        el("span", { class: "pattern-bar", style: `width:${Math.round((t.report_count / max) * 100)}%` }),
      ]),
    ]);
    card.addEventListener("click", () => {
      toggleFilter("theme", t.theme, card);
      // Scroll down to the results only when turning the pattern on.
      if (state.filters.theme.has(t.theme)) scrollToResults();
    });
    rail.appendChild(el("li", {}, card));
  });
}


/* ---------- theme panel (A5) ---------- */
/* When exactly one theme filter is active, the stream gets a header answering the
   analyst's real question: is this systemic or one-off? Everything here is a
   mechanical count baked into patterns_by_collection.json — no LLM, no editorial.
   Shown for ONE theme only: with two themes active the stream is an OR across
   them, so a single theme's stats would describe a different set than the one
   on screen. */
function themeSparkline(byYear) {
  const years = Object.keys(byYear).sort();
  if (!years.length) return null;
  const max = Math.max(...years.map((y) => byYear[y]));
  return el("div", { class: "spark", role: "list", "aria-label": "Reports per year with this issue" }, years.map((y) =>
    el("div", {
      class: "spark-col",
      role: "listitem",
      "aria-label": `${y}: ${byYear[y]} report${byYear[y] === 1 ? "" : "s"}`,
      title: `${y}: ${byYear[y]} report${byYear[y] === 1 ? "" : "s"}`,
    }, [
      el("span", { class: "spark-bar", style: `height:${Math.max(3, Math.round((byYear[y] / max) * 34))}px` }),
      el("span", { class: "spark-yr", text: "’" + y.slice(2) }),
    ])
  ));
}

function renderThemePanel() {
  const host = document.getElementById("theme-panel");
  if (!host) return;
  const active = [...state.filters.theme];
  if (active.length !== 1) { host.replaceChildren(); host.hidden = true; return; }
  const stat = activePatterns().themes.find((t) => t.theme === active[0]);
  if (!stat) { host.replaceChildren(); host.hidden = true; return; }

  const total = activePatterns().report_count || 1;
  const pct = Math.round((stat.report_count / total) * 100);
  const spark = themeSparkline(stat.by_year || {});

  host.replaceChildren(
    el("div", { class: "tp-head" }, [
      el("h2", { class: "tp-title", text: stat.theme }),
      el("button", { type: "button", class: "link-btn tp-clear", text: "Clear this issue",
        onclick: () => removeActiveFilter("theme", stat.theme) }),
    ]),
    stat.description ? el("p", { class: "tp-desc", text: stat.description }) : null,
    el("div", { class: "tp-stats" }, [
      el("div", { class: "tp-stat" }, [
        el("span", { class: "tp-num", text: String(stat.report_count) }),
        el("span", { class: "tp-lab", text: `of ${total} reports · ${pct}%` }),
      ]),
      el("div", { class: "tp-stat" }, [
        el("span", { class: "tp-num", text: String(stat.finding_count) }),
        el("span", { class: "tp-lab", text: "findings" }),
      ]),
      spark ? el("div", { class: "tp-stat tp-spark" }, [spark, el("span", { class: "tp-lab", text: "reports per year issued" })]) : null,
    ]),
    (stat.top_companies || []).length
      ? el("div", { class: "tp-companies" }, [
          el("span", { class: "tp-lab", text: "Most often" }),
          el("ul", { class: "tp-co-list" }, stat.top_companies.map((c) =>
            el("li", {}, [
              // Deep-links into the company lens (A4) so "who does this most" is
              // one click from "show me their record".
              (() => {
                const b = el("button", { type: "button", class: "tp-co", text: c.company });
                b.addEventListener("click", () => {
                  state.filters.company = new Set([c.company]);
                  syncControlsToState();
                  applyFilters();
                  scrollToResults();
                });
                return b;
              })(),
              el("span", { class: "tp-co-n", text: String(c.report_count) }),
            ])
          )),
        ])
      : null,
    // The transparency line: these are keyword rules, and the user can see them.
    (stat.keywords || []).length
      ? el("p", { class: "tp-keywords" }, [
          el("span", { text: "Tagged by keyword: " }),
          el("code", { text: stat.keywords.join(", ") }),
        ])
      : null
  );
  host.hidden = false;
}

/* ---------- corpus trends (charts over the already-computed aggregates) ---------- */
/* A vertical column chart — used for the year timeline. */
function trendColumns(title, unit, entries) {
  const max = Math.max(1, ...entries.map(([, v]) => v));
  const cols = entries.map(([label, v]) =>
    el("div", { class: "trend-col", role: "listitem", "aria-label": `${label}: ${v} ${unit}`, title: `${label}: ${v} ${unit}` }, [
      el("span", { class: "trend-col-val", text: String(v) }),
      el("span", { class: "trend-col-bar", style: `height:${v ? Math.max(4, Math.round((v / max) * 80)) : 0}px`, "aria-hidden": "true" }),
      el("span", { class: "trend-col-yr", text: "’" + String(label).slice(2) }),
    ])
  );
  return el("div", { class: "trend-card" }, [
    el("h3", { class: "trend-card-title", text: title }),
    el("div", { class: "trend-cols", role: "list", "aria-label": `${title}, ${unit}` }, cols),
  ]);
}

/* A horizontal bar chart — used for the few-category breakdowns.
   Each row takes a categorical tone (C1): these are categories, not statuses, so
   they're distinguished without ranking and never borrow the brand or semantic
   palettes. Cycles at 5 — no breakdown here has more rows than that. */
const CAT_CLASSES = 5;
function trendBars(title, unit, entries, note) {
  const max = Math.max(1, ...entries.map(([, v]) => v));
  const rows = entries.map(([label, v], i) =>
    el("div", { class: "trend-row", role: "listitem", "aria-label": `${label}: ${v} ${unit}`, title: `${label}: ${v} ${unit}` }, [
      el("span", { class: "trend-row-label", text: label }),
      el("span", { class: "trend-track", "aria-hidden": "true" }, [
        el("span", { class: `trend-bar cat-${(i % CAT_CLASSES) + 1}`, style: `width:${Math.round((v / max) * 100)}%` }),
      ]),
      el("span", { class: "trend-row-val", text: String(v) }),
    ])
  );
  return el("div", { class: "trend-card" }, [
    el("h3", { class: "trend-card-title", text: title }),
    el("div", { class: "trend-rows", role: "list", "aria-label": `${title}, ${unit}` }, rows),
    note ? el("p", { class: "trend-note", text: note }) : null,
  ]);
}

function renderTrends() {
  const host = document.getElementById("trends");
  if (!host) return;
  const p = activePatterns();
  const band = host.closest(".trends-band");
  if (band) band.hidden = !p.report_count;
  if (!p.report_count) { host.replaceChildren(); return; }
  // By year & by industry are clean counts (one issued-year / one industry per report).
  const years = Object.keys(p.by_year).sort();
  const industries = Object.entries(p.by_industry).sort((a, b) => b[1] - a[1]);
  // A report can cover several functions, so these bars can sum past the report total.
  const functions = Object.entries(p.by_function).sort((a, b) => b[1] - a[1]);
  const cards = [
    trendColumns("By year issued", "reports", years.map((y) => [y, p.by_year[y]])),
    industries.length ? trendBars("By industry", "reports", industries.map(([k, v]) => [cap(k), v])) : null,
    // The function tagging is FERC-audit-specific; skip the card when a collection has none.
    functions.length ? trendBars("By function", "reports", functions.map(([k, v]) => [cap(k), v]), `A report may cover several functions, so these exceed ${p.report_count}.`) : null,
  ].filter(Boolean);
  host.replaceChildren(...cards);
}

/* A9 extension (BACKLOG item 14): per-jurisdiction coverage. A collapsed-by-
   default table so a reader can tell "0 findings because not parsed" from
   "0 findings because nothing found" without opening every card — the
   question this feature exists to answer at a glance rather than by
   hand-querying the corpus. Skipped when the tab has one jurisdiction
   (ferc_audit is always "FERC") since a 1-row table says nothing. */
function renderJurisdictionCoverage() {
  const host = document.getElementById("juris-table-body");
  const details = document.getElementById("juris-coverage");
  if (!host || !details) return;
  const rows = activePatterns().by_jurisdiction || [];
  details.hidden = rows.length < 2;
  if (rows.length < 2) { host.replaceChildren(); return; }
  host.replaceChildren(...rows.map((j) =>
    el("tr", { class: j.finding_count ? "" : "juris-row-empty" }, [
      el("th", { scope: "row", text: j.jurisdiction }),
      el("td", { text: String(j.report_count) }),
      el("td", { text: j.finding_count ? String(j.finding_count) : "—" }),
    ])
  ));
}

/* ---------- active-filter chips (shows WHY the stream is narrowed) ---------- */
const _GROUP_ORDER = ["jurisdiction", "impact", "company", "industry", "audit_type", "functions", "form", "year", "theme"];
function activeChipLabel(group, value) {
  if (group === "impact") return "Cost to customers";
  if (group === "company") return value;
  if (group === "audit_type") return _ABBR[value] || value;
  if (group === "form") return "Form No. " + value;
  if (group === "industry" || group === "functions") return cap(value);
  return value; // year, theme
}
function removeActiveFilter(group, value) {
  if (group === "search") {
    cancelPendingSearch();
    state.filters.search = "";
    setSearchInputs("");
  } else {
    state.filters[group].delete(value);
    if (group === "jurisdiction") { document.getElementById("jurisdiction").value = ""; renderPatternsBand(); }
    document
      .querySelectorAll(`[data-group="${CSS.escape(group)}"][data-value="${CSS.escape(value)}"]`)
      .forEach((c) => c.setAttribute("aria-pressed", "false"));
  }
  applyFilters();
}
function activeChip(group, value, label) {
  const btn = el("button", { type: "button", class: "active-chip", "aria-label": `Remove filter: ${label}` }, [
    el("span", { text: label }),
    el("span", { class: "active-chip-x", "aria-hidden": "true", text: "✕" }),
  ]);
  btn.addEventListener("click", () => removeActiveFilter(group, value));
  return btn;
}
function renderActiveFilters() {
  const bar = document.getElementById("active-filters");
  if (!bar) return;
  const chips = [];
  if (state.filters.search) chips.push(activeChip("search", null, `“${state.filters.search}”`));
  _GROUP_ORDER.forEach((group) => {
    state.filters[group].forEach((value) => chips.push(activeChip(group, value, activeChipLabel(group, value))));
  });
  if (chips.length) chips.push(el("button", { type: "button", class: "active-clear", text: "Clear all", onclick: resetFilters }));
  bar.replaceChildren(...chips);
  bar.hidden = chips.length === 0;
}

/* ---------- card / thread ---------- */
function kv(label, value, muted) {
  return [
    el("dt", { text: label }),
    el("dd", muted ? { class: "muted-cell", text: value } : { text: value }),
  ];
}

/* A1 — every finding is individually addressable. The DOM id is the scroll
   target; the shareable form is routed state (`?open=<id>&finding=<n>`), because
   a bare "#f-<report>-<n>" anchor would collide with this app's own use of the
   fragment and decode to the default view. */
// eLibrary's combined-PDF URL is a POST endpoint; its file-list page is the
// human-facing source. Other regulators serve PDFs from extensionless URLs.
const isPostOnlyPdf = (url) => /elibrary\.ferc\.gov.*\/DownloadPDF/i.test(url || "");
const readableSourceUrl = (report) => isPostOnlyPdf(report.pdf_download_url)
  ? report.source_page_url : (report.pdf_download_url || report.source_page_url);

function sourcePageUrl(report, page) {
  const url = readableSourceUrl(report);
  return url ? `${url.split("#")[0]}#page=${page}` : null;
}

function findingNode(f, reportId, report) {
  const head = el("div", { class: "finding-head" }, [
    el("span", { class: "dot " + (f.is_other_matter ? "other-dot" : "finding-dot"), "aria-hidden": "true" }),
    el("span", { class: "finding-title", text: f.title }),
    f.is_other_matter ? el("span", { class: "finding-flag", text: "Other matter" }) : null,
    reportId
      ? (() => {
          const b = el("button", {
            type: "button",
            class: "finding-link",
            title: "Copy a link to this finding",
            "aria-label": `Copy a link to finding ${f.index}: ${f.title}`,
            text: "¶",
          });
          b.addEventListener("click", async () => {
            try {
              await navigator.clipboard.writeText(permalinkFor(reportId, f.index));
              b.classList.add("copied");
            } catch (e) {
              console.error(e);
            }
            setTimeout(() => b.classList.remove("copied"), 1500);
          });
          return b;
        })()
      : null,
    reportId && report && readableSourceUrl(report)
      ? el("a", {
          class: "finding-source",
          href: readableSourceUrl(report),
          target: "_blank", rel: "noopener",
          "aria-label": `Official source for finding ${f.index}: ${f.title}`,
          text: "Source ↗",
        })
      : null,
  ]);
  const parts = [head];
  if (f.summary) parts.push(el("p", { class: "finding-summary", text: f.summary }));
  // The report's own wording is not held; FERC's yearly report describes the finding.
  if (!f.summary && f.yearly_report) parts.push(el("p", { class: "finding-summary" }, [
    `“${f.yearly_report.quote}” `,
    el("a", { class: "capture-note-link", href: f.yearly_report.source.url, target: "_blank", rel: "noopener",
      text: `${f.yearly_report.source.title}, PDF p. ${f.yearly_report.source.pdf_page} ↗` }),
  ]));
  const amount = fmtAmount(f.amount_usd);
  if (f.cost_to_customers || amount || (f.themes && f.themes.length)) {
    const tags = [];
    if (amount) {
      // Cited dollar figure: title carries the verbatim quote + source page it was located on.
      const tip = (f.amount_usd_quote ? '"' + f.amount_usd_quote + '"' : "Headline dollar figure") +
        (f.amount_usd_page != null ? ` (source p. ${f.amount_usd_page})` : "");
      tags.push(el("span", { class: "finding-tag amount-tag", title: tip, text: amount }));
    }
    if (f.cost_to_customers) tags.push(el("span", { class: "finding-tag cost-tag", title: COST_TIP, text: "Cost to customers" }));
    (f.themes || []).forEach((t) => tags.push(el("span", { class: "finding-tag", text: t })));
    parts.push(el("div", { class: "finding-tags" }, tags));
  }
  if (typeof f.amount_usd === "number" && Number.isFinite(f.amount_usd)
      && f.amount_usd >= 0 && Number.isInteger(f.amount_usd_page) && f.amount_usd_page > 0
      && typeof f.amount_usd_quote === "string" && f.amount_usd_quote.trim()) {
    const amount = new Intl.NumberFormat("en-US", {
      style: "currency", currency: "USD", maximumFractionDigits: 2,
    }).format(f.amount_usd);
    parts.push(el("details", { class: "amount-citation" }, [
      el("summary", { text: `Amount cited: ${amount} · PDF p. ${f.amount_usd_page}` }),
      el("blockquote", { text: f.amount_usd_quote }),
      el("p", { class: "citation-note", text: "A figure mentioned in this finding. Read the quote for its context and period." }),
      el("a", { class: "btn-secondary", href: sourcePageUrl(report, f.amount_usd_page),
        target: "_blank", rel: "noopener", text: `Read source · PDF p. ${f.amount_usd_page} ↗` }),
    ]));
  }
  if (f.recommendations && f.recommendations.length) {
    const recs = el("ul", { class: "recs" });
    f.recommendations.forEach((r) => {
      const kids = [el("span", { class: "rec-num", text: `Rec ${r.number}. ` }), r.text];
      // Page in the source document where the rec is discussed (PA M&O Exhibit I-2).
      if (r.source_page != null)
        kids.push(
          el("span", {
            class: "rec-page",
            text: ` (p. ${r.source_page})`,
            title: `Discussed on page ${r.source_page} of the source document`,
          })
        );
      recs.appendChild(el("li", { class: "rec" }, kids));
    });
    parts.push(recs);
  }
  return el("div", { class: "finding", id: reportId ? findingDomId(reportId, f.index) : null }, parts);
}

/* The source URL lives in the detail record (thread-only), so citations are only
   ever built where a thread is rendered.
   A1 — the citation carries the permalink as well as the official source URL: the
   source proves the quote, the permalink lets a fact-checker land on the exact
   view it was read in. */
function citationText(r, detail) {
  const kind = r.doc_type || (r.collection === "prudence_review" ? "FERC order" : r.collection === "state_audit" ? "Audit report" : "FERC Audit Report");
  const docket = r.docket_full || r.docket;
  return `${r.company}, ${kind}${docket ? ", Docket No. " + docket : ""}` +
    `${r.issued_date ? " (issued " + fmtDate(r.issued_date) + ")" : ""}. ${r.source ? r.source + ". " : ""}${detail.source_page_url}` +
    ` (via FERC Audit Explorer, ${permalinkFor(r.id)})`;
}

/* A small copy-to-clipboard button that reports success/failure in place. */
function copyButton(label, getText) {
  const btn = el("button", { type: "button", class: "btn-secondary", text: label });
  btn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(getText());
      btn.textContent = "Copied ✓";
    } catch (e) {
      console.error(e);
      btn.textContent = "Copy failed";
    }
    setTimeout(() => (btn.textContent = label), 1800);
  });
  return btn;
}

/* A1 — DOM ids. Report ids contain dots and other CSS-unsafe characters, so they
   are namespaced and only ever selected via getElementById (never a selector). */
const cardDomId = (reportId) => `r-${reportId}`;
const findingDomId = (reportId, index) => `f-${reportId}-${index}`;

/* A1 — the permalink for one report: the current view, plus this card open. An
   absolute URL, because the point is to paste it somewhere else.
   `findingIndex` (1-based) targets a single finding. It rides as routed state,
   NOT as a bare "#f-…" fragment: this app owns the fragment for routing, so an
   anchor link would replace the route and land on the default view. */
function permalinkFor(reportId, findingIndex) {
  const url = URLState.encode({ ...currentUrlState(), open: reportId, finding: findingIndex || null });
  return location.origin + location.pathname + url;
}

/* E1 — "See an issue? Report it": a prefilled GitHub issue (zero-backend
   analogue of ProPublica's "See an issue with the data? Contact Us"). The record
   id + docket travel in the body so a report is actionable without a round-trip. */
const ISSUE_URL = "https://github.com/pranava0x0/FERCforms/issues/new";
function reportIssueLink(r) {
  const body = [
    `Record: ${r.id}`,
    `Company: ${r.company}`,
    r.docket_full || r.docket ? `Docket: ${r.docket_full || r.docket}` : null,
    "",
    "What looks wrong?",
  ].filter((x) => x !== null).join("\n");
  const href = `${ISSUE_URL}?title=${encodeURIComponent(`Data issue: ${r.company} (${r.id})`)}&body=${encodeURIComponent(body)}`;
  return el("a", { class: "btn-secondary subtle", href, rel: "noopener", target: "_blank", text: "See an issue? Report it ↗" });
}

/* A2 — a mechanical one-line subject for the collapsed card. Composed only from
   fields the record already states (audit type/period, or document type); it
   never paraphrases a finding. Returns null when the record states neither. */
function cardSubject(r) {
  if (r.collection === "ferc_audit") {
    const bits = [];
    if (r.audit_type) bits.push((_ABBR[r.audit_type] || r.audit_type) + " audit");
    if (r.audit_period) bits.push(r.audit_period);
    return bits.length ? bits.join(" — ") : null;
  }
  return r.doc_type ? cap(r.doc_type) : null;
}

/* A2 — up to 3 theme chips + a "+N" overflow count. Themes are the best scent
   for both personas, and every report already carries its union at bake time. */
const THEME_CHIP_LIMIT = 3;
function cardThemeChips(r) {
  const themes = r.themes || [];
  if (!themes.length) return null;
  const shown = themes.slice(0, THEME_CHIP_LIMIT);
  const extra = themes.length - shown.length;
  return el("div", { class: "card-themes" }, [
    ...shown.map((t) => el("span", { class: "finding-tag", text: t })),
    extra ? el("span", { class: "finding-tag more-tag", title: themes.slice(THEME_CHIP_LIMIT).join(" · "), text: `+${extra}` }) : null,
  ]);
}

/* A4 — "More on {company}": mechanical counts of this company's OTHER records
   across collections, each a deep link (A1). This is the cross-collection view
   `cross_links.json` was baked for; computed here from the index instead, which
   is why that file is now retired rather than shipped unread (F6).
   Matches on the exact normalized `company` — the pipeline already normalizes it
   at structure time, so no fuzzy matching (and no false "same company" claims). */
function moreOnCompanyRow(r) {
  const others = state.reports.filter((x) => x.company === r.company && x.id !== r.id);
  if (!others.length) return null;
  const byCollection = new Map();
  others.forEach((x) => byCollection.set(x.collection, (byCollection.get(x.collection) || 0) + 1));

  const links = COLLECTIONS.filter((c) => byCollection.has(c.key)).map((c) => {
    const n = byCollection.get(c.key);
    const label = `${n} ${c.label.replace(" (Reference)", "")}${n === 1 ? "" : ""}`;
    const btn = el("button", { type: "button", class: "more-link", text: label });
    btn.addEventListener("click", () => {
      // Deep-link: that collection, filtered to this company. The whole move is
      // ONE navigation, so the intermediate states must not reach the URL —
      // resetFilters() calls applyFilters(), which would otherwise push an
      // unfiltered destination tab, and Back would land there instead of on the
      // report the user came from.
      withUrlSuppressed(() => {
        state.collection = c.key;
        state.open = null;
        resetFilters();
        state.filters.company = new Set([r.company]);
        renderCollectionSurfaces();
        syncControlsToState();
        applyFilters();
      });
      syncUrl(true);
      scrollToResults();
    });
    return btn;
  });

  return el("div", { class: "more-on" }, [
    el("span", { class: "more-lab", text: `More on ${r.company}` }),
    el("div", { class: "more-links" }, links),
  ]);
}

/* The expanded thread. Built from the lazily-fetched detail record, so it only
   runs on first open — which is also what keeps the whole-corpus render cheap. */
function threadNode(r, detail) {
  const rows = [];
  if (r.audit_period) rows.push(...kv("Audit period", r.audit_period, false));
  if (r.audit_type) rows.push(...kv("Audit type", _ABBR[r.audit_type] || r.audit_type, false));
  if (r.doc_type) rows.push(...kv("Document type", cap(r.doc_type), false));
  rows.push(...kv("Jurisdiction", r.jurisdiction || "—", !r.jurisdiction));
  if (r.functions && r.functions.length) rows.push(...kv("Function(s)", r.functions.map(cap).join(", "), false));
  if (r.forms && r.forms.length) rows.push(...kv("FERC forms", r.forms.map((f) => "No. " + f).join(", "), false));
  if (detail.page_count > 0) rows.push(...kv("Pages", String(detail.page_count), false));
  // A9 — surface the capture date on the card itself: "as of" is the difference
  // between absence-of-data and absence-of-issues.
  if (detail.captured_at) rows.push(...kv("Captured", fmtDate(detail.captured_at), false));
  rows.push(...kv("Source", r.source || detail.source_note || "Not stated", !(r.source || detail.source_note)));
  const root = el("details", { class: "thread-root" }, [
    el("summary", { text: "Document details" }),
    el("dl", {}, rows),
  ]);

  const findings = (detail.findings || []).length
    ? el("div", {}, detail.findings.map((f) => findingNode(f, r.id, {...r, ...detail})))
    : el("div", { class: "no-findings" }, [
        detail.ferc_stated?.findings === 0
          ? el("p", {}, [
              el("strong", { text: "FERC made no findings. " }),
              "The ",
              el("a", { href: detail.ferc_stated.source.url, target: "_blank", rel: "noopener", text: detail.ferc_stated.source.title }),
              ` (PDF p. ${detail.ferc_stated.source.pdf_page}) says this audit found no noncompliance.`,
            ])
          : detail.ferc_stated?.findings > 0
          ? el("p", {}, [
              el("strong", { text: "Findings not captured yet. " }),
              "FERC made findings in this audit, but this build has not extracted them. Read them in the full report via the links below.",
            ])
          : r.structured === false
          ? el("p", {}, [
              el("strong", { text: "Listed for reference. " }),
              "This document is captured with its source for the pattern library; in this build it isn’t machine-parsed into individual findings — read the full report via the link below.",
            ])
          : el("p", {}, [
              el("strong", { text: "No findings extracted. " }),
              "This audit may have raised no noncompliance issues, or they aren’t yet machine-readable from the source PDF in this build — read the original via the links below.",
            ]),
        // Reference records carry descriptor-derived theme tags (from the document
        // type + source note shown on this card) — surface them like finding tags.
        r.themes && r.themes.length
          ? el("div", { class: "finding-tags" }, r.themes.map((t) => el("span", { class: "finding-tag", text: t })))
          : null,
      ]);

  const evidence = detail.topic_evidence;
  const excerpts = evidence?.excerpts || [];
  const topicNodes = excerpts.length ? el("section", { class: "topic-evidence", "aria-label": "Source topic excerpts" }, [
    el("h3", { text: `Source topic excerpts · ${evidence.document_label}` }),
    el("p", { class: "citation-note", text: "Keyword matches for further reading. A passage may describe an applicant or staff position; inclusion does not mean the commission adopted it." }),
    ...excerpts.map((e) => el("details", { class: "amount-citation" }, [
      el("summary", { text: `${e.theme} · PDF p. ${e.pdf_page}` }),
      el("blockquote", { text: e.quote }),
      el("p", { class: "citation-note", text: `Matched term: “${e.keyword}” · PDF page numbers include covers.` }),
      el("a", { class: "btn-secondary", href: sourcePageUrl({...r, ...detail}, e.pdf_page), target: "_blank", rel: "noopener", text: `Read source · PDF p. ${e.pdf_page} ↗` }),
    ])),
  ]) : null;

  // E1 — the source triplet leads (ProPublica's per-filing pattern): the official
  // document first, then the ways to carry it away.
  // Labels follow the URL, not a jurisdiction field: eLibrary's DownloadPDF is a
  // POST endpoint, so it is never offered as a plain "Read document" link.
  const onELibrary = /elibrary\.ferc\.gov/i.test(detail.source_page_url || "");
  const sourceLabel = onELibrary ? "View on eLibrary ↗" : "View source ↗";
  const postOnly = isPostOnlyPdf(detail.pdf_download_url);
  const footer = el("div", { class: "thread-footer" }, [
    el("a", { class: "btn-secondary primary", href: detail.source_page_url, rel: "noopener", target: "_blank", text: sourceLabel }),
    !postOnly && detail.pdf_download_url && detail.pdf_download_url !== detail.source_page_url
      ? el("a", { class: "btn-secondary", href: detail.pdf_download_url, rel: "noopener", target: "_blank", text: "Read document ↗" })
      : null,
    detail.archived_via
      ? el("a", { class: "btn-secondary", href: detail.archived_via, rel: "noopener", target: "_blank", text: "View Wayback snapshot ↗" })
      : null,
    copyButton("Copy citation", () => citationText(r, detail)),
    copyButton("Copy link", () => permalinkFor(r.id)),
    reportIssueLink(r),
  ]);

  return el("div", { class: "thread" }, [footer, statedCountNote(r, detail), findings, topicNodes, root, moreOnCompanyRow(r)]);
}

/* Fill a card's thread on first expand. The detail file is usually already warm
   (prefetchDetails), so this resolves synchronously-ish; the placeholder only
   shows on a cold or slow fetch. */
async function fillThread(card, r) {
  if (card.dataset.filled) return;
  card.dataset.filled = "1";
  const detail = detailOf(r);
  if (detail) {
    card.appendChild(threadNode(r, detail));
    return;
  }
  const pending = el("div", { class: "thread thread-pending" }, [el("p", { class: "muted-cell", text: "Loading findings…" })]);
  card.appendChild(pending);
  try {
    await ensureDetails(r.collection);
    const loaded = detailOf(r);
    if (!loaded) throw new Error(`no detail record for ${r.id}`);
    pending.replaceWith(threadNode(r, loaded));
  } catch (e) {
    console.error(e);
    // Fail loud and offer a way out rather than leaving a dead "Loading…".
    const retry = el("button", { type: "button", class: "link-btn", text: "Retry" });
    retry.addEventListener("click", () => {
      pending.remove();
      delete card.dataset.filled;
      fillThread(card, r);
    });
    pending.replaceChildren(el("p", {}, ["Couldn’t load this report’s findings. ", retry]));
  }
}

/* Navigation review 2026-12-07: a keyword search showed WHICH reports matched but
   not where, so reaching the matching finding cost 11/7/7 steps. While a search is
   active, the collapsed card names the first matching finding (verbatim title)
   and links to it; the link is a real permalink, so it can also be copied. */
function searchMatchLine(r) {
  const hits = searchHits(r);
  if (!hits) return null;
  const go = (findingIndex) => (e) => {
    e.preventDefault();   // inside <summary>: don't also toggle the card closed
    e.stopPropagation();
    state.open = r.id;
    state.finding = findingIndex || null;
    syncUrl(false);
    revealOpenReport();
  };
  if (hits.findings.length) {
    const f = hits.findings[0];
    const more = hits.findings.length - 1;
    const href = URLState.encode({ ...currentUrlState(), open: r.id, finding: f.index });
    return el("p", { class: "match-line" }, [
      el("span", { class: "match-label", text: "Matches " }),
      el("a", { class: "match-link", href, onclick: go(f.index),
        "aria-label": `Go to matching finding ${f.index}: ${f.title}`, text: `Finding ${f.index}: ${f.title}` }),
      more > 0 ? el("span", { class: "match-more", text: ` · ${more} more matching finding${more === 1 ? "" : "s"}` }) : null,
    ]);
  }
  if (hits.excerpt) {
    const href = URLState.encode({ ...currentUrlState(), open: r.id, finding: null });
    return el("p", { class: "match-line" }, [
      el("span", { class: "match-label", text: "Matches " }),
      el("a", { class: "match-link", href, onclick: go(null),
        text: `a source topic excerpt · PDF p. ${hits.excerpt.pdf_page}` }),
    ]);
  }
  return null;
}

const STATED_TIP = "Held here, out of the number FERC states in its yearly Report on Enforcement";

/* FERC prints how many findings and recommendations each audit made. When this
   library holds fewer, the thread says so before the findings and links the page. */
function statedCountNote(r, detail) {
  const s = detail.ferc_stated;
  if (!s) return null;
  const held = `${r.finding_count} finding${r.finding_count === 1 ? "" : "s"} and ${r.rec_count} recommendation${r.rec_count === 1 ? "" : "s"}`;
  const shared = (s.shared_by || []).length;
  const short = shared ? r.rec_count === 0 : s.findings > r.finding_count || s.recommendations > r.rec_count;
  if (!short) return null;
  const total = `${s.findings} finding${s.findings === 1 ? "" : "s"} and ${s.recommendations} recommendation${s.recommendations === 1 ? "" : "s"}`;
  return el("div", { class: "capture-note" }, [
    el("p", {}, [
      el("strong", { text: "Partly captured. " }),
      shared
        ? `FERC counts ${total} across ${shared} related audits (${s.shared_by.join(", ")}). This page holds ${held} for this one. `
        : `FERC counts ${total} in this audit. This page holds ${held}. `,
      "Read the full report on eLibrary for the rest.",
    ]),
    el("a", { class: "capture-note-link", href: s.source.url, target: "_blank", rel: "noopener",
      text: `${s.source.title}, PDF p. ${s.source.pdf_page} ↗` }),
  ]);
}

function cardNode(r) {
  const card = el("details", { class: "card", id: cardDomId(r.id) });
  if (r.cost_to_customers) card.classList.add("has-cost"); // A2 — amber edge tick

  const docket = r.docket_full || r.docket;
  // Sub-meta: docket (if any) · issued date · source (for non-FERC provenance).
  // Each segment is its own node so it can wrap BETWEEN segments but never mid-phrase (F9/B3).
  const subBits = [];
  if (docket) subBits.push(el("span", { class: "sub-bit docket-bit", text: `Docket No. ${docket}` }));
  subBits.push(el("span", { class: "sub-bit", text: `Issued ${fmtDate(r.issued_date, true)}` }));
  if (r.collection !== "ferc_audit" && r.source) subBits.push(el("span", { class: "sub-bit", text: r.source }));

  // Status pill: real findings → count; metadata-only legal doc → "read source";
  // otherwise a genuinely finding-free audit.
  const findingsShort = r.findings_stated > r.finding_count;
  const statusPill = findingsShort
    ? el("span", { class: "pill muted", title: STATED_TIP, text: `${r.finding_count} of ${r.findings_stated} findings` })
    : r.finding_count > 0
    ? el("span", { class: "pill solid", text: `${r.finding_count} finding${r.finding_count === 1 ? "" : "s"}` })
    : r.findings_stated === 0
      ? el("span", { class: "pill muted", title: STATED_TIP, text: "FERC made no findings" })
    : r.structured === false
      ? el("span", { class: "pill muted", text: "Listed for reference" })
      : el("span", { class: "pill muted", text: "No findings extracted" });

  // F2 — a "0 recs" pill reads as "auditors made no recommendations", which is
  // false for essentially every FERC audit; it really means recs weren't parsed.
  // Render the pill only when recommendations were actually extracted.
  // Where FERC states its own count and more were made than are held, say both.
  const recPill = r.recs_stated > r.rec_count
    ? el("span", { class: "pill muted", title: STATED_TIP, text: `${r.rec_count} of ${r.recs_stated} recs` })
    : r.rec_count > 0
    ? el("span", { class: "pill outline", text: `${r.rec_count} rec${r.rec_count === 1 ? "" : "s"}` })
    : null;

  const amount = fmtAmount(r.amount_max);

  const summary = el("summary", { class: "card-summary" }, [
    el("div", { class: "source-line" }, [
      el("span", { class: "avatar", "aria-hidden": "true", text: initials(r.company) }),
      el("span", { class: "source-meta" }, [
        el("span", { class: "company", text: r.company }),
        el("span", { class: "sub-meta" }, subBits),
      ]),
      r.source_url ? el("a", { class: "card-source", href: r.source_url, target: "_blank", rel: "noopener noreferrer", text: "Source", "aria-label": `Official source for ${r.company}` }) : null,
      el("span", { class: "disclosure" }, [el("span", { class: "chev", "aria-hidden": "true", text: "▾" })]),
    ]),
    cardSubject(r) ? el("p", { class: "headline", text: cardSubject(r) }) : null,
    el("div", { class: "chips" }, [
      r.doc_type ? el("span", { class: "pill kind", text: cap(r.doc_type) })
        : r.audit_type ? el("span", { class: "pill kind", text: _ABBR[r.audit_type] || r.audit_type }) : null,
      statusPill,
      recPill,
      amount ? el("span", { class: "pill amount", title: "Largest dollar figure cited in this report's findings, as stated in the report", text: amount }) : null,
      r.cost_to_customers ? el("span", { class: "pill cost", title: COST_TIP, text: "Cost to customers" }) : null,
      ...(r.functions || []).map((fn) => el("span", { class: "pill func", text: fn })),
    ]),
    cardThemeChips(r),
    searchMatchLine(r),
  ]);

  card.appendChild(summary);
  card.addEventListener("toggle", () => {
    if (card.open) {
      fillThread(card, r);
      state.open = r.id;
    } else if (state.open === r.id) {
      state.open = state.finding = null;
    }
    // Opening a report is a citable view (A1), but NOT a navigation the user
    // should have to press Back through — replace, don't push.
    syncUrl(false);
  });
  return card;
}

/* The ledger's header row is rendered from LEDGER_COLUMNS (never hand-listed —
   anything enumerating a fixed list iterates the source array,
   or the header and the cells drift apart). */
function renderLedgerHead() {
  const head = document.getElementById("ledger-head");
  if (!head || head.childElementCount) return; // static across renders
  head.replaceChildren(
    el("tr", {}, LEDGER_COLUMNS.map((c) =>
      // Same class as the column's <td> (c.cellClass) so a tablet-width column
      // rule applies to the whole column under table-layout:fixed, which sizes
      // columns from the header row — a header with no matching class was
      // invisible to those rules (regression fixed 2026-08-09, see ISSUES.md).
      el("th", { scope: "col", class: [c.numeric ? "lg-num" : null, c.cellClass].filter(Boolean).join(" ") || null, text: c.label })
    ))
  );
}

/* ---------- ledger view (A3) ---------- */
/* The analyst scan mode: one row per report, ~10x cheaper than a card and ~5x
   denser. Same baked data, same filters, same sort — only the renderer differs.
   Desktop/tablet only: below 640px it falls back to the stream, so there is one
   renderer per viewport class rather than two DOM trees.
   Clicking a row deep-links (A1) to the stream card, which is where the verbatim
   thread lives — the ledger is for finding the row, not reading it. */
const LEDGER_MIN_WIDTH = 640;
const ledgerAvailable = () => window.innerWidth >= LEDGER_MIN_WIDTH;
const useLedger = () => state.view === "ledger" && ledgerAvailable();

const LEDGER_COLUMNS = [
  { key: "issued", label: "Issued", cellClass: "lg-date", cell: (r) => el("td", { class: "lg-date", text: fmtDate(r.issued_date, true) }) },
  {
    key: "company", label: "Company", cellClass: "lg-co",
    // Truncation lives on a nested block span, not the <td> itself: text-overflow
    // on a bare table-cell box is unreliable across engines (the same reason the
    // Issues column already does this via .lg-theme-text) — found 2026-08-09 when
    // overflow/text-overflow set directly on .lg-co clipped visually but the cell's
    // intrinsic content width still leaked into the table's layout/scrollWidth.
    cell: (r) => el("td", { class: "lg-co" }, [el("span", { class: "lg-co-text", title: r.company, text: r.company })]),
  },
  {
    key: "docket", label: "Docket", cellClass: "lg-docket",
    // Same nested-span truncation as Company — some state dockets are dual
    // case numbers ("OAH 21-2500-39686 / MPUC E-015/GRE-23-155", 41 chars)
    // that would otherwise overflow a narrow tablet column.
    cell: (r) => {
      const full = r.docket_full || r.docket || "—";
      return el("td", { class: "lg-docket" }, [el("span", { class: "lg-docket-text", title: full, text: full })]);
    },
  },
  // Density is the whole point of this view, so the type is the SHORT form here
  // ("FA"/"PA", not "Non-financial (PA)", which wraps to three lines and triples
  // the row height). The full label rides in the title attribute.
  {
    key: "type", label: "Type", cellClass: "lg-type",
    cell: (r) => {
      const full = r.doc_type ? cap(r.doc_type) : (_ABBR[r.audit_type] || r.audit_type || "—");
      // FERC's short form is a 2-letter abbreviation ("FA"/"PA"); every other
      // collection has no audit_type, so `short` fell through to the FULL
      // doc_type sentence with no truncation span — the same overflow bug as
      // Company/Docket, just missed on the first pass (found re-verifying at
      // desktop width after fixing those two, 2026-08-09).
      const short = r.audit_type === "financial" ? "FA" : r.audit_type === "non-financial" ? "PA" : full;
      return el("td", { class: "lg-type" }, [el("span", { class: "lg-type-text", title: full, text: short })]);
    },
  },
  {
    // "Findings" (8 chars, uppercase + letter-spacing per .ledger th) doesn't
    // fit a numeric column's width — it painted 17px past its cell at 1280px,
    // silently covered by the next header's opaque sticky background rather
    // than visibly broken (found in code review, 2026-08-10). Abbreviated to
    // match "Recs"'s existing precedent, rather than widening the column and
    // squeezing the truncatable ones (Company/Docket/Type/Issues, which have
    // a title-attribute fallback numeric cells don't).
    key: "findings", label: "Find.", numeric: true, cellClass: "lg-findings",
    cell: (r) => el("td", { class: "lg-num lg-findings" }, [
      r.finding_count > 0
        ? el("span", { text: String(r.finding_count) })
        : el("span", { class: "muted-cell", text: r.structured === false ? "ref." : "0" }),
    ]),
  },
  // F2 again: no recs parsed is not "0 recommendations" — show a dash, not a zero.
  { key: "recs", label: "Recs", numeric: true, cell: (r) => r.recs_stated > r.rec_count
    // "19+" keeps the column's width; the title gives FERC's full count.
    ? el("td", { class: "lg-num", title: `${r.rec_count} of ${r.recs_stated}. ${STATED_TIP}`, text: r.rec_count > 0 ? `${r.rec_count}+` : "—" })
    : el("td", { class: "lg-num", text: r.rec_count > 0 ? String(r.rec_count) : "—" }) },
  {
    // cellClass is load-bearing, not decoration (bot-caught, 2026-08-10):
    // without it the "$" header only gets the "lg-num" class from `numeric`,
    // so table-layout:fixed sizes the whole column from lg-num's narrower
    // width — the .lg-amt CSS rule (meant to be wider, for "$109M"-class
    // figures) never reaches the header row that actually governs column
    // width. Body cells looked fine in isolation only because they carry
    // BOTH classes and .lg-amt's declaration wins the cascade there; the
    // header's missing class was the actual bug (same class as the
    // "Findings" header fix earlier in this PR — a column's *-text
    // truncating span hides a too-narrow column instead of fixing it).
    key: "amount", label: "$", numeric: true, cellClass: "lg-amt",
    // Nested truncating span, same defensive pattern as Company/Docket/Type —
    // a percentage column width is occasionally a sub-pixel short of a wide
    // figure like "$109M" (rounding, not a budgeting error); this just clips
    // cleanly instead of a 1-2px paint spill.
    cell: (r) => el("td", { class: "lg-num lg-amt" }, [el("span", { class: "lg-amt-text", text: fmtAmount(r.amount_max) || "—" })]),
  },
  {
    key: "themes", label: "Issues", cellClass: "lg-themes",
    cell: (r) => el("td", { class: "lg-themes" }, [
      el("span", { class: "lg-theme-text", title: (r.themes || []).join(" · "), text: (r.themes || []).slice(0, 2).join(" · ") || "—" }),
      (r.themes || []).length > 2 ? el("span", { class: "lg-more", text: ` +${r.themes.length - 2}` }) : null,
    ]),
  },
];

function ledgerRow(r) {
  const tr = el("tr", { class: "lg-row" + (r.cost_to_customers ? " has-cost" : ""), tabindex: "0", "data-id": r.id });
  LEDGER_COLUMNS.forEach((c) => tr.appendChild(c.cell(r)));
  const open = () => {
    state.view = "stream";      // the thread lives in the stream
    state.open = r.id;
    applyFilters();
    syncUrl(true);
    revealOpenReport();
  };
  tr.addEventListener("click", open);
  tr.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); }
  });
  return tr;
}

/* ---------- render stream ---------- */
/* B1 — the stream appends cards in pages behind an IntersectionObserver sentinel
   rather than rendering every match at once (123 cards on the FERC tab produced
   multi-second blank frames). Filtering stays whole-corpus, so the result count
   is always exact — only the DOM append is chunked. */
const PAGE_SIZE = 20;
const LEDGER_PAGE_SIZE = 60; // rows are ~10x cheaper than cards
const _render = { visible: [], shown: 0, observer: null, sentinel: null };

function appendPage() {
  const ledger = useLedger();
  // Rows go in the <tbody>; cards go straight in the stream container.
  const host = ledger ? document.getElementById("ledger-body") : document.getElementById("stream");
  if (!host) return;
  const size = ledger ? LEDGER_PAGE_SIZE : PAGE_SIZE;
  const next = _render.visible.slice(_render.shown, _render.shown + size);
  if (!next.length) return;
  const frag = document.createDocumentFragment();
  next.forEach((r) => frag.appendChild(ledger ? ledgerRow(r) : cardNode(r)));
  host.appendChild(frag);
  _render.shown += next.length;

  // Re-open the deep-linked report whenever its card is (re)created — renderStream
  // rebuilds every card on any filter/sort change, which used to silently close it
  // while `state.open` and the URL still said it was open, so the permalink no
  // longer described the page. Set AFTER insertion so the toggle fires and the
  // thread lazy-loads; setting `open` at construction skips the event entirely.
  if (!ledger && state.open) {
    const card = next.some((r) => r.id === state.open) ? document.getElementById(cardDomId(state.open)) : null;
    if (card && !card.open) card.open = true;
  }
  if (_render.shown >= _render.visible.length) {
    // Everything rendered — retire the sentinel so the observer stops firing.
    if (_render.observer) _render.observer.disconnect();
    if (_render.sentinel) _render.sentinel.hidden = true;
  }
}

function renderStream(visible) {
  const stream = document.getElementById("stream");
  const ledger = document.getElementById("ledger");
  const asLedger = useLedger();
  _render.visible = visible;
  _render.shown = 0;

  // One renderer is live at a time; the other is emptied so it can't hold a stale
  // (and invisibly tall) DOM tree.
  stream.replaceChildren();
  document.getElementById("ledger-body").replaceChildren();
  stream.hidden = asLedger;
  ledger.hidden = !asLedger;
  renderLedgerHead();

  // The sentinel is a static element that sits AFTER both containers, so it is
  // always below whichever renderer is live. (Anchoring it to #stream would put
  // it above the ledger table, where it intersects immediately and pages the
  // whole result set in one go.)
  _render.sentinel = document.getElementById("stream-sentinel");
  _render.sentinel.hidden = false;

  if (!_render.observer && "IntersectionObserver" in window) {
    // rootMargin pre-renders the next page before the sentinel is on screen, so
    // fast scrolling doesn't reach the end of the list first.
    _render.observer = new IntersectionObserver(
      (entries) => { if (entries.some((e) => e.isIntersecting)) appendPage(); },
      { rootMargin: "600px 0px" }
    );
  }
  appendPage();
  if (_render.observer) _render.observer.observe(_render.sentinel);
  // No IntersectionObserver (very old browser): render everything rather than
  // silently truncating the corpus.
  else while (_render.shown < _render.visible.length) appendPage();
}

/* A1 — a shared link must land on its report even when the pager hasn't reached
   it yet (an `open=` id can be card #87 of 123). Render pages until it exists,
   then expand + scroll to it. Bounded by the result length, so a stale id in an
   old link just does nothing rather than spinning. */
function revealOpenReport() {
  const id = state.open;
  if (!id) return;
  // The ledger renders rows, never a card with this id — without this guard the
  // loop below never finds its target and pages the ENTIRE result set in.
  if (useLedger()) return;
  if (!_render.visible.some((r) => r.id === id)) return; // not in this filter set
  while (_render.shown < _render.visible.length && !document.getElementById(cardDomId(id))) appendPage();
  const card = document.getElementById(cardDomId(id));
  if (!card) return;
  card.open = true;
  // Start rendering here: the queued toggle event must not race the link scroll.
  const threadReady = fillThread(card, _render.visible.find((r) => r.id === id));
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const behavior = reduce ? "auto" : "smooth";
  card.scrollIntoView({ behavior, block: "start" });

  // A finding target needs the thread to exist first, and the thread is filled
  // asynchronously (the detail file may still be in flight). Wait for the fetch
  // and DOM insertion rather than only waiting for the network response.
  if (!state.finding) return;
  const target = findingDomId(id, state.finding);
  threadReady
    .then(() => {
      if (state.open !== id || !card.isConnected) return;
      const node = document.getElementById(target);
      if (node) (node.querySelector(".finding-head") || node).scrollIntoView({ behavior, block: "center" });
    })
    .catch((e) => console.error(e)); // the report is open; only the scroll is lost
}

function applyFilters() {
  const visible = sortReports(state.reports.filter(matches));
  // An `open` report that the new filters exclude is no longer describable by
  // this view — drop it before rendering, so the URL can't keep advertising a
  // report the page doesn't show. (A report still in the set is re-opened by
  // appendPage as its card is rebuilt.)
  if (state.open && !visible.some((r) => r.id === state.open)) state.open = state.finding = null;
  renderStream(visible);

  const findings = visible.reduce((n, r) => n + r.finding_count, 0);
  document.getElementById("result-count").textContent =
    `${visible.length} report${visible.length === 1 ? "" : "s"} · ${findings} finding${findings === 1 ? "" : "s"}`;

  // Empty-state copy depends on WHY it's empty: a tab with no documents at all
  // gets the collection's "coming soon" line (and no Clear-filters button);
  // a filtered-to-nothing tab keeps the filter-clearing prompt.
  const collectionEmpty = collectionReports().length === 0;
  const def = COLLECTIONS.find((c) => c.key === state.collection);
  const emptyMsg = document.getElementById("empty-msg");
  emptyMsg.replaceChildren(collectionEmpty && def ? def.empty : "No reports match these filters.");
  // A carried search/jurisdiction/company that finds nothing here may match
  // elsewhere: name those tabs (plain counts) rather than leave a dead end.
  if (!visible.length && !collectionEmpty && carriedActive()) {
    const elsewhere = COLLECTIONS.filter((c) => c.key !== state.collection)
      .map((c) => [c, state.reports.filter((r) => r.collection === c.key && matchesCarried(r)).length])
      .filter(([c, n]) => n > 0 && !(state.filters.search && !state.details[c.key]));
    if (elsewhere.length) {
      emptyMsg.replaceChildren("Nothing in this tab. Found in: ");
      elsewhere.forEach(([c, n], i) => {
        if (i) emptyMsg.append(", ");
        emptyMsg.append(el("button", { type: "button", class: "link-btn", text: `${c.label} (${n})`,
          onclick: () => switchCollection(c.key) }));
      });
      emptyMsg.append(".");
    }
  }
  document.getElementById("empty-reset").hidden = collectionEmpty;
  document.getElementById("empty-state").hidden = visible.length !== 0;

  renderThemePanel();
  renderActiveFilters();
  updateTabCounts();
  syncTopicSelect();
  const activeCount = _GROUP_ORDER.reduce((n, g) => n + state.filters[g].size, 0) + (state.filters.search ? 1 : 0);
  const ft = document.getElementById("filters-toggle");
  if (ft) ft.textContent = activeCount ? `Filters · ${activeCount}` : "Filters";

  // Every narrowing of the stream is a view worth citing and going back from.
  // No-ops when the URL already matches, or when the URL is what caused this.
  syncUrl(true);
}

/* ---------- hero trust line (E1) ---------- */
/* The genre's credibility stat, above the search box: what's in here, from whom,
   over what period, how fresh. Every number is a corpus count, never a claim. */
function renderTrustLine() {
  const host = document.getElementById("trust-line");
  if (!host) return;
  const m = state.meta || {};
  const total = Object.values(m.by_collection || {}).reduce((a, b) => a + b, 0);
  host.replaceChildren(
    el("strong", { text: `${total} public documents` }),
    document.createTextNode(` · Updated ${fmtDate(m.generated_at, true)}`)
  );
}

/* ---------- footer ---------- */
function renderFooter() {
  const m = state.meta;
  const bc = m.by_collection || {};
  const colParts = COLLECTIONS.map((c) => `${bc[c.key] != null ? bc[c.key] : 0} ${c.label}`).join(" · ");
  document.getElementById("footer-meta").textContent =
    `${colParts}. FERC listing captured ${fmtDate(m.listing_captured_at)}; built ${fmtDate(m.generated_at)}.`;
  if (m.source) document.getElementById("footer-link").href = m.source;
}

/* ---------- theme toggle + mobile filters ---------- */
function wireChrome() {
  document.getElementById("jurisdiction").addEventListener("change", e => {
    state.filters.jurisdiction.clear();
    if (e.target.value) state.filters.jurisdiction.add(e.target.value);
    renderPatternsBand(); applyFilters(); syncUrl(true);
  });
  const topicSel = document.getElementById("topic");
  if (topicSel) topicSel.addEventListener("change", (e) => {
    if (e.target.value === "__multi") return;
    state.filters.theme = new Set(e.target.value ? [e.target.value] : []);
    syncControlsToState();
    applyFilters();
  });
  const toggle = document.getElementById("theme-toggle");
  toggle.addEventListener("click", () => {
    const dark = document.documentElement.getAttribute("data-theme") === "dark";
    document.documentElement.setAttribute("data-theme", dark ? "light" : "dark");
    try { localStorage.setItem("ferc-theme", dark ? "light" : "dark"); } catch (e) {}
  });

  const fToggle = document.getElementById("filters-toggle");
  const filters = document.getElementById("filters");
  const backdrop = document.getElementById("filters-backdrop");
  const sheetMode = window.matchMedia("(max-width: 1023px)");
  const syncInert = () => { filters.inert = sheetMode.matches && !filters.classList.contains("open"); };
  const setFilters = (open) => {
    filters.classList.toggle("open", open);
    syncInert();
    fToggle.setAttribute("aria-expanded", open ? "true" : "false");
    if (backdrop) backdrop.hidden = !open;
  };
  syncInert();
  sheetMode.addEventListener("change", syncInert);
  fToggle.addEventListener("click", () => setFilters(!filters.classList.contains("open")));
  if (backdrop) backdrop.addEventListener("click", () => setFilters(false));
  const sheetClose = document.getElementById("sheet-close");
  if (sheetClose) sheetClose.addEventListener("click", () => setFilters(false));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && filters.classList.contains("open")) setFilters(false);
  });

  // Tablist keyboard support (Left/Right/Home/End move between collection tabs).
  const tabsNav = document.getElementById("tabs");
  if (tabsNav) {
    tabsNav.addEventListener("keydown", (e) => {
      const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
      if (!keys.includes(e.key)) return;
      e.preventDefault();
      const tabs = [...tabsNav.querySelectorAll(".tab")];
      const i = tabs.findIndex((t) => t.dataset.collection === state.collection);
      let n = i;
      if (e.key === "ArrowLeft") n = (i - 1 + tabs.length) % tabs.length;
      else if (e.key === "ArrowRight") n = (i + 1) % tabs.length;
      else if (e.key === "Home") n = 0;
      else if (e.key === "End") n = tabs.length - 1;
      switchCollection(tabs[n].dataset.collection);
      tabs[n].focus();
    });
  }

  // A11 — debounce: re-filtering the corpus on every keystroke compounds F4.
  // Searching also needs finding bodies, so the active tab's detail file is
  // fetched (once) before the filter runs; a failed fetch degrades to matching
  // company/docket only rather than blocking the search box.
  const onSearch = (value) => {
    clearTimeout(_searchTimer);
    _searchTimer = setTimeout(async () => {
      const seq = ++_searchSeq;
      // The awaited file must be the one matches() will read. A search carries
      // across tabs, so a tab switch mid-fetch means loading THAT tab's file
      // before applying, not dropping the query the box still shows.
      if (value) {
        let collection;
        do {
          collection = state.collection;
          try { await ensureDetails(collection); } catch (e) { console.error(e); }
          // Bail if a newer keystroke or a filter reset happened meanwhile.
          if (seq !== _searchSeq) return;
        } while (collection !== state.collection);
      }
      state.filters.search = value;
      applyFilters();
      if (value) loadSearchCounts();
    }, SEARCH_DEBOUNCE_MS);
  };
  document.querySelectorAll(".search-input").forEach((input) =>
    input.addEventListener("input", (e) => onSearch(e.target.value))
  );

  // A3 — sort control. Pure client-side reorder of the current result set.
  const sortSel = document.getElementById("sort");
  if (sortSel) {
    sortSel.replaceChildren(
      ...Object.entries(SORTS).map(([k, { label }]) => el("option", { value: k, text: label }))
    );
    sortSel.value = state.sort;
    sortSel.addEventListener("change", (e) => {
      state.sort = e.target.value;
      applyFilters();
      scrollToResults();
    });
  }

  document.getElementById("reset-filters").addEventListener("click", resetFilters);
  document.getElementById("empty-reset").addEventListener("click", resetFilters);

  // A3 — view toggle. `state.view` persists in the URL even below 640px (where
  // useLedger() falls back to the stream), so a ledger link opened on a phone
  // reads as the stream and returns to the ledger on a desktop.
  document.querySelectorAll(".view-btn").forEach((btn) =>
    btn.addEventListener("click", () => {
      state.view = btn.dataset.view;
      // An open card can't survive into the ledger — leaving `open` set put an id
      // in the URL that the ledger can't represent (and that a reload then tried,
      // and failed, to page to).
      if (useLedger()) state.open = state.finding = null;
      syncViewToggle();
      applyFilters();
      syncUrl(true);
    })
  );
  // The toggle is meaningless below the ledger breakpoint — hide it there, and
  // re-render if a resize crosses the line while the ledger is selected.
  const ledgerMQ = matchMedia(`(min-width: ${LEDGER_MIN_WIDTH}px)`);
  ledgerMQ.addEventListener("change", () => {
    // Crossing the breakpoint is a third way into the ledger, so it needs the same
    // cleanup as the toggle: a `view=ledger` link opened on a phone renders the
    // stream, where a card CAN be opened — resizing up then rendered the ledger
    // while `open` stayed in the URL, unrepresentable here and reopening
    // unexpectedly on the way back down.
    if (useLedger()) state.open = state.finding = null;
    syncViewToggle();
    if (state.view === "ledger") {
      applyFilters();
      syncUrl(false); // a resize isn't a navigation — correct the URL, don't push
    }
  });

  // The rail is a <form> for the fieldset/legend semantics, not to
  // submit anything — there is no server. Once it contained a lone text input
  // ("Find a company…"), Enter triggered IMPLICIT form submission and reloaded the
  // document, throwing away the whole filtered view. Nothing else here submits, so
  // block it at the form rather than per-input.
  const filterForm = document.getElementById("filter-form");
  if (filterForm) filterForm.addEventListener("submit", (e) => e.preventDefault());

  // A4 — search WITHIN the company facet. Re-renders the chip list only; it does
  // not filter the stream (that's what picking a chip does).
  const coSearch = document.getElementById("company-search");
  if (coSearch) coSearch.addEventListener("input", () => renderCompanyFacet(collectionReports()));

  const toTop = document.getElementById("to-top");
  if (toTop) toTop.addEventListener("click", scrollToTop);
}

/* ---------- init ---------- */
(async function init() {
  wireChrome();
  try {
    await load();
  } catch (e) {
    console.error(e);
    // B4 — a dead "Failed to load data." leaves no way forward; offer a retry.
    const count = document.getElementById("result-count");
    count.textContent = "Failed to load data. ";
    const retry = el("button", { type: "button", class: "link-btn", text: "Retry" });
    retry.addEventListener("click", () => location.reload());
    count.appendChild(retry);
    return;
  }
  renderTabs();
  renderTrustLine();
  renderFooter();

  // A1 — the URL is the source of truth at load: restore the shared view before
  // the first render, so a deep link never paints the default view first.
  await restoreFromUrl();
  syncUrl(false);        // canonicalize (drops junk params, sorts values)
  prefetchDetails(state.collection);

  // Back/forward walks the filter states the user moved through.
  window.addEventListener("popstate", () => {
    // Same class as the reset/tab-switch race: a debounced search awaiting its
    // detail fetch would land AFTER the history restore and overwrite it, pushing
    // the user back into the query they just navigated away from — and it passes
    // the collection guard whenever Back stays on the same tab.
    cancelPendingSearch();
    restoreFromUrl();
  });
})();

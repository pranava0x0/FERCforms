"""Interaction cost of reaching leaf nodes on the FERC Document Analysis public site.

Adapted from an interaction-cost harness used in a sibling project
(same 375x812 / 768x1024 / 1280x800 devices).
Standalone: serves the worktree's docs/ on 127.0.0.1:<ephemeral> from a thread,
drives headless Chromium, shuts the server down at the end. Read-only toward the
repo; writes only into OUT_DIR.

Every task starts cold on index.html (or the stated deep link), the way a reader
arrives, and follows the shortest realistic path. Counted:

  taps         every click/tap/Enter, including opening a closed <details>
  selects      a native <select> pick (also counted as 2 taps: open + choose)
  types        one per query typed (tapping into the box counts as a tap)
  swipes       vertical scrolls, in units of 75% of the visible band (the band
               excludes the sticky header and the phone's fixed bottom toolbar)
  hswipes      horizontal scrolls (patterns rail / tab strip on touch layouts)
  navigations  full document loads after the first (index -> transmission.html)
  elapsed_ms   wall time from the cold goto through the final target, including
               data loading and this harness's settle waits. A path time, not a
               human reading time.

Source links to official PDFs are "activated" (counted as one tap, href checked
to be absolute http(s)) but not followed: the harness blocks all non-loopback
requests so it never touches a government server.

    PY=<any Python 3.10+ with Playwright and a Chromium build>
    $PY scripts/interaction_cost.py                 # all devices, tasks, checks
    $PY scripts/interaction_cost.py --device mobile --task pattern_topic --no-shots
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import logging
import math
import socketserver
import threading
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from time import perf_counter
from typing import Any, Optional
from urllib.parse import urlparse

import os
DOCS = Path(os.environ.get("IC_DOCS", Path(__file__).resolve().parents[1] / "docs"))
OUT_DIR = Path(os.environ.get("IC_OUT", Path.cwd()))
SHOTS = OUT_DIR / "screenshots"

log = logging.getLogger("ic_ferc")
SWIPE_FRACTION = 0.75

DEVICES: dict[str, dict[str, Any]] = {
    "mobile": {"viewport": {"width": 375, "height": 812}, "device_scale_factor": 2,
               "is_mobile": True, "has_touch": True},
    "tablet": {"viewport": {"width": 768, "height": 1024}, "device_scale_factor": 2,
               "is_mobile": True, "has_touch": True},
    "desktop": {"viewport": {"width": 1280, "height": 800}},
}
TOUCH = ("mobile", "tablet")  # filters live in a sheet below 1024px

# Stable targets picked from docs/data on 2026-12-07 (see report.md).
NIMO = "2026-09-18_niagara-mohawk-power-corporation_fa25-3"     # 2nd newest FERC audit, 7 findings
GAPC = "2017-09-26_georgia-power-company_fa15-6"                # 98th newest, 14 findings
DOM_FERC = "Dominion"                                           # company in 3 collections


def card(rid: str) -> str:
    return f'[id="r-{rid}"]'


def finding(rid: str, n: int) -> str:
    return f'[id="f-{rid}-{n}"]'


@dataclass
class Task:
    key: str
    question: str
    leaf: str
    steps: list[tuple]
    start: str = "index.html"


# Steps:
#   ("tap", sel[, {"only": devices}])      click it (reveal first)
#   ("type", sel, text)                    tap + type (debounced search)
#   ("select", sel, value)                 native select pick
#   ("activate", sel)                      external source link: count 1 tap, do not follow
#   ("mark", js_returning_bool)            tag a computed target with [data-ic-target]
#   ("see", sel)                           bring into view; the information sought
TASKS: list[Task] = [
    Task("first_report", "What is the newest report in the library?", "report card",
         [("see", "#stream .card:first-child > summary .company")]),
    Task("report_source_pdf", "Open the official source of the newest report.", "source PDF link",
         [("activate", "#stream .card:first-child .card-source")]),
    Task("finding_with_source", "Read finding 1 of the Niagara Mohawk FA25-3 audit and open its official source.",
         "finding + recs + PDF link",
         [("tap", f"{card(NIMO)} > summary"),
          ("see", f"{finding(NIMO, 1)} .finding-summary"),
          ("see", f"{finding(NIMO, 1)} .recs"),
          ("activate", f"{finding(NIMO, 1)} .finding-source", {"fallback": f"{card(NIMO)} .thread-footer a.primary"})]),
    Task("cited_amount_page", "Check the page-cited dollar quote behind the largest amount.", "amount quote + PDF page",
         [("select", "#sort", "amount"),
          ("tap", "#stream .card:first-child > summary"),
          ("tap", "#stream .card:first-child .amount-citation > summary"),
          ("see", "#stream .card:first-child .amount-citation blockquote"),
          ("activate", "#stream .card:first-child .amount-citation a")]),
    Task("older_report_last_finding", "Read the last finding of Georgia Power's 2017 audit (FA15-6) and its source.",
         "deep finding + PDF link",
         [("type", "#hero-search-input", "FA15-6"),
          ("tap", f"{card(GAPC)} > summary"),
          ("see", f"{finding(GAPC, 14)} .finding-summary"),
          ("activate", f"{finding(GAPC, 14)} .finding-source", {"fallback": f"{card(GAPC)} .thread-footer a.primary"})]),
    Task("finding_by_keyword", "Find a membership-dues finding and its source.", "matched finding + PDF link",
         [("type", "#hero-search-input", "membership dues"),
          ("tap", "#stream .card:first-child > summary"),
          ("mark", """() => { const c = document.querySelector('#stream .card:first-child');
                       const f = [...c.querySelectorAll('.finding')].find(x => /membership dues/i.test(x.textContent));
                       if (!f) return false; f.setAttribute('data-ic-target','1'); return true; }"""),
          ("see", "[data-ic-target] .finding-title"),
          ("activate", "[data-ic-target] .finding-source", {"fallback": "#stream .card:first-child .thread-footer a.primary"})]),
    Task("pattern_topic", "Which FERC audits raise membership dues, and how often?", "topic pattern + first report",
         [("tap", '.pattern-card[data-value="Membership dues & industry associations"]'),
          ("see", "#theme-panel .tp-title"),
          ("see", "#stream .card:first-child > summary .company")]),
    Task("pattern_top", "What is the most common FERC audit issue?", "top pattern",
         [("see", "#patterns-rail li:first-child .pattern-card")]),
    Task("state_documents_va", "Show all of Virginia's documents.", "VA list (2 collections)",
         [("tap", "#tab-state_rate_case"),
          ("tap", "#filters-toggle", {"only": TOUCH}),
          ("select", "#jurisdiction", "VA"),
          ("tap", "#sheet-close", {"only": TOUCH}),
          ("see", "#stream .card:first-child > summary .company"),
          ("tap", "#tab-prudence_review"),
          ("tap", "#filters-toggle", {"only": TOUCH}),
          ("select", "#jurisdiction", "VA"),
          ("tap", "#sheet-close", {"only": TOUCH}),
          ("see", "#stream .card:first-child > summary .company")]),
    # Dominion's FERC audits are filed by other legal entities, so the exact-name
    # "More on ..." row offers nothing; search is per-collection and a tab switch
    # clears it, so the reader retypes it in each collection Dominion appears in.
    Task("company_across", "Everything held on Dominion across collections.", "company in 3 collections",
         [("type", "#hero-search-input", DOM_FERC),
          ("see", "#stream .card:first-child > summary .company"),
          ("tap", "#tab-state_rate_case"),
          ("type", "#hero-search-input", DOM_FERC),
          ("see", "#stream .card:first-child > summary .company"),
          ("tap", "#tab-prudence_review"),
          ("type", "#hero-search-input", DOM_FERC),
          ("see", "#stream .card:first-child > summary .company")]),
    # 2026-12-18 paths: search names the matching finding, Topic is a select
    # beside Jurisdiction, and search/jurisdiction/company carry across tabs.
    # The tasks above keep the old paths so before/after stays comparable.
    Task("finding_by_keyword_link", "Find a membership-dues finding and its source (match link).", "matched finding + PDF link",
         [("type", "#hero-search-input", "membership dues"),
          ("tap", "#stream .card:first-child .match-link"),
          ("mark", """() => { const f = document.querySelector('.card[open] .finding:target, .card[open] #' + CSS.escape('f-' + state.open + '-' + state.finding));
                       if (!f) return false; f.setAttribute('data-ic-target','1'); return true; }"""),
          ("see", "[data-ic-target] .finding-title"),
          ("activate", "[data-ic-target] .finding-source")]),
    Task("pattern_topic_select", "Which FERC audits raise membership dues, and how often? (Topic select)", "topic pattern + first report",
         [("tap", "#filters-toggle", {"only": TOUCH}),
          ("select", "#topic", "Membership dues & industry associations"),
          ("tap", "#sheet-close", {"only": TOUCH}),
          ("see", "#theme-panel .tp-title"),
          ("see", "#stream .card:first-child > summary .company")]),
    Task("state_documents_va_carry", "Show all of Virginia's documents (jurisdiction carries).", "VA list (2 collections)",
         [("tap", "#tab-state_rate_case"),
          ("tap", "#filters-toggle", {"only": TOUCH}),
          ("select", "#jurisdiction", "VA"),
          ("tap", "#sheet-close", {"only": TOUCH}),
          ("see", "#stream .card:first-child > summary .company"),
          ("tap", "#tab-prudence_review"),
          ("mark", "() => state.filters.jurisdiction.has('VA') && document.querySelectorAll('#stream .card').length > 0"),
          ("see", "#stream .card:first-child > summary .company")]),
    Task("company_across_carry", "Everything held on Dominion across collections (search carries).", "company in 3 collections",
         [("type", "#hero-search-input", DOM_FERC),
          ("see", "#stream .card:first-child > summary .company"),
          ("tap", "#tab-state_rate_case"),
          ("mark", "() => state.filters.search === 'Dominion' && document.querySelectorAll('#stream .card').length > 0"),
          ("see", "#stream .card:first-child > summary .company"),
          ("tap", "#tab-prudence_review"),
          ("mark", "() => state.filters.search === 'Dominion' && document.querySelectorAll('#stream .card').length > 0"),
          ("see", "#stream .card:first-child > summary .company")]),
    Task("transmission_chart", "Open the transmission spending chart.", "chart (other page)",
         [("tap", '.corpus-overview a[href="transmission.html"]'),
          ("see", "#chart")]),
    Task("large_load_entry", "Read the first large-load cost-allocation entry.", "timeline entry (other page)",
         [("tap", '.corpus-overview a[href="large-load.html"]'),
          ("see", "#timeline > li:first-child")]),
    Task("deep_link_finding", "Open a shared link to finding 3 of FA25-3.", "finding via permalink",
         [("see", f"{finding(NIMO, 3)} .finding-summary")],
         start=f"index.html#/ferc_audit?open={NIMO}&finding=3"),
]

# ---------------------------------------------------------------------------
# Geometry (from the reference harness) + this site's chrome: a sticky
# .site-header at the top, and on phones a fixed .stream-toolbar at the bottom.
# ---------------------------------------------------------------------------
_MEASURE_JS = r"""
(sel) => {
  const el = document.querySelector(sel);
  if (!el) return {missing: true};
  const closed = [];
  for (let n = el.parentElement; n; n = n.parentElement) {
    if (n.tagName !== 'DETAILS' || n.open) continue;
    const own = n.querySelector(':scope > summary');
    if (own && own.contains(el)) continue;  // a closed card's own summary is visible
    closed.unshift(n);
  }
  if (closed.length) {
    document.querySelectorAll('[data-ic-closed]').forEach(x => x.removeAttribute('data-ic-closed'));
    closed[0].setAttribute('data-ic-closed', '1');
    return {closed: true, summary: 'details[data-ic-closed="1"] > summary', label: (closed[0].querySelector('summary')||{}).textContent?.trim().slice(0,60)};
  }
  const scroller = (axis) => {
    for (let n = el.parentElement; n && n !== document.body; n = n.parentElement) {
      const cs = getComputedStyle(n);
      const ov = axis === 'y' ? cs.overflowY : cs.overflowX;
      const big = axis === 'y' ? n.scrollHeight > n.clientHeight + 1 : n.scrollWidth > n.clientWidth + 1;
      if (big && (ov === 'auto' || ov === 'scroll')) return n;
    }
    return null;
  };
  const r = el.getBoundingClientRect();
  if (r.width === 0 && r.height === 0) return {invisible: true};
  const vh = window.innerHeight, vw = window.innerWidth;
  let top = 0, bottom = vh;
  const head = document.querySelector('.site-header');
  if (head) { const s = head.getBoundingClientRect(); if (getComputedStyle(head).position !== 'static' && s.top <= 0 && s.bottom > 0) top = s.bottom; }
  const bar = document.querySelector('.stream-toolbar');
  if (bar && getComputedStyle(bar).position === 'fixed') { const b = bar.getBoundingClientRect(); if (b.top > vh / 2) bottom = b.top; }
  const ys = scroller('y');
  let lo = top, hi = bottom;
  if (ys) { const b = ys.getBoundingClientRect(); lo = Math.max(lo, b.top); hi = Math.min(hi, b.bottom); }
  if (hi - lo < 120) { lo = top; hi = bottom; }
  const span = hi - lo;
  const line = Math.min(r.height, 24);
  let dy = 0;
  if (r.top < lo) dy = r.top - lo - 8;
  else if (r.top + line > hi) dy = r.top - (lo + span * 0.25);
  const xs = scroller('x');
  let dx = 0, wspan = vw;
  if (xs) {
    const b = xs.getBoundingClientRect(); wspan = b.width;
    const lead = Math.min(r.width, 40);
    if (r.left < b.left) dx = r.left - b.left - 8;
    else if (r.left + lead > b.right) dx = r.left + lead - b.right + 8;
  }
  return {dy, span, dx, wspan, yScroller: !!ys, xScroller: !!xs};
}
"""


@dataclass
class Cost:
    taps: int = 0
    selects: int = 0
    types: int = 0
    swipes: int = 0
    hswipes: int = 0
    navigations: int = 0
    path: list[str] = field(default_factory=list)
    error: Optional[str] = None
    elapsed_ms: int = 0
    scroll_px: int = 0

    @property
    def total(self) -> int:  # selects already contribute 2 taps each
        return self.taps + self.types + self.swipes + self.hswipes + self.navigations

    def as_dict(self) -> dict[str, Any]:
        d = {"total": self.total, "taps": self.taps, "selects": self.selects, "types": self.types,
             "swipes": self.swipes, "hswipes": self.hswipes, "navigations": self.navigations,
             "scroll_px": self.scroll_px, "elapsed_ms": self.elapsed_ms, "path": self.path}
        if self.error:
            d["error"] = self.error
        return d


def _settle(page, ms: int = 900) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=4000)
    except Exception:
        log.warning("network not idle; measuring anyway")
    page.wait_for_timeout(ms)


def _reveal(page, sel: str, cost: Cost) -> None:
    for _ in range(8):
        m = page.evaluate(_MEASURE_JS, sel)
        if m.get("missing"):
            page.wait_for_selector(sel, state="attached", timeout=8000)
            continue
        if m.get("closed"):
            summary = m["summary"]
            _reveal(page, summary, cost)
            page.click(summary)
            page.evaluate("() => document.querySelectorAll('[data-ic-closed]').forEach(d => d.removeAttribute('data-ic-closed'))")
            cost.taps += 1
            cost.path.append(f"tap: open <details> '{m.get('label')}'")
            _settle(page)
            continue
        if m.get("invisible"):
            raise RuntimeError(f"{sel} is attached but not rendered")
        n = math.ceil(abs(m["dy"]) / (m["span"] * SWIPE_FRACTION)) if m["dy"] else 0
        h = math.ceil(abs(m["dx"]) / (m["wspan"] * SWIPE_FRACTION)) if m["dx"] else 0
        if n:
            cost.swipes += n
            cost.scroll_px += int(abs(m["dy"]))
            cost.path.append(f"swipe x{n} ({int(abs(m['dy']))}px)")
        if h:
            cost.hswipes += h
            cost.path.append(f"side-swipe x{h}")
        if n or h:
            page.evaluate("(s) => document.querySelector(s).scrollIntoView({block: 'center', inline: 'nearest'})", sel)
            _settle(page, 120)
        return
    raise RuntimeError(f"could not reveal {sel}")


def _doc_path(page) -> str:
    return urlparse(page.url).path


def run_task(page, base: str, task: Task, device: str) -> Cost:
    cost = Cost()
    started = perf_counter()
    try:
        page.goto(base + "/" + task.start, wait_until="load")
        page.wait_for_selector("#stream .card", state="attached", timeout=10000)
        _settle(page)
        for step in task.steps:
            kind, sel = step[0], step[1]
            opts = step[2] if len(step) > 2 and isinstance(step[2], dict) else {}
            if opts.get("only") and device not in opts["only"]:
                continue
            if kind == "mark":
                page.wait_for_timeout(150)
                if not page.evaluate(sel):
                    raise RuntimeError("mark step found no target")
                continue
            if opts.get("fallback") and page.locator(sel).count() == 0:
                sel = opts["fallback"]  # the version under test has no per-finding link
            page.wait_for_selector(sel, state="attached", timeout=10000)
            _reveal(page, sel, cost)
            before = _doc_path(page)
            if kind == "tap":
                page.locator(sel).first.click()
                cost.taps += 1
                cost.path.append(f"tap: {sel}")
                _settle(page)
                if _doc_path(page) != before:
                    page.wait_for_load_state("load")
                    cost.navigations += 1
                    cost.path.append(f"navigate: {_doc_path(page)}")
                    _settle(page, 400)
            elif kind == "type":
                page.locator(sel).first.click()
                page.locator(sel).first.fill(step[2])
                cost.taps += 1
                cost.types += 1
                cost.path.append(f"type: {step[2]!r}")
                page.wait_for_timeout(450)  # search debounce + detail fetch
                _settle(page)
            elif kind == "select":
                page.locator(sel).first.select_option(step[2])
                cost.taps += 2
                cost.selects += 1
                cost.path.append(f"select {sel} = {step[2]!r}")
                _settle(page)
            elif kind == "activate":
                href = page.locator(sel).first.get_attribute("href") or ""
                if not href.startswith(("http://", "https://")):
                    raise RuntimeError(f"source link is not absolute: {href!r}")
                cost.taps += 1
                cost.path.append(f"activate source: {urlparse(href).netloc}")
            elif kind == "see":
                cost.path.append(f"see: {sel}")
    except Exception as exc:
        cost.error = f"{type(exc).__name__}: {str(exc).splitlines()[0][:200]}"
        log.error("%s/%s: %s", device, task.key, cost.error)
    finally:
        cost.elapsed_ms = int((perf_counter() - started) * 1000)
    return cost


# ---------------------------------------------------------------------------
# Page-level checks: first paint payload, landmark geometry, themes, keyboard.
# ---------------------------------------------------------------------------
_GEOMETRY_JS = r"""
() => {
  const vh = innerHeight, y = (s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return (r.width||r.height) ? Math.round(r.top + scrollY) : null; };
  const firstCard = y('#stream .card');
  return {
    viewport: [innerWidth, vh],
    page_screens: +(document.documentElement.scrollHeight / vh).toFixed(2),
    first_report_px: firstCard, first_report_screens: firstCard == null ? null : +(firstCard / vh).toFixed(2),
    tabs_px: y('#tabs'), toolbar_px: y('.stream-toolbar'),
    horizontal_overflow: document.documentElement.scrollWidth > innerWidth + 1,
    header_height: Math.round(document.querySelector('.site-header').getBoundingClientRect().height),
    tabs_rows: (() => { const t=[...document.querySelectorAll('#tabs .tab')]; return new Set(t.map(x=>Math.round(x.getBoundingClientRect().top))).size; })(),
    tabs_offscreen: [...document.querySelectorAll('#tabs .tab')].filter(t => { const r=t.getBoundingClientRect(); return r.right > innerWidth + 1 || r.left < -1; }).map(t => t.dataset.collection),
    small_targets: [...document.querySelectorAll('a, button, select, input, summary')].filter(e => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width && r.height && cs.visibility !== 'hidden' && r.top < vh && r.bottom > 0 && (r.height < 44 || r.width < 24) && !e.closest('.sr-only'); }).slice(0, 15).map(e => `${e.tagName.toLowerCase()}.${(e.className||'').toString().split(' ')[0]} "${(e.textContent||e.value||'').trim().slice(0,30)}" ${Math.round(e.getBoundingClientRect().width)}x${Math.round(e.getBoundingClientRect().height)}`),
    above_fold: [...document.querySelectorAll('header, .hero, #tabs, #collection-note, #corpus-overview, .stream-toolbar, #stream .card')].filter(e => { const r = e.getBoundingClientRect(); return r.height && r.top < vh && r.bottom > 0; }).map(e => (e.id || e.className.toString().split(' ')[0])).slice(0, 12),
  };
}
"""

_CONTRAST_JS = r"""
() => {
  const parse = (c) => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return {r:p[0], g:p[1], b:p[2], a: p.length > 3 ? p[3] : 1}; };
  const lum = ({r,g,b}) => { const f = v => { v /= 255; return v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); }; return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b); };
  const bgOf = (e) => { for (let n = e; n; n = n.parentElement) { const c = parse(getComputedStyle(n).backgroundColor); if (c && c.a > 0.5) return c; } return parse(getComputedStyle(document.body).backgroundColor) || {r:255,g:255,b:255,a:1}; };
  const ratio = (e) => { const fg = parse(getComputedStyle(e).color), bg = bgOf(e); if (!fg) return null; const a = lum(fg), b = lum(bg); return +(((Math.max(a,b)+0.05)/(Math.min(a,b)+0.05))).toFixed(2); };
  const pick = {
    body_text: '#stream .card .company', meta: '#stream .card .sub-meta', source_link: '#stream .card .card-source',
    pill_solid: '#stream .card .pill.solid', pill_muted: '#stream .card .pill.muted', tab_selected: '#tabs .tab[aria-selected="true"]',
    tab_other: '#tabs .tab[aria-selected="false"]', collection_note: '#collection-note', result_count: '#result-count',
    overview_summary: '#corpus-overview > summary', trust_line: '#trust-line',
  };
  const out = {};
  for (const [k, s] of Object.entries(pick)) { const e = document.querySelector(s); out[k] = e ? ratio(e) : null; }
  return out;
}
"""

_FOCUS_JS = r"""
() => {
  const e = document.activeElement; if (!e || e === document.body) return null;
  const cs = getComputedStyle(e), r = e.getBoundingClientRect();
  return {tag: e.tagName.toLowerCase(), id: e.id || null, cls: (e.className||'').toString().split(' ')[0] || null,
          text: (e.getAttribute('aria-label') || e.textContent || '').trim().replace(/\s+/g,' ').slice(0, 40),
          ring: (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0) || cs.boxShadow !== 'none',
          in_view: r.bottom > 0 && r.top < innerHeight, card: !!e.closest('#stream .card')};
}
"""


def keyboard_walk(page, base: str, limit: int = 80) -> dict[str, Any]:
    page.goto(base + "/index.html", wait_until="load")
    page.wait_for_selector("#stream .card", timeout=10000)
    _settle(page)
    seq, first_card, first_source, unringed, hidden = [], None, None, [], []
    for i in range(1, limit + 1):
        page.keyboard.press("Tab")
        f = page.evaluate(_FOCUS_JS)
        if not f:
            continue
        seq.append(f"{f['tag']}#{f['id'] or f['cls']} '{f['text']}'")
        if not f["ring"]:
            unringed.append(seq[-1])
        if not f["in_view"]:
            hidden.append(seq[-1])
        if first_card is None and f["card"] and f["tag"] == "summary":
            first_card = i
        if first_source is None and f["card"] and f["cls"] == "card-source":
            first_source = i
        if first_card and first_source:
            break
    out: dict[str, Any] = {"tabs_to_first_report": first_card, "tabs_to_first_source": first_source,
                           "focus_without_visible_ring": unringed[:10], "focused_offscreen": hidden[:10],
                           "sequence_head": seq[:40]}
    # Open the first report with Enter and count Tabs to its first finding permalink and footer source.
    if first_card:
        page.goto(base + "/index.html", wait_until="load")
        page.wait_for_selector("#stream .card", timeout=10000)
        _settle(page)
        page.focus("#stream .card:first-child > summary")
        page.keyboard.press("Enter")
        _settle(page, 300)
        to_footer = None
        for i in range(1, 60):
            page.keyboard.press("Tab")
            f = page.evaluate(_FOCUS_JS)
            if f and f["cls"] == "btn-secondary" and ("eLibrary" in f["text"] or "View source" in f["text"]):
                to_footer = i
                break
        out["tabs_from_open_report_to_source"] = to_footer
        skip = page.evaluate("() => { const s=document.querySelector('.skip-link'); return s ? s.getAttribute('href') : null }")
        out["skip_link_target"] = skip
    return out


def page_load_profile(ctx, base: str) -> dict[str, Any]:
    page = ctx.new_page()
    reqs: list[dict[str, Any]] = []

    def on_resp(resp):
        if "127.0.0.1" in resp.url:
            try:
                size = len(resp.body())
            except Exception:
                size = None
            reqs.append({"url": urlparse(resp.url).path, "bytes": size})

    page.on("response", on_resp)
    t0 = perf_counter()
    page.goto(base + "/index.html", wait_until="load")
    page.wait_for_selector("#stream .card", timeout=10000)
    first_card_ms = int((perf_counter() - t0) * 1000)
    _settle(page, 500)
    page.close()
    data = [r for r in reqs if "/data/" in r["url"]]
    return {"first_card_ms": first_card_ms, "requests": len(reqs),
            "data_files": data, "data_bytes_uncompressed": sum(r["bytes"] or 0 for r in data),
            "total_bytes_uncompressed": sum(r["bytes"] or 0 for r in reqs)}


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args: Any) -> None:
        pass


def serve_docs() -> tuple[socketserver.TCPServer, str]:
    handler = functools.partial(_QuietHandler, directory=str(DOCS))
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def _block_external(route) -> None:
    if urlparse(route.request.url).hostname in ("127.0.0.1", "localhost"):
        route.continue_()
    else:
        route.abort()


def screenshots(browser, base: str) -> list[str]:
    SHOTS.mkdir(parents=True, exist_ok=True)
    made = []
    for dev, cfg in DEVICES.items():
        for scheme in ("light", "dark"):
            if scheme == "dark" and dev == "tablet":
                continue
            ctx = browser.new_context(**cfg, color_scheme=scheme)
            ctx.route("**/*", _block_external)
            page = ctx.new_page()
            page.goto(base + "/index.html", wait_until="load")
            page.wait_for_selector("#stream .card", timeout=10000)
            _settle(page, 400)
            p = SHOTS / f"home_{dev}_{scheme}.png"
            page.screenshot(path=str(p))
            made.append(p.name)
            if scheme == "light":
                p = SHOTS / f"home_{dev}_fullpage.png"
                page.screenshot(path=str(p), full_page=True)
                made.append(p.name)
                page.goto(base + f"/index.html#/ferc_audit?open={NIMO}", wait_until="load")
                page.wait_for_selector(f"{finding(NIMO, 1)}", timeout=10000)
                _settle(page, 600)
                page.evaluate(f"() => document.querySelector('{card(NIMO)}').scrollIntoView({{block:'start'}})")
                page.wait_for_timeout(300)
                p = SHOTS / f"report_{dev}.png"
                page.screenshot(path=str(p))
                made.append(p.name)
                if dev == "mobile":
                    page.goto(base + "/index.html#/state_rate_case", wait_until="load")
                    page.wait_for_selector("#stream .card", timeout=10000)
                    _settle(page, 300)
                    page.click("#filters-toggle")
                    page.wait_for_timeout(400)
                    p = SHOTS / "filters_sheet_mobile.png"
                    page.screenshot(path=str(p))
                    made.append(p.name)
            ctx.close()
    return made


def measure(devices: list[str], tasks: list[Task], shots: bool) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    srv, base = serve_docs()
    out: dict[str, Any] = {"date": date.today().isoformat(), "docs": str(DOCS), "swipe_fraction": SWIPE_FRACTION,
                           "devices": {}, "page": {}, "themes": {}, "keyboard": {}, "screenshots": []}
    try:
        with sync_playwright() as pw:
            # IC_CHANNEL=chrome uses an installed Chrome when Playwright's own
            # browser build is absent (e.g. a container with a different pin).
            channel = os.environ.get("IC_CHANNEL")
            browser = pw.chromium.launch(headless=True, **({"channel": channel} if channel else {}))
            for dev in devices:
                ctx = browser.new_context(**DEVICES[dev], color_scheme="light")
                ctx.route("**/*", _block_external)
                out["page"][dev] = {"load": page_load_profile(ctx, base)}
                page = ctx.new_page()
                page.goto(base + "/index.html", wait_until="load")
                page.wait_for_selector("#stream .card", timeout=10000)
                _settle(page, 400)
                out["page"][dev]["geometry"] = page.evaluate(_GEOMETRY_JS)
                res: dict[str, Any] = {}
                for t in tasks:
                    cost = run_task(page, base, t, dev)
                    res[t.key] = {"question": t.question, "leaf": t.leaf, **cost.as_dict()}
                    log.info("%-7s %-26s total=%-3d taps=%d sel=%d types=%d swipes=%d hsw=%d nav=%d %5dms %s",
                             dev, t.key, cost.total, cost.taps, cost.selects, cost.types, cost.swipes,
                             cost.hswipes, cost.navigations, cost.elapsed_ms, cost.error or "")
                out["devices"][dev] = res
                out["keyboard"][dev] = keyboard_walk(page, base)
                ctx.close()
                for scheme in ("light", "dark"):
                    c2 = browser.new_context(**DEVICES[dev], color_scheme=scheme)
                    c2.route("**/*", _block_external)
                    p2 = c2.new_page()
                    p2.goto(base + "/index.html", wait_until="load")
                    p2.wait_for_selector("#stream .card", timeout=10000)
                    _settle(p2, 300)
                    out["themes"].setdefault(dev, {})[scheme] = {
                        "data_theme": p2.evaluate("() => document.documentElement.getAttribute('data-theme')"),
                        "contrast": p2.evaluate(_CONTRAST_JS),
                        "horizontal_overflow": p2.evaluate("() => document.documentElement.scrollWidth > innerWidth + 1"),
                    }
                    c2.close()
            if shots:
                out["screenshots"] = screenshots(browser, base)
            browser.close()
    finally:
        srv.shutdown()
        srv.server_close()
    return out


def print_table(result: dict[str, Any]) -> None:
    for dev, tasks in result["devices"].items():
        print(f"\n{dev}: total = taps + types + swipes + hswipes + navigations (selects counted as 2 taps)")
        for k, v in tasks.items():
            flag = f"  ERROR {v['error']}" if "error" in v else ""
            print(f"  {k:<27} {v['total']:>3}  taps={v['taps']:<2} sel={v['selects']} types={v['types']} "
                  f"swipes={v['swipes']:<2} hsw={v['hswipes']} nav={v['navigations']} {v['elapsed_ms']:>5}ms{flag}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--device", choices=list(DEVICES), action="append")
    ap.add_argument("--task", action="append")
    ap.add_argument("--no-shots", action="store_true")
    ap.add_argument("--out", type=Path, default=OUT_DIR / "baseline.json")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    devices = args.device or list(DEVICES)
    tasks = [t for t in TASKS if not args.task or t.key in args.task]
    result = measure(devices, tasks, shots=not args.no_shots)
    print_table(result)
    args.out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    log.info("wrote %s", args.out)


if __name__ == "__main__":
    main()

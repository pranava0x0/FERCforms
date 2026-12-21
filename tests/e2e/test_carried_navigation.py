"""Navigation review follow-ups (2026-12-07 → shipped 2026-12-18).

Search, jurisdiction and company carry across collection tabs with per-tab match
counts; a search names the finding it matched; Topic is a select beside
Jurisdiction and the topic list is vertical on touch layouts.
"""
from __future__ import annotations

import json
from pathlib import Path

META = json.loads((Path(__file__).resolve().parents[2] / "docs/data/meta.json").read_text())


def _tab_counts(p):
    return p.evaluate(
        """Object.fromEntries([...document.querySelectorAll('.tab')].map(t =>
             [t.dataset.collection, t.querySelector('.tab-count').firstChild.textContent]))"""
    )


def test_tab_counts_show_matches_for_a_search_in_every_collection(site_page):
    p = site_page
    assert _tab_counts(p) == {k: str(v) for k, v in META["by_collection"].items()}
    p.fill(".hero .search-input", "Dominion")
    p.wait_for_selector(".tab-count.is-match", timeout=5000)
    p.wait_for_function("![...document.querySelectorAll('.tab-count')].some(n => n.textContent.startsWith('…'))", timeout=8000)
    counts = _tab_counts(p)
    expected = p.evaluate(
        """Object.fromEntries(COLLECTIONS.map(c => [c.key,
             String(state.reports.filter(r => r.collection === c.key && matchesCarried(r)).length)]))"""
    )
    assert counts == expected
    assert sum(int(v) for v in counts.values()) > int(counts["ferc_audit"]), "Dominion should appear beyond FERC audits"
    assert p.locator(".tab-count.is-match .sr-only").count() == len(counts)
    # Clearing the search restores collection totals.
    p.click("#reset-filters")
    p.wait_for_timeout(400)
    assert _tab_counts(p) == {k: str(v) for k, v in META["by_collection"].items()}


def test_jurisdiction_and_company_carry_but_other_facets_reset(page_factory):
    p = page_factory(hash_="#/ferc_audit")
    co = p.evaluate(
        """(() => { const c = {}; state.reports.forEach(r => { (c[r.company] ||= new Set()).add(r.collection); });
             return Object.entries(c).find(([, s]) => s.has('ferc_audit') && s.size > 1)[0]; })()"""
    )
    year = p.evaluate("state.reports.find(r => r.collection==='ferc_audit' && r.company===%s).issued_date.slice(0,4)" % json.dumps(co))
    p.evaluate("([c, y]) => { state.filters.company = new Set([c]); state.filters.year = new Set([y]); syncControlsToState(); applyFilters(); }", [co, year])
    other = p.evaluate(
        "c => state.reports.find(r => r.company === c && r.collection !== 'ferc_audit').collection", co
    )
    p.click(f'[data-collection="{other}"]')
    p.wait_for_timeout(500)
    assert p.evaluate("[...state.filters.company]") == [co]
    assert p.evaluate("state.filters.year.size") == 0
    n = p.evaluate("c => state.reports.filter(r => r.collection === state.collection && r.company === c).length", co)
    assert n > 0
    assert p.locator("#result-count").inner_text().startswith(f"{n} report")
    assert f"company={co}".replace(" ", "+") in p.evaluate("decodeURIComponent(location.hash)").replace(" ", "+")


def test_empty_tab_names_the_tabs_that_do_match(site_page):
    p = site_page
    p.fill(".hero .search-input", "Dominion")
    p.wait_for_timeout(1200)
    empty = p.evaluate(
        """COLLECTIONS.map(c => c.key).find(k => state.details[k] &&
             state.reports.some(r => r.collection === k) &&
             !state.reports.some(r => r.collection === k && matchesCarried(r)))"""
    )
    assert empty, "fixture drift: every collection now matches Dominion"
    p.click(f'[data-collection="{empty}"]')
    p.wait_for_timeout(800)
    assert p.locator("#empty-state").is_visible()
    links = p.locator("#empty-msg .link-btn")
    assert links.count() >= 1
    links.first.click()
    p.wait_for_timeout(800)
    assert not p.locator("#empty-state").is_visible()
    assert p.input_value(".hero .search-input") == "Dominion"


def test_search_names_and_links_the_matching_finding(page_factory):
    for width in (375, 1280):
        p = page_factory(width=width, height=812)
        p.fill(".hero .search-input", "membership dues")
        p.wait_for_selector(".card .match-link", timeout=5000)
        link = p.locator(".card .match-link").first
        text = link.inner_text()
        assert text.startswith("Finding ")
        card_id = link.evaluate("a => a.closest('.card').id")
        idx = int(text.split(":")[0].split()[1])
        # The named finding really contains the query (verbatim title/summary).
        title = text.split(": ", 1)[1]
        assert link.evaluate("a => a.getAttribute('href')").startswith("#/")
        box = link.bounding_box()
        assert box["height"] >= 24
        link.click()
        target = f"#{card_id.replace('r-', 'f-', 1)}-{idx}"
        # Wait for the (possibly smooth) scroll to bring the finding on screen.
        p.wait_for_function(
            f"""(() => {{ const n = document.getElementById({json.dumps(target[1:])});
                 if (!n) return false; const r = n.getBoundingClientRect();
                 return r.top < innerHeight && r.bottom > 0; }})()""",
            timeout=5000,
        )
        node = p.evaluate(
            f"""(() => {{ const n = document.getElementById({json.dumps(target[1:])});
                 const r = n.getBoundingClientRect();
                 return {{ title: n.querySelector('.finding-title').textContent,
                          text: n.textContent.toLowerCase(), top: r.top, bottom: r.bottom, h: innerHeight }}; }})()"""
        )
        assert node["title"] == title
        assert "membership dues" in node["text"]
        assert node["top"] < node["h"] and node["bottom"] > 0, "matching finding not scrolled into view"
        assert f"finding={idx}" in p.evaluate("location.hash")
        assert p.evaluate(f"document.getElementById({json.dumps(card_id)}).open")


def test_topic_select_beside_jurisdiction_drives_the_theme_filter(site_page):
    p = site_page
    field_order = p.evaluate("[...document.querySelectorAll('#filter-form > .field')].map(f => f.id).slice(0, 2)")
    assert field_order == ["jurisdiction-field", "topic-field"]
    opts = p.eval_on_selector_all("#topic option", "os => os.map(o => o.value)")
    assert opts[0] == "" and len(opts) > 1
    topic = opts[1]
    p.select_option("#topic", topic)
    p.wait_for_timeout(300)
    assert p.evaluate("[...state.filters.theme]") == [topic]
    n = p.evaluate("t => state.reports.filter(r => r.collection==='ferc_audit' && (r.themes||[]).includes(t)).length", topic)
    assert p.locator("#result-count").inner_text().startswith(f"{n} report")
    # The pattern card for the same topic reflects it, and a second card shows "N topics".
    pressed = p.evaluate("t => [...document.querySelectorAll('.pattern-card')].find(c => c.dataset.value === t).getAttribute('aria-pressed')", topic)
    assert pressed == "true"
    p.evaluate("t => { const c = [...document.querySelectorAll('.pattern-card')].find(c => c.dataset.value !== t); c.click(); }", topic)
    p.wait_for_timeout(300)
    assert p.evaluate("document.getElementById('topic').selectedOptions[0].textContent") == "2 topics selected"
    p.select_option("#topic", "")
    p.wait_for_timeout(300)
    assert p.evaluate("state.filters.theme.size") == 0


def test_topic_list_is_vertical_on_phones(page_factory):
    p = page_factory(width=375, height=812)
    p.evaluate("document.getElementById('corpus-overview').open = true")
    p.wait_for_timeout(200)
    geo = p.evaluate(
        """(() => { const rail = document.getElementById('patterns-rail');
             const items = [...rail.children].slice(0, 3).map(li => li.getBoundingClientRect());
             return { sw: rail.scrollWidth, cw: rail.clientWidth, lefts: items.map(r => Math.round(r.left)),
                      tops: items.map(r => Math.round(r.top)), minH: Math.min(...items.map(r => r.height)) }; })()"""
    )
    assert geo["sw"] <= geo["cw"], "topic rail still scrolls sideways"
    assert len(set(geo["lefts"])) == 1 and geo["tops"] == sorted(geo["tops"])
    assert geo["minH"] >= 44
    assert p.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0


def test_phone_header_is_shorter_and_skips_the_global_patterns_file(page_factory):
    """Navigation review Med item (shipped 2026-12-19): short tab labels fit five
    tabs in two rows at 375px, and first paint no longer fetches patterns.json."""
    requested = []
    p = page_factory(width=375, height=812)
    p.on("request", lambda r: requested.append(r.url))
    p.reload(wait_until="networkidle")
    p.wait_for_selector("#stream .card")
    geo = p.evaluate(
        """(() => { const t = [...document.querySelectorAll('#tabs .tab')];
             return { rows: new Set(t.map(x => Math.round(x.getBoundingClientRect().top))).size,
                      minH: Math.min(...t.map(x => x.getBoundingClientRect().height)),
                      first: document.querySelector('#stream .card').getBoundingClientRect().top + scrollY,
                      names: t.map(x => x.textContent) }; })()"""
    )
    assert geo["rows"] == 2
    assert geo["minH"] >= 44
    assert geo["first"] < 0.5 * 812, f"first report {geo['first']}px down"
    # The full label stays in each tab's accessible text.
    assert "State Rate Cases (Reference)" in " ".join(geo["names"])
    assert not any(u.endswith("/data/patterns.json") for u in requested)
    assert p.locator("#trust-line strong").inner_text().endswith("public documents")

"""Spec B1/B2: incremental paging + lazily-fetched finding bodies.

This is the file that cannot be replaced by an MCP-pane check: IntersectionObserver
callbacks never fire in a hidden tab, so the pager reads as "stuck at 20 cards"
there regardless of whether it works. See conftest.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

FERC_TOTAL = json.loads((Path(__file__).resolve().parents[2] / "docs/data/meta.json").read_text())["by_collection"]["ferc_audit"]


def _cards(site_page):
    return site_page.locator("#stream .card").count()


def test_first_paint_renders_one_page_and_no_threads(site_page):
    """20 cards, 0 threads — the whole point of the split payload (F4/F5).

    A regression here (all 123 cards, or threads built up front) is invisible to
    the eye and only shows up as jank on a mid-range device.
    """
    assert _cards(site_page) == 20
    assert site_page.locator("#stream .thread").count() == 0
    assert site_page.locator("#result-count").inner_text().startswith(f"{FERC_TOTAL} report")


def test_result_count_is_exact_despite_paging(site_page):
    """Filtering is whole-corpus; only the DOM append is chunked. The count must
    describe the RESULT SET, not what happens to be rendered."""
    rendered = _cards(site_page)
    counted = int(site_page.locator("#result-count").inner_text().split()[0])
    assert counted == FERC_TOTAL
    assert rendered < counted  # i.e. the count is not just "what's on screen"


def test_scrolling_reaches_every_report(site_page):
    """The load-bearing one: 103 of 123 reports are unreachable if the sentinel
    or the observer lifecycle breaks."""
    prev = -1
    for _ in range(20):
        site_page.mouse.wheel(0, 40000)
        site_page.wait_for_timeout(250)
        n = _cards(site_page)
        if n == prev and n >= FERC_TOTAL:
            break
        prev = n
    assert _cards(site_page) == FERC_TOTAL


def test_sentinel_retires_when_everything_is_rendered(site_page):
    for _ in range(20):
        site_page.mouse.wheel(0, 40000)
        site_page.wait_for_timeout(200)
        if _cards(site_page) >= FERC_TOTAL:
            break
    site_page.wait_for_timeout(300)
    assert site_page.evaluate("document.getElementById('stream-sentinel').hidden") is True


def test_expanding_a_card_lazily_builds_its_thread(site_page):
    """Finding bodies live in findings_<collection>.json, fetched on first open."""
    site_page.locator("#stream .card summary").first.click()
    site_page.wait_for_selector("#stream .card .thread", timeout=5000)
    card = site_page.locator("#stream .card").first
    assert card.locator(".finding, .no-findings").count() > 0
    assert site_page.locator(".thread-pending").count() == 0  # no stuck "Loading…"


def test_first_paint_does_not_fetch_the_full_corpus(site_page):
    """reports.json (1.9 MB) must stay the DOWNLOAD, not the runtime payload (F5).

    Watches a reload rather than the initial load, because the fixture navigates
    before the test can attach a listener.
    """
    requested: list[str] = []
    site_page.on("request", lambda r: requested.append(r.url))
    site_page.reload(wait_until="networkidle")
    site_page.wait_for_timeout(300)
    assert any("reports_index.json" in u for u in requested), "the index was not fetched"
    assert not any(u.endswith("/data/reports.json") for u in requested), (
        "the full corpus was fetched at first paint — the payload split has regressed"
    )


@pytest.mark.parametrize("width", [375, 1280])
@pytest.mark.parametrize("seed_file", [
    "ca_cpuc_energy_2026.json", "ca_cpuc_rates_reference.json", "ca_cpuc_sce_rate_cases.json",
    *[f"{st}_expansion_20260924.json" for st in ("va", "tx", "pa", "ny", "oh", "ga", "or")],
])
def test_reviewed_state_documents_open_with_direct_source(page_factory, seed_file: str, width: int) -> None:
    seed = json.loads((Path(__file__).resolve().parents[2] / "data/seeds" / seed_file).read_text())[0]
    page = page_factory(width=width, height=812, hash_=f"#/{seed['collection']}?open={seed['id']}")
    card = page.locator(f"#r-{seed['id']}")
    card.locator(".thread").wait_for()
    assert "Listed for reference" in card.locator(".no-findings").inner_text()
    if seed["pdf_url"] != seed["source_page_url"]:
        assert card.get_by_role("link", name="Read document").get_attribute("href") == seed["pdf_url"]
    assert card.get_by_role("link", name="View source").get_attribute("href") == seed['source_page_url']
    assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")


@pytest.mark.parametrize("width,height", [(375,812),(768,1024),(1280,800),(1440,900)])
@pytest.mark.parametrize("seed_file,offset", [("ma_dpu.json",0),("ma_dpu.json",1),("vt_puc.json",0),("vt_puc.json",1)])
def test_massachusetts_vermont_orders_keep_their_caption_and_sources(page_factory, seed_file: str,
        offset: int, width: int, height: int) -> None:
    seed = json.loads((Path(__file__).resolve().parents[2] / "data/seeds" / seed_file).read_text())[offset]
    page = page_factory(width=width, height=height, hash_=f"#/{seed['collection']}?open={seed['id']}")
    card = page.locator(f"#r-{seed['id']}")
    card.locator(".thread").wait_for()
    assert seed['company'] in card.inner_text()
    assert seed['docket'] in card.inner_text()
    assert "Listed for reference" in card.locator(".no-findings").inner_text()
    assert card.locator('.card-source').get_attribute('href') == seed['pdf_url']
    assert card.get_by_role('link',name='View source').get_attribute('href') == seed['source_page_url']
    assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')


def _first_ferc_report_with_findings() -> tuple[dict, dict]:
    docs = Path(__file__).resolve().parents[2] / "docs/data"
    index = json.loads((docs / "reports_index.json").read_text())
    details = json.loads((docs / "findings_ferc_audit.json").read_text())
    r = next(x for x in index if x["collection"] == "ferc_audit" and x["finding_count"] > 0)
    return r, details[r["id"]]


@pytest.mark.parametrize("width,height", [(375, 812), (768, 1024), (1280, 800)])
def test_open_report_leads_with_source_and_links_each_finding(page_factory, width: int, height: int) -> None:
    """2026-12-07 review: the source sat after every finding (6,865px below finding 1
    on mobile), the metadata grid read a jurisdiction field no detail record has,
    and FERC records offered eLibrary's POST-only DownloadPDF as a plain link."""
    r, detail = _first_ferc_report_with_findings()
    page = page_factory(width=width, height=height, hash_=f"#/ferc_audit?open={r['id']}")
    card = page.locator(f"#r-{r['id']}")
    card.locator(".thread").wait_for()
    thread = card.locator(".thread")
    # Source actions come before the first finding.
    assert thread.locator("> *").first.get_attribute("class") == "thread-footer"
    source = thread.get_by_role("link", name="View on eLibrary")
    assert source.get_attribute("href") == detail["source_page_url"]
    assert thread.get_by_role("link", name="Read document").count() == 0
    # Every finding links to the official source, never the POST-only endpoint.
    links = thread.locator(".finding .finding-source")
    assert links.count() == len(detail["findings"])
    assert {links.nth(i).get_attribute("href") for i in range(links.count())} == {detail["source_page_url"]}
    # Document details are collapsed at the end and carry the real jurisdiction.
    details = thread.locator("details.thread-root")
    assert details.get_attribute("open") is None
    details.locator("summary").click()
    assert "Jurisdiction" in details.inner_text()
    jur = page.evaluate("""() => { const dts=[...document.querySelectorAll('details.thread-root dt')];
        const dt=dts.find(d=>d.textContent==='Jurisdiction'); return dt && dt.nextElementSibling.textContent; }""")
    assert jur == r["jurisdiction"]
    assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")


@pytest.mark.parametrize("width,height,inert", [(375, 812, True), (768, 1024, True), (1280, 800, False)])
def test_closed_filter_sheet_is_out_of_the_tab_order(page_factory, width: int, height: int, inert: bool) -> None:
    page = page_factory(width=width, height=height, hash_="#/ferc_audit")
    page.locator("#stream .card").first.wait_for()
    assert page.evaluate("document.getElementById('filters').inert") is inert
    if inert:
        page.locator("#filters-toggle").click()
        assert page.evaluate("document.getElementById('filters').inert") is False
        page.keyboard.press("Escape")
        assert page.evaluate("document.getElementById('filters').inert") is True

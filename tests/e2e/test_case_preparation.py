"""Full static-site flow: scope -> sources -> annotations -> exports."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Callable

import pytest
from playwright.sync_api import Browser, Page, expect

ROOT=Path(__file__).resolve().parents[2]
INDEX=json.loads((ROOT/"docs/data/case_preparation.json").read_text())


def open_brief(page_factory: Callable[..., Page],site_url: str,width: int=1280,color_scheme: str="light") -> Page:
    page=page_factory(width=width,height=812,color_scheme=color_scheme)
    page.get_by_role("link",name="Prepare a VA / SC case brief").click()
    expect(page.locator("#brief-status")).to_have_text("Brief ready. Coverage and source links are below.")
    return page


def generate(page: Page) -> None:
    page.get_by_role("button",name="Generate brief",exact=True).click()
    expect(page.locator("#brief-status")).to_have_text("Brief ready. Coverage and source links are below.")


@pytest.mark.parametrize("state",["VA","SC"])
def test_every_rendered_claim_and_attribution_has_exact_source(page_factory: Callable[..., Page],site_url: str,state: str) -> None:
    page=open_brief(page_factory,site_url)
    page.locator("#brief-state").select_option(state);generate(page)
    docs=[d for d in INDEX["documents"] if d["jurisdiction"]==state]
    annotations={a["id"]:a for d in docs for a in d["passages"]}
    expect(page.locator(".brief-card")).to_have_count(len(annotations))
    for id,a in annotations.items():
        card=page.locator(f'[data-evidence-id="{id}"]')
        assert card.locator("blockquote").first.text_content()==a["quote"]
        expect(card.locator(".brief-annotation")).to_contain_text(a["speaker"])
        expect(card.locator(".brief-annotation")).to_contain_text(INDEX["outcomes"][a["outcome"]])
        expect(card.get_by_role("link",name=f"Source PDF · p. {a['pdf_page']}",exact=True)).to_have_attribute("href",a["source_url"]+f"#page={a['pdf_page']}")
        card.locator("summary").click()
        assert card.locator("blockquote").last.text_content()==a["attribution_quote"]
        expect(card.get_by_role("link",name=f"Attribution PDF · p. {a['attribution_page']}",exact=True)).to_have_attribute("href",a["source_url"]+f"#page={a['attribution_page']}")


def test_date_cutoff_keeps_staff_separate_from_later_outcome(page_factory: Callable[..., Page],site_url: str) -> None:
    page=open_brief(page_factory,site_url)
    page.locator("#brief-docket").fill("PUR-2025-00098")
    page.locator("#brief-date").fill("2025-12-01");generate(page)
    expect(page.locator("#brief-results h2").first).to_have_text("Same case")
    expect(page.locator("#brief-results .brief-card").first.locator(".brief-annotation")).to_contain_text("Recommendation")
    expect(page.locator("#brief-results .brief-card").first.locator(".brief-annotation")).to_contain_text("No commission outcome annotated")
    assert not page.locator('[data-evidence-id*="2026-01-15"]').count()
    page.locator("#brief-date").fill("2026-11-28")
    expect(page.locator("#export-csv")).to_be_disabled();generate(page)
    assert page.locator('[data-evidence-id*="2026-01-15"]').count()>0


def test_proposed_order_and_request_inside_final_order_are_not_promoted(page_factory: Callable[..., Page],site_url: str) -> None:
    page=open_brief(page_factory,site_url)
    request=page.locator('[data-evidence-id*="2025-11-25-virginia-electric-power-pur-2025-00058"]')
    expect(request.locator(".brief-annotation")).to_contain_text("Request / proposal")
    expect(request.locator(".brief-annotation")).to_contain_text("No commission outcome annotated")
    page.locator("#brief-state").select_option("SC");generate(page)
    proposed=page.locator('[data-evidence-id*="sc-2024-2-e-proposed-order"]')
    expect(proposed).to_contain_text("proposed order")
    expect(proposed.locator(".brief-annotation")).to_contain_text("No commission outcome annotated")


def test_combined_filters_analogies_and_empty_state(page_factory: Callable[..., Page],site_url: str) -> None:
    page=open_brief(page_factory,site_url)
    page.locator("#brief-analogies").check()
    page.locator("#brief-theme").select_option("Customer service & billing")
    page.locator("#brief-phrase").fill("lighting accounts");generate(page)
    expect(page.locator("#brief-results h2").first).to_have_text("Other-state analogies")
    assert page.locator("#brief-results .brief-card").count()==2
    page.locator("#brief-phrase").fill("no-matching-source-phrase");generate(page)
    expect(page.locator("#brief-results")).to_contain_text("No match in the searched passages")
    assert page.locator("#brief-ledger li").count()==len(INDEX["documents"])
    expect(page.locator("#brief-summary")).to_contain_text("0 passages · 0 documents · 0 cases")


def test_downloads_match_the_selected_brief(page_factory: Callable[..., Page],site_url: str) -> None:
    page=open_brief(page_factory,site_url)
    page.locator("#brief-state").select_option("SC");generate(page)
    with page.expect_download() as download_info:page.get_by_role("button",name="Export evidence CSV").click()
    csv_text=Path(download_info.value.path()).read_text()
    rows=list(csv.DictReader(io.StringIO(csv_text)))
    evidence=[r for r in rows if r["record_type"]=="evidence"]
    assert len(evidence)==page.locator(".brief-card").count()
    assert all(r["jurisdiction"]=="SC" and "#page=" in r["source_url"] for r in evidence)
    with page.expect_download() as download_info:page.get_by_role("button",name="Export Markdown").click()
    md=Path(download_info.value.path()).read_text()
    for r in evidence:assert r["evidence_id"] in md and r["source_url"] in md
    assert f"Review as of: {page.locator('#brief-date').input_value()}" in md


@pytest.mark.parametrize("width,scheme",[(375,"light"),(375,"dark"),(1280,"dark")])
def test_responsive_touch_targets_theme_and_source_cards(page_factory: Callable[..., Page],site_url: str,width: int,scheme: str) -> None:
    page=open_brief(page_factory,site_url,width,scheme)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for selector in ("#brief-state","#brief-date","#brief-company","#export-csv","button[type=submit]"):
        assert page.locator(selector).bounding_box()["height"]>=44
    if scheme=="dark":expect(page.locator("html")).to_have_attribute("data-theme","dark")
    page.get_by_role("button",name="Toggle dark mode").click()
    expect(page.locator("html")).to_have_attribute("data-theme","light" if scheme=="dark" else "dark")
    assert page.locator(".brief-card").count()>0


def test_data_load_failure_has_recoverable_error_and_no_export(page_factory: Callable[..., Page],site_url: str) -> None:
    page=page_factory()
    page.route("**/data/case_preparation.json",lambda route:route.fulfill(status=503,body="Unavailable"))
    page.goto(site_url+"case-preparation.html")
    expect(page.locator("#brief-error")).to_contain_text("HTTP 503")
    expect(page.locator("#export-csv")).to_be_disabled()
    assert page.locator(".brief-card").count()==0


def test_source_text_renders_as_text_and_csv_cannot_inject_formula(page_factory: Callable[..., Page],site_url: str) -> None:
    page=page_factory();data=json.loads(json.dumps(INDEX))
    a=next(a for d in data["documents"] if d["jurisdiction"]=="VA" for a in d["passages"])
    a["quote"]='=HYPERLINK("https://example.invalid") <img src=x onerror="window.injected=1">'
    page.route("**/data/case_preparation.json",lambda route:route.fulfill(json=data))
    page.goto(site_url+"case-preparation.html")
    expect(page.locator("#brief-status")).to_contain_text("Brief ready")
    assert not page.locator("#brief-results img").count()
    assert page.evaluate("window.injected || null") is None
    with page.expect_download() as info:page.locator("#export-csv").click()
    rows=list(csv.DictReader(io.StringIO(Path(info.value.path()).read_text())))
    row=next(r for r in rows if r["evidence_id"]==a["id"])
    assert row["quote"].startswith("'=HYPERLINK")


def test_browser_is_sandboxed_and_version_is_recorded(site_browser: Browser,record_property: Callable[..., None]) -> None:
    page=site_browser.new_page()
    try:
        args=page.context.new_cdp_session(page).send("Browser.getBrowserCommandLine")["arguments"]
        assert "--no-sandbox" not in args
        assert "--disable-setuid-sandbox" not in args
        record_property("browser_version",site_browser.version)
        assert int(site_browser.version.split(".")[0])>=158
    finally:page.close()


def test_explorer_jurisdiction_survives_deep_link(page_factory: Callable[..., Page]) -> None:
    page=page_factory(hash_="#/state_rate_case?jurisdiction=VA")
    expect(page.locator("#jurisdiction")).to_have_value("VA")
    expect(page.locator("#jurisdiction-field")).to_be_visible()
    assert page.locator(".card").count()>0

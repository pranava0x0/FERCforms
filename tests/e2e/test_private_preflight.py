"""Real private CLI → loopback viewer → explicit local export/reload."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Iterator
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, Page, expect

REPO = Path(__file__).resolve().parents[2]
RUNTIME = os.environ.get("PREFLIGHT_PYTHON", sys.executable)


@pytest.fixture(scope="module")
def private_url() -> Iterator[str]:
    process = subprocess.Popen([RUNTIME, "-m", "pipeline.preflight", "serve", "--port", "0"], cwd=REPO,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        assert process.stdout is not None
        output = ""
        for _ in range(30):
            line = process.stdout.readline()
            output += line
            match = re.search(r"http://127\.0\.0\.1:\d+", line)
            if match:
                yield match.group()
                break
            if not line and process.poll() is not None:
                pytest.fail(f"Private server failed; set PREFLIGHT_PYTHON to the pipeline Python: {output[-1500:]}")
        else:
            pytest.fail("Private server did not publish a loopback URL")
    finally:
        process.terminate()
        process.wait(timeout=10)


@pytest.fixture
def packet_factory(tmp_path: Path) -> Callable[..., Path]:
    counter = 0
    def make(state: str = "VA", form: str = "", as_of: str = "2026-11-28", text: str | None = None, blank: bool = False, plain: bool = False) -> Path:
        nonlocal counter
        counter += 1
        draft = tmp_path / f"synthetic-{state}-{form}-{counter}{'.txt' if plain else '.pdf'}"
        packet = tmp_path / f"packet-{counter}.json"
        content = text if text is not None else ("We propose a cost allocation method for fuel costs and purchased power expenses. The fuel factor and rate design are supported by the attached schedules.\n\n"
            f"We report these amounts in Form No. {form or '1'}. Affiliate transactions and capitalization treatment are reconciled to the underlying accounting records.")
        code = "import fitz,sys; p=fitz.open(); page=p.new_page(); page.insert_textbox((50,50,550,750),sys.argv[2]); p.new_page(); p.save(sys.argv[1])"
        if plain:
            draft.write_text(content)
        else:
            subprocess.run([RUNTIME, "-c", code, str(draft), "" if blank else content], cwd=REPO, check=True, capture_output=True)
        command = [RUNTIME,"-m","pipeline.preflight","review",str(draft),"--jurisdiction",state,"--as-of",as_of,"--output",str(packet)]
        if form:
            command.extend(["--form",form])
        subprocess.run(command,cwd=REPO,check=True,capture_output=True)
        return packet
    return make


def open_packet(page: Page, url: str, path: Path) -> dict:
    page.goto(url)
    expect(page.locator("#status")).to_contain_text("Local viewer ready")
    page.locator("#packet-file").set_input_files(path)
    page.get_by_role("button", name="Open review", exact=True).click()
    expect(page.locator("#status")).to_contain_text("Private packet verified")
    return json.loads(path.read_text())


@pytest.mark.parametrize("state,form", [("VA",""),("SC",""),("FERC","1"),("FERC","2"),("FERC","6"),
    ("FERC","3-Q"),("FERC","6-Q"),("FERC","60"),("FERC","65"),("FERC","552"),("FERC","549D"),("FERC","501-G"),("FERC","580"),("FERC","714"),
    ("PA",""),("NY",""),("NJ",""),("FL",""),("IL",""),("MO",""),("CA","")])
def test_cited_questions_have_exact_draft_and_historical_sources(site_browser: Browser,private_url: str,packet_factory: Callable[...,Path],state: str,form: str) -> None:
    page=site_browser.new_page()
    try:
        extra = f" The ERRA compliance application, fuel adjustment clause, internal controls, Form No. {form or '1'} reporting and tariff administration records are supported by the following schedules."
        packet=open_packet(page,private_url,packet_factory(state,form, text="We propose a cost allocation method for fuel costs, purchased power and affiliate transactions with supporting records." + extra))
        assert packet["items"]
        assert page.locator(".question").count()==len(packet["items"])
        evidence={e["id"]:e for e in packet["evidence"]}
        for item in packet["items"]:
            card=page.locator(f'[data-question-id="{item["id"]}"]')
            assert card.locator(".draft-quote").text_content()==item["draft_citation"]["quote"]
            card.locator(".sources > summary").click()
            for eid in item["source_ids"]:
                source=card.locator(f'[data-evidence-id="{eid}"]')
                assert source.locator(".source-quote").text_content()==evidence[eid]["quote"]
                expect(source.locator(".source-role")).to_contain_text(evidence[eid]["statement_role"])
                expect(source.locator(".source-role")).to_contain_text(evidence[eid]["outcome"])
                document=next(d for d in packet["documents"] if d["id"]==evidence[eid]["document_id"])
                link=source.get_by_role("link",name=re.compile("Official (source|FERC)"))
                assert link.get_attribute("href").startswith("https://")
                if "eLibraryWebAPI" in document["source_url"]:
                    assert link.get_attribute("href")==document["source_page_url"]
                    assert "filelist" in link.text_content().replace(" ","")
                else:
                    assert link.get_attribute("href").endswith(f'#page={evidence[eid]["pdf_page"]}')
                assert link.get_attribute("rel")=="noopener noreferrer"
                assert source.get_by_role("link",name=re.compile("Cached public PDF")).get_attribute("href").endswith(f'#page={evidence[eid]["pdf_page"]}')
                if document["date_receipt"]:
                    source.get_by_text("Read issuance-date basis",exact=True).click()
                    assert source.get_by_role("link",name=re.compile("Date basis")).get_attribute("href").endswith(f'#page={document["date_receipt"]["pdf_page"]}')
                if document["form_receipt"]:
                    source.get_by_text("Read verified form context",exact=True).click()
                    assert source.get_by_role("link",name=re.compile("Form context")).get_attribute("href").endswith(f'#page={document["form_receipt"]["pdf_page"]}')
        first=packet["items"][0]
        page.locator(".draft-jump").first.click()
        assert page.locator("#draft mark").text_content()==first["draft_citation"]["quote"]
        expect(page.locator("#scope")).to_contain_text(f"Review as of {packet['scope']['as_of']}")
    finally:
        page.close()


def test_edit_export_reload_and_no_implicit_save(site_browser: Browser,private_url: str,packet_factory: Callable[...,Path],tmp_path: Path) -> None:
    path=packet_factory("SC");packet=json.loads(path.read_text());page=site_browser.new_page()
    try:
        open_packet(page,private_url,path)
        before={p.name for p in tmp_path.iterdir()}
        first=page.locator(".question").first
        first.get_by_label("Reviewer question",exact=True).fill("My edited question about the cited schedules?")
        first.get_by_label("Reviewer status",exact=True).select_option("addressed")
        first.get_by_label("Private reviewer note",exact=True).fill("Synthetic private note: keep-local-7319")
        assert {p.name for p in tmp_path.iterdir()}==before
        output=tmp_path/"edited-review.json"
        page.get_by_label("Private output path",exact=True).fill(str(output))
        page.get_by_role("button",name="Export review packet",exact=True).click()
        expect(page.locator("#export-status")).to_contain_text("Saved private review packet")
        edited=json.loads(output.read_text())
        assert edited["items"][0]["status"]=="addressed"
        assert edited["items"][0]["note"]=="Synthetic private note: keep-local-7319"
        assert edited["evidence"]==packet["evidence"] and edited["draft"]==packet["draft"]
        page.get_by_role("button",name="Clear this session",exact=True).click()
        expect(page.locator("#review")).to_be_hidden()
        assert "keep-local-7319" not in page.locator("body").text_content()
        page.locator("#packet-file").set_input_files(output);page.get_by_role("button",name="Open review",exact=True).click()
        expect(page.locator("#status")).to_contain_text("Private packet verified")
        expect(page.locator(".question").first.get_by_label("Reviewer status",exact=True)).to_have_value("addressed")
        expect(page.locator(".question").first.get_by_label("Private reviewer note",exact=True)).to_have_value("Synthetic private note: keep-local-7319")
    finally:
        page.close()


def test_private_data_never_leaves_loopback_or_enters_urls_storage(site_browser: Browser,private_url: str,packet_factory: Callable[...,Path],tmp_path: Path) -> None:
    marker="PRIVATE_SYNTHETIC_SENTINEL_8872"
    packet=packet_factory(text=f"The fuel costs and cost allocation schedules include the synthetic marker {marker} for this local privacy test.")
    context=site_browser.new_context();page=context.new_page();requests=[]
    context.on("request",lambda r:requests.append(r))
    context.route("**/*",lambda route:route.continue_() if route.request.url.startswith(private_url+"/") or route.request.url==private_url else route.abort())
    try:
        page.goto(private_url);expect(page.locator("#status")).to_contain_text("Local viewer ready")
        page.locator("#packet-file").set_input_files(packet)
        assert not [r for r in requests if r.method=="POST"]
        before={p.name for p in tmp_path.iterdir()}
        page.get_by_role("button",name="Open review",exact=True).click();expect(page.locator("#status")).to_contain_text("Private packet verified")
        page.locator(".question").first.get_by_label("Private reviewer note",exact=True).fill(marker)
        assert {p.name for p in tmp_path.iterdir()}==before
        assert all(urlsplit(r.url).hostname=="127.0.0.1" for r in requests)
        assert all(marker not in r.url and packet.name not in r.url for r in requests)
        assert not [r for r in requests if "/source/" in r.url]
        assert context.storage_state()=={"cookies":[],"origins":[]}
        page.reload();expect(page.locator("#status")).to_contain_text("Local viewer ready")
        expect(page.locator("#review")).to_be_hidden()
        assert marker not in page.locator("body").text_content()
    finally:
        context.close()


@pytest.mark.parametrize("width,scheme",[(375,"light"),(375,"dark"),(1280,"dark")])
def test_mobile_dark_mode_and_touch_targets(site_browser: Browser,private_url: str,packet_factory: Callable[...,Path],width: int,scheme: str) -> None:
    page=site_browser.new_page(viewport={"width":width,"height":812},color_scheme=scheme)
    try:
        open_packet(page,private_url,packet_factory("VA"))
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        for locator in [page.locator("#open"),page.locator("#clear"),page.locator("#theme"),page.locator(".draft-jump").first,page.locator(".question select").first]:
            assert locator.bounding_box()["height"]>=44
        page.get_by_role("button",name="Toggle dark mode",exact=True).click()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        assert not page.locator('link[href*="fonts.googleapis"]').count()
    finally:
        page.close()


def test_empty_scanned_and_cutoff_states_never_all_clear(site_browser: Browser,private_url: str,packet_factory: Callable[...,Path]) -> None:
    page=site_browser.new_page()
    try:
        open_packet(page,private_url,packet_factory(blank=True))
        expect(page.locator("#items")).to_contain_text("not an all-clear")
        expect(page.locator("#draft")).to_contain_text("Text unavailable or limited")
        assert not page.locator(".question").count()
        open_packet(page,private_url,packet_factory(as_of="1900-01-01"))
        expect(page.locator("#items")).to_contain_text("not an all-clear")
        assert not page.locator(".source").count()
    finally:
        page.close()


def test_hostile_text_packet_tampering_and_public_export_are_rejected(site_browser: Browser,private_url: str,packet_factory: Callable[...,Path],tmp_path: Path) -> None:
    text='Fuel costs and cost allocation require review. <img src="https://attacker.invalid/leak" onerror="alert(1)"> </textarea><script>alert(1)</script>'
    path=packet_factory(text=text);page=site_browser.new_page()
    try:
        open_packet(page,private_url,path)
        assert not page.locator("img").count() and page.locator("script").count()==1
        expect(page.locator("#draft")).to_contain_text("<img")
        target=REPO/"docs"/"private-must-not-exist.json"
        page.get_by_label("Private output path",exact=True).fill(str(target))
        page.get_by_role("button",name="Export review packet",exact=True).click()
        expect(page.locator("#error")).to_contain_text("outside all repository")
        assert not target.exists()
        packet=json.loads(path.read_text());packet["schema_version"]=999;bad=tmp_path/"bad.json";bad.write_text(json.dumps(packet))
        page.locator("#packet-file").set_input_files(bad);page.get_by_role("button",name="Open review",exact=True).click()
        expect(page.locator("#error")).to_be_visible();expect(page.locator("#review")).to_be_hidden()
        assert not page.locator(".source").count()
    finally:
        page.close()


@pytest.mark.parametrize("already_open", [False, True])
def test_clear_session_cancels_delayed_import_without_restoring_private_text(site_browser: Browser,private_url: str,packet_factory: Callable[...,Path],already_open: bool) -> None:
    path=packet_factory(plain=True,text="Synthetic private fuel costs and purchased power schedules contain CLEAR_RACE_SENTINEL for this local test.")
    page=site_browser.new_page();pending=[]
    try:
        if already_open:
            open_packet(page,private_url,path)
        else:
            page.goto(private_url);expect(page.locator("#status")).to_contain_text("Local viewer ready")
        page.route("**/validate",lambda route:pending.append(route))
        page.locator("#packet-file").set_input_files(path)
        page.get_by_role("button",name="Open review",exact=True).click()
        expect(page.locator("#status")).to_contain_text("Validating this packet locally")
        page.get_by_role("button",name="Clear this session",exact=True).click()
        assert pending
        pending[0].fulfill(status=200,content_type="application/json",body=path.read_text())
        page.wait_for_timeout(200)  # Deliver the deliberately delayed response.
        expect(page.locator("#status")).to_contain_text("Session cleared")
        expect(page.locator("#review")).to_be_hidden()
        assert "CLEAR_RACE_SENTINEL" not in page.locator("body").text_content()
        expect(page.locator("#export")).to_be_disabled()
    finally:
        page.close()


def test_unicode_code_point_citations_highlight_exact_text(site_browser: Browser,private_url: str,packet_factory: Callable[...,Path]) -> None:
    text="🧾 Introductory material with a supplementary character before the relevant paragraph.\n\nThe proposed fuel costs include a mathematical 𝛼 factor and a 🧮 calculation in the purchased power schedules.\n\nClosing material."
    page=site_browser.new_page()
    try:
        packet=open_packet(page,private_url,packet_factory(text=text,plain=True))
        assert packet["items"]
        page.locator(".draft-jump").first.click()
        assert page.locator("#draft mark").text_content()==packet["items"][0]["draft_citation"]["quote"]
        assert page.locator("#draft pre").text_content()==text
    finally:
        page.close()

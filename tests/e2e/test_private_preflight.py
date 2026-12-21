"""Real private CLI → loopback viewer → explicit local export/reload."""
from __future__ import annotations

import json
import hashlib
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
    ("PA",""),("NY",""),("NJ",""),("FL",""),("IL",""),("MO",""),("CA",""),
    ("AR",""),("AZ",""),("CO",""),("CT",""),("DC",""),("DE",""),("IN",""),("KY",""),("LA",""),
    ("MD",""),("MS",""),("MT",""),("ND",""),("NE",""),("NM",""),("OR",""),("RI",""),("TN",""),
    ("TX",""),("UT",""),("WA",""),("WI",""),("MN",""),("SD",""),("ID",""),("KS",""),("MA",""),("VT","")])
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
                assert document["jurisdiction"]==state and document["collection"]!="state_reference"
                assert document["issued_date"]<=packet["scope"]["as_of"]
                if form:
                    assert form in document["forms"]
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
                    source.get_by_text("Read source-date basis",exact=True).click()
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


@pytest.mark.parametrize("state,form",[("VA",""),("FERC","549D")])
def test_cached_source_link_returns_the_exact_public_pdf(site_browser: Browser, private_url: str,
        packet_factory: Callable[...,Path], state: str, form: str) -> None:
    page=site_browser.new_page()
    try:
        packet=open_packet(page,private_url,packet_factory(state,form))
        first=packet["items"][0]
        card=page.locator(f'[data-question-id="{first["id"]}"]')
        card.locator(".sources > summary").click()
        source=card.locator(".source").first
        link=source.get_by_role("link",name=re.compile("Cached public PDF"))
        response=page.request.get(private_url+link.get_attribute("href").split("#")[0])
        if response.status==404:
            pytest.skip("Optional verified public PDF cache is unavailable")
        assert response.status==200 and response.headers["cache-control"]=="no-store"
        body=response.body()
        evidence=next(e for e in packet["evidence"] if e["id"]==first["source_ids"][0])
        document=next(d for d in packet["documents"] if d["id"]==evidence["document_id"])
        assert body.startswith(b"%PDF-") and hashlib.sha256(body).hexdigest()==document["pdf_sha256"]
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
        expect(page.locator("#scope")).to_contain_text("were not searched")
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


def test_long_draft_navigation_filters_and_clear(site_browser: Browser, private_url: str, tmp_path: Path) -> None:
    source = tmp_path / 'long-public-style.json'
    output = tmp_path / 'long-review.json'
    text = 'The fuel costs, purchased power and cost allocation records support this proposed rate treatment.'
    source.write_text(json.dumps({'pages': [{'page': 700+i, 'text': text if i == 120 else f'Page {i}: background material with no matched topics.'} for i in range(150)]}))
    subprocess.run([RUNTIME, '-m', 'pipeline.preflight', 'review', str(source), '--jurisdiction', 'VA', '--as-of', '2026-11-28', '--output', str(output)], cwd=REPO, check=True, capture_output=True)
    page = site_browser.new_page(viewport={'width': 375, 'height': 812}, color_scheme='dark')
    try:
        packet = open_packet(page, private_url, output)
        assert len(packet['items']) >= 2
        assert page.locator('.draft-page').count() == 1
        expect(page.locator('#previous-page')).to_be_disabled()
        page.locator('.draft-jump').first.click()
        expect(page.locator('#draft-page-select')).to_have_value('page-820')
        expect(page.locator('#page-position')).to_contain_text('121 of 150')
        assert page.locator('#draft mark').text_content() == packet['items'][0]['draft_citation']['quote']
        assert page.locator('.draft-page').count() == 1
        page.locator('#next-page').click()
        expect(page.locator('#draft-page-select')).to_have_value('page-821')
        page.locator('#draft-page-select').select_option('page-849')
        expect(page.locator('#next-page')).to_be_disabled()
        page.locator('#previous-page').click()
        expect(page.locator('#draft-page-select')).to_have_value('page-848')
        topic = packet['items'][0]['theme']
        page.locator('#theme-filter').select_option(topic)
        assert all(t == topic for t in page.locator('.question h3').all_text_contents())
        page.locator('.question').first.get_by_label('Reviewer status', exact=True).select_option('addressed')
        page.locator('#status-filter').select_option('addressed')
        assert page.locator('.question').count() == 1
        expect(page.locator('#question-count')).to_contain_text(f"Showing 1 of {len(packet['items'])}")
        page.locator('#status-filter').select_option('dismissed')
        expect(page.locator('#items')).to_contain_text('No questions match these topic and status filters')
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        for control in ('#previous-page', '#next-page', '#draft-page-select', '#theme-filter'):
            assert page.locator(control).bounding_box()['height'] >= 44
        page.locator('#clear').click()
        assert page.locator('#draft-page-select option').count() == 0
        assert page.locator('#theme-filter option').count() == 1
        assert not page.locator('.draft-page').count()
        expect(page.locator('#page-position')).to_be_empty()
    finally:
        page.close()


def test_select_before_session_ready_and_clear_before_open(site_browser: Browser, private_url: str, packet_factory: Callable[..., Path]) -> None:
    path = packet_factory(plain=True)
    page = site_browser.new_page()
    pending, posts = [], []
    page.route('**/session', lambda route: pending.append(route))
    page.on('request', lambda request: posts.append(request) if request.method == 'POST' else None)
    try:
        page.goto(private_url)
        page.locator('#packet-file').set_input_files(path)
        expect(page.locator('#open')).to_be_disabled()
        expect(page.locator('#clear')).to_be_enabled()
        assert pending
        pending[0].fulfill(response=page.request.get(private_url + '/session'))
        expect(page.locator('#open')).to_be_enabled()
        page.locator('#clear').click()
        assert page.locator('#packet-file').input_value() == ''
        expect(page.locator('#open')).to_be_disabled()
        assert not posts
    finally:
        page.close()


def test_edits_during_export_remain_unsaved(site_browser: Browser, private_url: str, packet_factory: Callable[..., Path], tmp_path: Path) -> None:
    path = packet_factory(plain=True)
    page = site_browser.new_page()
    pending = []
    try:
        open_packet(page, private_url, path)
        note = page.locator('.question').first.get_by_label('Private reviewer note', exact=True)
        note.fill('Earlier synthetic note')
        first_output = tmp_path / 'earlier-version.json'
        page.locator('#export-path').fill(str(first_output))
        page.route('**/export', lambda route: pending.append(route))
        page.locator('#export').click()
        expect(page.locator('#export')).to_be_disabled()
        note.fill('Newer synthetic note that is not saved yet')
        assert pending
        pending[0].fulfill(response=pending[0].fetch())
        expect(page.locator('#export-status')).to_contain_text('Newer reviewer edits remain unsaved')
        assert json.loads(first_output.read_text())['items'][0]['note'] == 'Earlier synthetic note'
        assert note.input_value() == 'Newer synthetic note that is not saved yet'
        page.unroute('**/export')
        second_output = tmp_path / 'latest-version.json'
        page.locator('#export-path').fill(str(second_output))
        page.locator('#export').click()
        expect(page.locator('#export-status')).to_contain_text('Saved private review packet')
        assert json.loads(second_output.read_text())['items'][0]['note'] == 'Newer synthetic note that is not saved yet'
    finally:
        page.close()


def test_question_limit_is_visible_beside_the_filtered_count(site_browser: Browser, private_url: str, packet_factory: Callable[..., Path]) -> None:
    text = '\n\n'.join(f'Schedule {i} supports the proposed fuel costs, purchased power and cost allocation for the filing period with underlying source records.' for i in range(80))
    page = site_browser.new_page()
    try:
        packet = open_packet(page, private_url, packet_factory(text=text, plain=True))
        assert len(packet['items']) == 100 and packet['coverage']['questions_omitted_at_limit'] > 0
        expect(page.locator('#question-count')).to_contain_text('omitted at the 100-question limit')
        expect(page.locator('#question-count')).to_contain_text('Review coverage and the remaining draft')
    finally:
        page.close()


@pytest.mark.parametrize('report_id,width,height', [(rid,1280,900) for rid in [
    '2025-07-30_dominion-energy-virginia_va-pur-2025-00059-fuel-biennial-staff-testimony',
    '2025-04-30_dominion-energy-south-carolina_sc-2025-2-e-fuel-final-order',
    '2025-02-04_nyseg-rge_ny-23-m-0103-mo-audit-final-report',
    '2025-05-30_idaho-power_id-ipc-e-25-20-order-36618-pca',
    'evergy-kansas-central_ks-25-ekce-294-rts-order-approving-settlement',
    '2025-06-12_pacific-gas-and-electric_ca-a24-02-012-d25-06-007-erra',
    '2022-06-30_southern-california-edison_ca-a19-08-013-track-3-decision',
    '2025-09-25_firstenergy-pennsylvania-electric_pa-mei',
    '2026-09-18_niagara-mohawk-power-corporation_fa25-3',
]] + [(rid,width,height) for rid in [
    '2025-02-28_massachusetts-program-administrators_ma-24-140-24-149-efficiency-order',
    '2020-11-12_vermont-electric-utilities_vt-20-0097-inv-net-metering-order',
    '2022-06-17_vermont-electric-utilities_vt-22-0334-inv-net-metering-order',
] for width,height in [(375,812),(768,1024),(1280,800),(1440,900)]])
def test_whole_public_case_cli_viewer_export(site_browser: Browser, private_url: str, tmp_path: Path,
        report_id: str, width: int, height: int) -> None:
    catalog = json.loads((REPO / 'data/preflight_catalog.json').read_text())
    document = next(d for d in catalog['documents'] if d['id'] == report_id)
    source = REPO / 'data/raw' / f'{report_id}.pdf'
    if not source.is_file():
        accession = re.search(r'(?:accesssionNumber|accession_number)=(\d{8}-\d+)', document['source_url'])
        if accession:
            source = REPO / 'data/raw' / f'{accession.group(1)}.pdf'
    if not source.is_file():
        pytest.skip('Optional public case PDF cache unavailable')
    assert hashlib.sha256(source.read_bytes()).hexdigest() == document['pdf_sha256']
    output = tmp_path / 'public-input-review.json'
    command = [RUNTIME, '-m', 'pipeline.preflight', 'review', str(source), '--jurisdiction', document['jurisdiction'],
               '--as-of', document['issued_date'], '--company', document['company'], '--output', str(output)]
    if document['docket']:
        command.extend(['--docket', document['docket']])
    if document['jurisdiction'] == 'FERC' and document['forms']:
        command.extend(['--form', document['forms'][0]])
    subprocess.run(command, cwd=REPO, check=True, capture_output=True, timeout=90)
    page = site_browser.new_page(viewport={"width":width,"height":height})
    requests = []
    page.on('request', lambda request: requests.append(request))
    try:
        packet = open_packet(page, private_url, output)
        assert packet['draft']['sha256'] == document['pdf_sha256']
        assert len(packet['draft']['pages']) == document['page_count']
        assert page.locator('.draft-page').count() == 1
        page.locator('#draft-page-select').select_option(packet['draft']['pages'][-1]['id'])
        assert page.locator('#draft pre').text_content() == (packet['draft']['pages'][-1]['text'] or 'No extracted text.')
        used = {e['document_id'] for e in packet['evidence']}
        assert all(d['pdf_sha256'] != document['pdf_sha256'] and d['issued_date'] <= document['issued_date'] for d in packet['documents'] if d['id'] in used)
        if packet['scope']['form']:
            assert all(packet['scope']['form'] in d['forms'] for d in packet['documents'] if d['id'] in used)
        if packet['items']:
            first = packet['items'][0]
            page.locator('.draft-jump').first.click()
            assert page.locator('#draft mark').text_content() == first['draft_citation']['quote']
            page.locator('.question').first.get_by_label('Private reviewer note', exact=True).fill('Public-case QA note')
        else:
            expect(page.locator('#items')).to_contain_text('not an all-clear')
        saved = tmp_path / 'public-case-edited.json'
        page.locator('#export-path').fill(str(saved))
        page.locator('#export').click()
        expect(page.locator('#export-status')).to_contain_text('Saved private review packet', timeout=60_000)  # large public cases validate for several seconds
        edited = json.loads(saved.read_text())
        assert edited['draft'] == packet['draft'] and edited['evidence'] == packet['evidence']
        if packet['items']:
            assert edited['items'][0]['note'] == 'Public-case QA note'
        assert all(urlsplit(request.url).hostname == '127.0.0.1' for request in requests)
        assert page.context.storage_state() == {'cookies': [], 'origins': []}
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    finally:
        page.close()


@pytest.mark.parametrize('width', [375,1280])
def test_draft_return_restores_filtered_question_without_url_state(site_browser: Browser, private_url: str,
        packet_factory: Callable[..., Path], width: int) -> None:
    page = site_browser.new_page(viewport={'width':width,'height':812}, color_scheme='dark')
    try:
        packet = open_packet(page, private_url, packet_factory(plain=True))
        question_id = packet['items'][0]['id']
        page.locator('#status-filter').select_option('needs_review')
        card = page.locator(f'[data-question-id="{question_id}"]')
        card.get_by_label('Private reviewer note', exact=True).fill('Synthetic return-link note')
        card.locator('.draft-jump').click()
        assert urlsplit(page.url).fragment == ''
        assert page.locator('#draft mark').text_content() == packet['items'][0]['draft_citation']['quote']
        card.get_by_label('Reviewer status', exact=True).select_option('addressed')
        assert not page.locator(f'[data-question-id="{question_id}"]').count()
        page.locator('.draft-return').click()
        expect(page.locator('#status-filter')).to_have_value('all')
        expect(page.locator('#theme-filter')).to_have_value('all')
        card = page.locator(f'[data-question-id="{question_id}"]')
        expect(card.get_by_label('Private reviewer note', exact=True)).to_have_value('Synthetic return-link note')
        assert page.evaluate('document.activeElement.id') == question_id
        assert urlsplit(page.url).fragment == ''
        page.locator('#clear').click()
        expect(page.locator('.draft-return')).to_be_hidden()
        assert 'Synthetic return-link note' not in page.locator('body').text_content()
    finally:
        page.close()


@pytest.mark.parametrize('width', [375,1280])
def test_long_review_shortcuts_reach_export_draft_and_questions(site_browser: Browser, private_url: str,
        packet_factory: Callable[..., Path], width: int) -> None:
    text = '\n\n'.join(f'Schedule {i} supports fuel costs, purchased power and cost allocation with the detailed records for this filing.' for i in range(80))
    page = site_browser.new_page(viewport={'width':width,'height':812}, color_scheme='dark')
    try:
        packet = open_packet(page, private_url, packet_factory(text=text, plain=True))
        assert len(packet['items']) == 100
        nav = page.get_by_role('navigation', name='Review navigation')
        for label, target in [('Export','export-heading'),('Draft','draft-heading'),('Questions','questions-heading')]:
            link = nav.get_by_role('link', name=label, exact=True)
            link.click()
            assert page.evaluate('document.activeElement.id') == target
            assert page.locator('#'+target).bounding_box()['y'] >= nav.bounding_box()['height']
            assert link.bounding_box()['height'] >= 44
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert not urlsplit(page.url).fragment
    finally:
        page.close()


def test_private_edit_fields_disable_browser_text_helpers(site_browser: Browser, private_url: str, packet_factory: Callable[..., Path]) -> None:
    page = site_browser.new_page()
    try:
        open_packet(page, private_url, packet_factory(plain=True))
        assert page.locator('html').get_attribute('translate') == 'no'
        for field in page.locator('textarea, #export-path').all():
            assert field.get_attribute('spellcheck') == 'false'
            assert field.get_attribute('autocomplete') == 'off'
            assert field.get_attribute('autocapitalize') == 'off'
            assert field.get_attribute('autocorrect') == 'off'
    finally:
        page.close()


def test_history_return_does_not_restore_private_packet(site_browser: Browser, private_url: str, packet_factory: Callable[..., Path]) -> None:
    marker = 'PRIVATE_HISTORY_SYNTHETIC_2907'
    path = packet_factory(plain=True, text=f'The fuel costs and purchased power records contain the synthetic marker {marker} for this local privacy check.')
    page = site_browser.new_page()
    try:
        open_packet(page, private_url, path)
        page.locator('.question').first.get_by_label('Private reviewer note', exact=True).fill(marker)
        page.goto(private_url + '/viewer.css')
        page.go_back()
        expect(page.locator('#review')).to_be_hidden()
        expect(page.locator('#open')).to_be_disabled()
        assert page.locator('#packet-file').input_value() == ''
        assert marker not in page.locator('body').text_content()
        assert page.context.storage_state() == {'cookies': [], 'origins': []}
    finally:
        page.close()


@pytest.mark.parametrize('width,height',[(375,812),(768,1024),(1280,800),(1440,900)])
def test_return_to_public_explorer_sends_no_private_state(site_browser: Browser, private_url: str,
        packet_factory: Callable[...,Path], width: int, height: int) -> None:
    marker='PRIVATE_RETURN_SYNTHETIC_6098'
    public='https://pranava0x0.github.io/FERCforms/'
    path=packet_factory(plain=True,text=f'The proposed fuel costs and purchased power expenses include the synthetic marker {marker} for this local test.')
    page=site_browser.new_page(viewport={'width':width,'height':height},has_touch=width<1024,is_mobile=width<1024)
    requests=[]
    # The public page is replayed locally; no test draft is sent to a remote site.
    page.route(public,lambda route:route.fulfill(content_type='text/html',body='<h1>Public explorer</h1>'))
    page.on('request',lambda request:requests.append(request))
    try:
        open_packet(page,private_url,path)
        page.locator('.question').first.get_by_label('Private reviewer note',exact=True).fill(marker)
        back=page.get_by_role('navigation',name='Review navigation').get_by_role('link',name='Explorer',exact=True)
        expect(back).to_be_in_viewport()
        assert back.bounding_box()['height']>=44

        if width<1024:
            back.tap()
        else:
            back.click()
        expect(page).to_have_url(public)
        external=[r for r in requests if not r.url.startswith(private_url)]
        assert len(external)==1 and external[0].url==public and external[0].post_data is None
        assert 'referer' not in external[0].all_headers()
        page.go_back();expect(page.locator('#review')).to_be_hidden()
        assert marker not in page.locator('body').text_content()
        assert page.locator('#packet-file').input_value()==''
        assert page.context.storage_state()=={'cookies':[],'origins':[]}
    finally:
        page.close()


def test_deep_plain_text_jump_keeps_highlight_and_return_visible(site_browser: Browser, private_url: str, packet_factory: Callable[..., Path]) -> None:
    text = '\n\n'.join(f'Schedule {i} supports fuel costs, purchased power and cost allocation with the detailed records for this filing.' for i in range(80))
    page = site_browser.new_page(viewport={'width':375,'height':812}, color_scheme='dark')
    try:
        packet = open_packet(page, private_url, packet_factory(text=text, plain=True))
        last = packet['items'][-1]
        card = page.locator(f'[data-question-id="{last["id"]}"]')
        card.locator('.draft-jump').click()
        assert page.locator('#draft mark').text_content() == last['draft_citation']['quote']
        nav = page.get_by_role('navigation', name='Review navigation')
        top = page.locator('#draft mark').bounding_box()['y']
        assert nav.bounding_box()['height'] <= top < 812
        back = page.get_by_role('button', name='Back to review question', exact=True)
        assert 0 <= back.bounding_box()['y'] < 100
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        back.click()
        assert page.evaluate('document.activeElement.id') == last['id']
        assert not urlsplit(page.url).fragment
    finally:
        page.close()


@pytest.mark.parametrize('width', [375, 1280])
def test_audit_history_is_plain_context_on_each_matching_question(site_browser: Browser, private_url: str,
                                                                   packet_factory: Callable[..., Path], width: int) -> None:
    page = site_browser.new_page(viewport={"width": width, "height": 900})
    packet = open_packet(page, private_url, packet_factory("FERC", "1", text=(
        "The Company accrued allowance for funds used during construction on its projects. "
        "Depreciation rates and lobbying costs are described in the attached schedules for this filing.")))
    history = {h["theme"]: h for h in packet["audit_history"]}
    assert history, "a FERC Form 1 draft on audited topics should carry audit history"
    for item in packet["items"]:
        card = page.locator(f'[data-question-id="{item["id"]}"]')
        line = card.locator(".audit-history")
        h = history.get(item["theme"])
        if h is None:
            expect(line).to_have_count(0)
            continue
        expect(line).to_have_text(f"Audit history in eligible sources: {h['findings']} finding(s) in {h['audits']} audit report(s) "
                                  f"issued {h['first_issued']} to {h['last_issued']} have a verified passage on this topic. Context, not a score or prediction.")
        assert line.evaluate("n => n.children.length") == 0
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.close()

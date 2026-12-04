"""Measured paths to reports and official sources at phone/tablet/desktop sizes."""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, expect

SIZES = [(375,812),(768,1024),(1280,800),(1440,900)]
COLLECTIONS = ['ferc_audit','prudence_review','state_audit','state_rate_case','state_reference']


@pytest.mark.parametrize('width,height', SIZES)
@pytest.mark.parametrize('collection', COLLECTIONS)
def test_first_report_requires_no_scroll(site_browser: Browser, site_url: str,
        width: int, height: int, collection: str) -> None:
    context = site_browser.new_context(viewport={'width':width,'height':height})
    context.add_init_script("""Object.defineProperty(navigator,'doNotTrack',{get:()=> '1'});
      window.entryReady=null;
      new MutationObserver(()=>{if(window.entryReady===null && document.querySelector('#stream .card'))
        requestAnimationFrame(()=>{if(window.entryReady===null)window.entryReady=performance.now();});
      }).observe(document,{childList:true,subtree:true});""")
    page = context.new_page()
    errors: list[str] = []
    page.on('pageerror',lambda error:errors.append(str(error)))
    try:
        page.goto(site_url+'#/'+collection,wait_until='networkidle')
        first = page.locator('#stream .card').first
        expect(first).to_be_visible()
        page.wait_for_function('window.entryReady!==null')
        metrics = page.evaluate("""() => {
          const box=document.querySelector('#stream .card').getBoundingClientRect();
          const resources=performance.getEntriesByType('resource');
          return {width:innerWidth,height:innerHeight,visible:document.visibilityState,
            first_report_top:Math.round(box.top+scrollY),first_report_screens:(box.top+scrollY)/innerHeight,
            content_ms:Math.round(window.entryReady),page_screens:document.documentElement.scrollHeight/innerHeight,
            index_fetches:resources.filter(r=>r.name.endsWith('/data/reports_index.json')).length,
            full_corpus_fetches:resources.filter(r=>r.name.endsWith('/data/reports.json')).length,
            first_party_requests:resources.filter(r=>new URL(r.name).origin===location.origin).length,
            overflow:document.documentElement.scrollWidth>innerWidth};
        }""")
        destination = os.environ.get('FERC_UAT_DIR')
        if destination:
            folder=Path(destination);folder.mkdir(parents=True,exist_ok=True)
            name=f'{collection}-{width}'
            (folder/(name+'.json')).write_text(json.dumps(metrics,indent=2)+'\n')
            page.screenshot(path=str(folder/(name+'.png')))
        assert metrics['visible']=='visible' and not metrics['overflow']
        assert metrics['index_fetches']==1 and metrics['full_corpus_fetches']==0
        assert metrics['first_report_screens']<=.9, metrics
        assert not errors, errors
    finally:
        context.close()


@pytest.mark.parametrize('width,height', SIZES)
@pytest.mark.parametrize('collection', COLLECTIONS)
def test_source_opens_in_one_click_without_report_details(site_browser: Browser, site_url: str,
        width: int, height: int, collection: str) -> None:
    context=site_browser.new_context(viewport={'width':width,'height':height}, has_touch=width<1024, is_mobile=width<1024)
    context.add_init_script("Object.defineProperty(navigator,'doNotTrack',{get:()=> '1'});")
    # This checks the navigation path, not the availability of every remote host.
    context.route('**/*',lambda route: route.continue_() if route.request.url.startswith(site_url)
                  else route.fulfill(content_type='text/plain',body='Official source destination'))
    context.route('**/findings_*.json',lambda route:route.abort())
    page=context.new_page()
    try:
        page.goto(site_url+'#/'+collection)
        source=page.locator('#stream .card').first.locator('.card-source')
        expect(source).to_be_visible()
        box=source.bounding_box()
        assert box and 0<=box['y'] and box['y']+box['height']<=height
        assert box['height']>=44
        url=source.get_attribute('href')
        assert url and urlsplit(url).scheme in {'http','https'}
        with page.expect_popup() as popup_info:
            if width<1024:
                source.tap()
            elif width==1280:
                source.focus();page.keyboard.press('Enter')
            else:
                source.click()
        popup=popup_info.value
        popup.wait_for_load_state()
        assert popup.url==url
        assert not page.locator('#stream .card').first.evaluate('(e)=>e.open')
        assert not page.locator('#stream .thread').count()
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    finally:
        context.close()


@pytest.mark.parametrize('width,height', SIZES)
def test_case_brief_and_return_are_one_click_each(site_browser: Browser, site_url: str,
        width: int, height: int) -> None:
    page=site_browser.new_page(viewport={'width':width,'height':height})
    try:
        page.goto(site_url)
        link=page.get_by_role('link',name='Case brief',exact=True)
        expect(link).to_be_in_viewport()
        link.click()
        expect(page.locator('#brief-status')).to_contain_text('Brief ready')
        back=page.get_by_role('link',name='Back to explorer',exact=True)
        expect(back).to_be_in_viewport()
        assert back.bounding_box()['height']>=44
        back.click()
        expect(page.locator('#hero-search-input')).to_be_in_viewport()
    finally:
        page.close()


@pytest.mark.parametrize('width,height', [(375,812),(768,1024)])
def test_every_collection_is_one_tap_away(site_browser: Browser, site_url: str, width: int, height: int) -> None:
    page=site_browser.new_page(viewport={'width':width,'height':height},has_touch=True,is_mobile=True)
    try:
        page.goto(site_url)
        for collection in COLLECTIONS:
            tab=page.locator(f'[role="tab"][data-collection="{collection}"]')
            expect(tab).to_be_in_viewport(ratio=1)
            box=tab.bounding_box()
            assert box and box['height']>=44 and box['width']>=44
            tab.tap()
            expect(tab).to_have_attribute('aria-selected','true')
            source=page.locator('#stream .card').first.locator('.card-source')
            expect(source).to_be_in_viewport(ratio=1)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert page.evaluate('scrollY')==0
    finally:
        page.close()

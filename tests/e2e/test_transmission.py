"""Transmission chart interactions, source links, mobile layout and load failures."""
import json
from pathlib import Path
import pytest
from playwright.sync_api import expect

DATA=json.loads((Path(__file__).resolve().parents[2]/'docs/data/transmission.json').read_text())

@pytest.mark.parametrize('width,scheme',[(375,'light'),(375,'dark'),(1280,'light'),(1280,'dark')])
def test_transmission_view(page_factory,width,scheme):
    p=page_factory(width=width,color_scheme=scheme,hash_='transmission.html')
    expect(p.locator('#content')).to_be_visible()
    expect(p.locator('#chart rect[class^="tx-band"]')).to_have_count(48)
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    p.locator('#inspect-year').select_option('2023')
    expect(p.locator('#year-detail')).to_contain_text('319.7')
    expect(p.locator('#year-detail')).to_contain_text('251.4')
    p.locator('#inspect-year').select_option('2025')
    expect(p.locator('#year-detail')).to_contain_text('35.6B (nominal dollars)')
    p.get_by_text('Where do reported additions appear?',exact=True).click()
    expect(p.locator('#account-detail')).to_contain_text('190 utilities')
    expect(p.locator('#account-detail')).to_contain_text('26,461')
    p.locator('#spending-source').select_option('real')
    expect(p.locator('#year-detail')).to_contain_text('33.8B (2023 dollars)')
    p.locator('#inspect-year').select_option('2010')
    expect(p.locator('#year-detail')).to_contain_text('Spending: not available')
    p.locator('#show-spending').uncheck()
    expect(p.locator('.spending')).to_have_count(0)
    p.locator('#voltage').select_option('high')
    expect(p.locator('#legend')).not_to_contain_text('≤230')
    p.locator('#from-year').select_option('2024')
    expect(p.locator('#inspect-year option')).to_have_count(2)
    p.locator('#to-year').select_option('2020')
    assert p.locator('#from-year').input_value()=='2020'
    p.reload()
    expect(p.locator('#from-year')).to_have_value('2020')
    expect(p.locator('#voltage')).to_have_value('high')
    expect(p.locator('#spending-source')).to_have_value('real')
    p.locator('#evidence-search').fill('zzzz-unmatched')
    expect(p.locator('#evidence')).to_contain_text('No matching cited passages')
    p.locator('#evidence-search').fill('')
    expect(p.locator('.tx-evidence')).to_have_count(min(5,len(DATA['evidence'])))
    p.locator('#more-evidence').click()
    expect(p.locator('.tx-evidence')).to_have_count(10)
    with p.expect_download() as d:p.get_by_role('link',name='Download CSV',exact=True).click()
    assert 'form1_additions_billion_2023_usd' in Path(d.value.path()).read_text()
    p.screenshot(path=f'/tmp/ferc-transmission-{width}-{scheme}.png',full_page=True)


def test_transmission_evidence_navigation(page_factory):
    p=page_factory(hash_='transmission.html')
    expected=DATA['evidence'][0]
    a=p.get_by_role('link',name='Open in explorer').first
    assert expected['id'] in a.get_attribute('href')
    a.click()
    expect(p.locator(f'#r-{expected["id"]}')).to_be_visible()


def test_transmission_data_error(site_browser,site_url):
    p=site_browser.new_page()
    p.route('**/data/transmission.json',lambda route:route.fulfill(status=503,body='Unavailable'))
    p.goto(site_url+'transmission.html')
    expect(p.locator('#error')).to_contain_text('could not load')
    expect(p.locator('#content')).to_be_hidden()
    p.close()

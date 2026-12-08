"""Real account explorer rendering, deferred data, denominator and race checks."""
import json
from pathlib import Path
import pytest
from playwright.sync_api import expect

DATA = json.loads((Path(__file__).resolve().parents[2]/'docs/data/transmission_explorer.json').read_text())

@pytest.mark.parametrize('width,height',[(375,812),(768,1024),(1280,900)])
@pytest.mark.parametrize('scheme',['light','dark'])
def test_account_explorer(page_factory,width,height,scheme):
    p=page_factory(width=width,height=height,color_scheme=scheme,hash_='transmission-accounts.html')
    expect(p.locator('#values tbody tr')).to_have_count(15)
    expect(p.locator('#account-heading')).to_have_text('Station equipment')
    row=p.locator('#values tbody tr').last
    expect(row).to_contain_text('160 / 190')
    expected=DATA['years'][-1]['accounts']['StationEquipment']
    assert row.locator('td').nth(3).inner_text()==f'{100*float(expected["additions_usd"])/float(expected["matched_total_usd"]):.1f}%'
    assert not p.evaluate("performance.getEntriesByType('resource').some(r=>r.name.includes('transmission_utilities.json'))")
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert p.locator('#account-chart text').first.evaluate('(e)=>parseFloat(getComputedStyle(e).fontSize)*e.ownerSVGElement.getBoundingClientRect().width/1000') >= 14
    for id in ['account','utility']:
        p.locator('#'+id).focus();expect(p.locator('#'+id)).to_be_focused()
        assert p.locator('#'+id).bounding_box()['height']>=44
    p.locator('#utility').select_option('C000522')
    expect(p.locator('#scope')).to_contain_text('C000522')
    expect(p.locator('#values thead')).to_contain_text('Filing ID')
    p.locator('#account').select_option('Total')
    expect(p.locator('#values tbody tr').first).to_contain_text('-1,053,064')
    assert p.locator('#values tbody tr').first.locator('td').nth(3).inner_text()=='—'
    p.reload();expect(p.locator('#utility')).to_have_value('C000522')
    expect(p.locator('#values tbody tr')).to_have_count(15)
    p.locator('#utility').select_option('all')
    p.locator('#account').select_option('EnergyStorageEquipment')
    expect(p.locator('#values tbody tr').last.locator('td').nth(1)).to_have_text('—')
    p.screenshot(path=f'/tmp/account-{width}-{scheme}.png',full_page=True)


def test_account_overview_and_deferred_failures(site_browser,site_url):
    p=site_browser.new_page()
    p.route('**/transmission_explorer.json',lambda r:r.fulfill(status=503,body='unavailable'))
    p.goto(site_url+'transmission-accounts.html')
    expect(p.locator('#error')).to_contain_text('overview could not load')
    expect(p.locator('#account-panel')).to_be_hidden()
    p.unroute('**/transmission_explorer.json')
    p.route('**/transmission_utilities.json',lambda r:r.fulfill(status=200,body='{}'))
    p.reload();expect(p.locator('#values tbody tr')).to_have_count(15)
    p.locator('#utility').select_option('C000522')
    expect(p.locator('#error')).to_contain_text('data version differs')
    expect(p.locator('#values tbody tr')).to_have_count(0)
    p.locator('#utility').select_option('all')
    expect(p.locator('#error')).to_be_hidden();expect(p.locator('#values tbody tr')).to_have_count(15)
    p.close()


def test_stale_utility_response_does_not_replace_new_selection(site_browser,site_url):
    p=site_browser.new_page()
    p.goto(site_url+'transmission-accounts.html');expect(p.locator('#values tbody tr')).to_have_count(15)
    # A delayed promise reproduces an in-flight request without blocking the browser.
    p.evaluate("""() => {const original=window.fetch;window.fetch=(...args)=>String(args[0]).includes('transmission_utilities')?new Promise(resolve=>{window.releaseDetails=()=>resolve(original(...args));}):original(...args);} """)
    p.locator('#utility').select_option('C000522')
    p.locator('#utility').select_option('all')
    p.evaluate('window.releaseDetails()')
    expect(p.locator('#scope')).to_have_text('All reporting utilities · paired account/total population')
    expect(p.locator('#values thead')).to_contain_text('Account / total reporters')
    p.close()


@pytest.mark.parametrize('width,height',[(375,812),(768,1024),(1280,900)])
def test_account_access_budgets(page_factory,width,height):
    p=page_factory(width=width,height=height,hash_='transmission.html')
    old=p.get_by_text('Where do reported additions appear?',exact=True)
    old.scroll_into_view_if_needed();old.click()
    old_y=p.locator('#account-detail table').bounding_box()['y']+p.evaluate('scrollY')
    old_scroll=p.evaluate('scrollY')
    p.goto(p.url.split('transmission.html')[0]+'transmission-accounts.html',wait_until='networkidle')
    expect(p.locator('#values tbody tr')).to_have_count(15)
    first=p.locator('#values tbody tr').first
    first.scroll_into_view_if_needed()
    new_y=first.bounding_box()['y']+p.evaluate('scrollY')
    new_scroll=p.evaluate('scrollY')
    before=p.evaluate('performance.now()')
    p.locator('#utility').select_option('C000522')
    expect(p.locator('#scope')).to_contain_text('C000522')
    elapsed=p.evaluate('performance.now()')-before
    assert elapsed<3000
    assert new_y<2200
    assert Path(__file__).resolve().parents[2].joinpath('docs/data/transmission_explorer.json').stat().st_size<60000
    Path(f'/tmp/account-measure-{width}.json').write_text(json.dumps({'width':width,'height':height,'old_account_table_document_y':old_y,'old_scroll':old_scroll,'new_first_account_row_document_y':new_y,'new_scroll':new_scroll,'utility_selection_ms':round(elapsed),'old_account_disclosure_clicks':1,'new_account_disclosure_clicks':0}))

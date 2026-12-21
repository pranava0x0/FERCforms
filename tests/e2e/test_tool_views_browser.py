"""Ranking, comparison and term-grid views in a real browser at all three widths."""
import csv
import io
import json
from pathlib import Path

import pytest
from playwright.sync_api import expect

DOCS = Path(__file__).resolve().parents[2] / 'docs'
WIDTHS = [(375, 812), (768, 1024), (1280, 900)]


@pytest.mark.parametrize('width,height', WIDTHS)
@pytest.mark.parametrize('scheme', ['light', 'dark'])
def test_rankings_load_on_demand_and_open_a_utility(page_factory, width, height, scheme):
    p = page_factory(width=width, height=height, color_scheme=scheme, hash_='transmission-accounts.html')
    expect(p.locator('#values tbody tr')).to_have_count(15)
    assert not p.evaluate("performance.getEntriesByType('resource').some(r=>r.name.includes('transmission_utilities.json'))")
    expect(p.locator('#rank-scroll')).to_be_hidden()
    button = p.locator('#rank-load')
    button.scroll_into_view_if_needed()
    assert button.bounding_box()['height'] >= 44
    button.click()
    expect(p.locator('#rank-table tbody tr')).to_have_count(15)
    expect(p.locator('#rank-caption')).to_contain_text('160 of 190 utility filings')
    first = p.locator('#rank-table tbody tr').first
    expect(first).to_contain_text('Oncor')
    assert '?' in p.url and 'rank=2025' in p.url
    p.locator('#rank-more').click()
    expect(p.locator('#rank-table tbody tr')).to_have_count(160)
    expect(p.locator('#rank-more')).to_be_hidden()
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    first.locator('button').click()
    expect(p.locator('#utility')).to_have_value('C001486')
    expect(p.locator('#scope')).to_contain_text('C001486')
    p.screenshot(path=f'/tmp/rank-{width}-{scheme}.png', full_page=True)


def test_ranking_csv_follows_the_selected_account_and_year(page_factory):
    p = page_factory(hash_='transmission-accounts.html?account=Total&rank=2012')
    expect(p.locator('#rank-table tbody tr').first).to_be_visible()
    expect(p.locator('#account')).to_have_value('Total')
    with p.expect_download() as dl:
        p.locator('#rank-export').click()
    rows = list(csv.DictReader(io.StringIO(open(dl.value.path(), encoding='utf-8-sig').read())))
    held = json.loads((DOCS / 'data/transmission_utilities.json').read_text())
    expected = {cid: f['additions_usd']['Total'] for cid, fs in held.items() for f in fs
                if f['year'] == 2012 and 'Total' in f['additions_usd']}
    assert {r['cid']: r['account_additions_usd'] for r in rows} == expected
    assert all(r['year'] == '2012' and r['account'] == 'Total' for r in rows)
    p.locator('#account').select_option('StationEquipment')
    expect(p.locator('#rank-caption')).to_contain_text('Station equipment, 2012')


@pytest.mark.parametrize('width,height', WIDTHS)
def test_compare_utilities_from_a_shared_link(page_factory, width, height):
    p = page_factory(width=width, height=height, hash_='transmission-accounts.html?account=Total&compare=C000522,C000041')
    expect(p.locator('#compare-table tbody tr')).to_have_count(15)
    expect(p.locator('#compare-table thead')).to_contain_text('C000522')
    expect(p.locator('#compare-table tbody tr').first.locator('td').nth(1)).to_contain_text('-1,053,064')
    p.locator('#compare-1').select_option('')
    p.locator('#compare-2').select_option('')
    expect(p.locator('#compare-scroll')).to_be_hidden()
    expect(p.locator('#compare-status')).to_contain_text('Select a utility')
    assert 'compare=' not in p.url
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')


def test_failed_details_show_an_error_in_each_view(site_browser, site_url):
    p = site_browser.new_page()
    p.route('**/transmission_utilities.json', lambda r: r.fulfill(status=503, body='unavailable'))
    p.goto(site_url + 'transmission-accounts.html?compare=C000522')
    expect(p.locator('#compare-status')).to_contain_text('could not load')
    p.locator('#rank-load').click()
    expect(p.locator('#rank-status')).to_contain_text('could not load')
    expect(p.locator('#rank-scroll')).to_be_hidden()
    p.close()


@pytest.mark.parametrize('width,height', WIDTHS)
def test_term_grid_filters_the_timeline(page_factory, site_url, width, height):
    p = page_factory(width=width, height=height, hash_='large-load.html')
    expect(p.locator('#ll-status')).to_contain_text('24 entries')
    p.get_by_text('Compare terms across utilities').click()
    cell = p.locator('#ll-matrix button.ll-cell[data-category="collateral"][data-company^="Virginia"]')
    expect(cell).to_contain_text('3 entries')
    assert cell.bounding_box()['height'] >= 44
    cell.click()
    expect(p.locator('#ll-status')).to_contain_text('3 entries')
    expect(p.locator('#ll-category')).to_have_value('collateral')
    assert 'category=collateral' in p.url
    p.get_by_label('Documents issued through').fill('2025-11-30')
    p.get_by_role('button', name='Apply filters').click()
    expect(p.locator('#ll-matrix-note')).to_contain_text('through 2025-11-30')
    apco = p.locator('#ll-matrix button.ll-cell[data-company^="Appalachian"]')
    expect(apco).to_have_count(1)  # only the July 2025 collateral proposal predates the cutoff
    expect(apco).to_contain_text('Latest 2025-07-25')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')

"""Large-load decisions, dates, exports and responsive interaction in a real browser."""
import csv
import io
import json
from pathlib import Path
import pytest
from playwright.sync_api import expect


def open_timeline(page_factory,site_url,query='',width=1280):
    page=page_factory(width=width)
    page.goto(site_url+'large-load.html'+query)
    expect(page.locator('#ll-status')).to_contain_text('entries')
    return page


def test_original_role_and_separate_adoption(page_factory,site_url):
    p=open_timeline(page_factory,site_url)
    card=p.locator('#ll-apco-minimum-demand')
    expect(card).to_contain_text('Recommendation')
    expect(card).to_contain_text('Separate adoption passage')
    expect(card.locator('.ll-outcome')).to_contain_text('The findings and recommendations set forth in the Report are adopted.')
    expect(card).to_contain_text('Scheduled start not annotated')
    expect(p.locator('#ll-sc-workshop-schedule')).to_contain_text('Procedural direction')


def test_cutoff_excludes_later_outcomes_and_separates_future_start(page_factory,site_url):
    p=open_timeline(page_factory,site_url,'?through=2025-11-30')
    expect(p.locator('#ll-dominion-contract')).to_contain_text('Scheduled after cutoff: 2027-01-01')
    expect(p.locator('#ll-apco-minimum-demand')).to_have_count(0)
    expect(p.locator('#ll-dep-generic-petition')).to_have_count(0)
    expect(p.locator('#ll-apco-collateral-proposal .ll-outcome')).to_contain_text('No commission outcome annotated')
    p.get_by_label('Documents issued through').fill('2027-01-01');p.get_by_role('button',name='Apply filters').click()
    expect(p.locator('#ll-dominion-contract')).to_contain_text('Scheduled date reached by cutoff')
    p.go_back();expect(p.locator('#ll-apco-minimum-demand')).to_have_count(0)


def test_filters_csv_and_empty_reset(page_factory,site_url):
    p=open_timeline(page_factory,site_url)
    p.get_by_label('Term',exact=True).select_option('collateral');p.get_by_role('button',name='Apply filters').click()
    expect(p.locator('#ll-status')).to_contain_text('5 entries')
    with p.expect_download() as dl:p.get_by_role('button',name='Export selected evidence CSV').click()
    rows=list(csv.DictReader(io.StringIO(open(dl.value.path(),encoding='utf-8-sig').read())))
    assert any(r['citation_kind']=='adoption' and '#page=9' in r['source_page'] for r in rows)
    assert any(r['citation_kind']=='scheduled_start_basis' for r in rows)
    assert all(r['term_filter']=='collateral' for r in rows)
    assert all(r['attribution_quote'] and '#page=' in r['attribution_source'] for r in rows)
    held=json.loads((Path(__file__).resolve().parents[2]/'docs/data/large_load.json').read_text())
    events={e['id']:e for e in held['events']}
    for row in rows:
        e=events[row['entry_id']]
        citations=[e['passage'],*e['context'],e['adoption'],e['effective_basis']]
        assert any(a and a['quote']==row['quote'] and a['captured_at']==row['source_captured_at']
                   and a['pdf_sha256']==row['source_sha256'] for a in citations)
    p.get_by_label('Documents issued through').fill('2020-01-01');p.get_by_role('button',name='Apply filters').click()
    expect(p.locator('#timeline')).to_contain_text('does not establish that no policy exists')
    expect(p.locator('#ll-export')).to_be_disabled()
    p.get_by_role('button',name='Reset filters').click();expect(p.locator('#ll-status')).to_contain_text('24 entries')

@pytest.mark.parametrize('width',[375,768,1280])
def test_layout_context_and_theme(page_factory,site_url,width):
    p=open_timeline(page_factory,site_url,width=width)
    c=p.locator('#ll-dominion-minimum-demand')
    c.locator('summary').first.click()
    expect(c).to_contain_text('minimum demand charges shall not apply')
    p.get_by_role('button',name='Toggle dark mode').click()
    expect(p.locator('html')).to_have_attribute('data-theme','dark')
    assert p.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    assert p.get_by_label('Documents issued through').bounding_box()['height']>=44


def test_load_error_and_invalid_permalink(page_factory,site_url):
    p=page_factory();p.route('**/data/large_load.json',lambda route:route.fulfill(status=503,body='Unavailable'))
    p.goto(site_url+'large-load.html');expect(p.locator('#ll-error')).to_contain_text('503')
    expect(p.locator('#ll-export')).to_be_disabled()
    p.unroute('**/data/large_load.json');p.goto(site_url+'large-load.html?category=imaginary')
    expect(p.locator('#ll-error')).to_contain_text('Choose a term')
    expect(p.locator('#timeline li')).to_have_count(0)


def test_source_text_is_escaped_and_csv_formula_is_inert(page_factory,site_url):
    data=json.loads((Path(__file__).resolve().parents[2]/'docs/data/large_load.json').read_text())
    data['events'][0]['passage']['quote']='=HYPERLINK("https://example.invalid") <img src=x onerror="window.injected=1">'
    p=page_factory();p.route('**/data/large_load.json',lambda route:route.fulfill(json=data))
    p.goto(site_url+'large-load.html');expect(p.locator('#ll-status')).to_contain_text('24 entries')
    expect(p.locator('#timeline img')).to_have_count(0)
    assert p.evaluate('window.injected || null') is None
    with p.expect_download() as dl:p.locator('#ll-export').click()
    rows=list(csv.DictReader(io.StringIO(Path(dl.value.path()).read_text(encoding='utf-8-sig'))))
    assert rows[0]['quote'].startswith("'=HYPERLINK")


@pytest.mark.parametrize('width',[375,768,1280])
def test_entry_permalink_preserves_filters_and_clears_sticky_header(page_factory,site_url,width):
    p=open_timeline(page_factory,site_url,'?category=exit&through=2026-12-01',width=width)
    card=p.locator('#ll-dominion-capacity-reduction')
    card.get_by_role('link',name='Link to entry',exact=True).click()
    assert 'category=exit' in p.url and p.url.endswith('#ll-dominion-capacity-reduction')
    p.reload();expect(p.locator('#ll-status')).to_contain_text('3 entries')
    expect(card).to_contain_text('agrees to assume the associated capacity.')
    p.wait_for_timeout(150)
    assert card.bounding_box()['y'] >= p.locator('.site-header').bounding_box()['height']


@pytest.mark.parametrize('width',[375,768,1280])
def test_new_proposal_preserves_context_and_cutoff(page_factory,site_url,width):
    p=open_timeline(page_factory,site_url,'?role=request&through=2026-12-09',width=width)
    card=p.locator('#ll-va-proposed-ciac')
    expect(card).to_contain_text('No commission outcome annotated')
    expect(card).to_contain_text('Scheduled start not annotated')
    card.locator('summary').first.click()
    expect(card).to_contain_text('This Filing Effective XX-XX-XX.')
    expect(card).to_contain_text('CIAC is not required')
    expect(card).to_contain_text('minus the Transmission Revenue Credit')
    assert card.locator('a[href*="8ffx01"]').count()>0
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    p.get_by_label('Documents issued through').fill('2026-10-28')
    p.get_by_role('button',name='Apply filters').click()
    expect(p.locator('#ll-va-proposed-ciac')).to_have_count(0)


def test_coordination_status_remains_a_party_position(page_factory,site_url):
    p=open_timeline(page_factory,site_url,'?role=reported_position&through=2026-12-09')
    card=p.locator('#ll-va-coordination-status')
    expect(card).to_contain_text('potential agreements')
    expect(card).to_contain_text('No commission outcome annotated')
    expect(card).to_contain_text('Scheduled start not annotated')
    p.get_by_label('Documents issued through').fill('2026-11-29')
    p.get_by_role('button',name='Apply filters').click()
    expect(p.locator('#ll-va-coordination-status')).to_have_count(0)

from argparse import ArgumentParser
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def check(page, url, width, require_current_rank=False):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_viewport_size({'width': width, 'height': 850})
    page.goto(url)
    page.evaluate('document.fonts.ready')
    expect(page.locator('.panel:visible')).to_have_count(1)
    expect(page.get_by_role('radio', name='Aktuálny rank')).to_be_checked()
    expect(page.get_by_role('heading', name='Priemerný rank tímov', exact=True)).to_be_visible()
    overview = page.locator('#panel-all')
    all_entries = overview.locator('.entry')
    assert all_entries.count() > 0
    expect(overview.locator('[data-rank-mode="peak"]:visible')).to_have_count(0)
    if require_current_rank:
        expect(page.locator('.rank-status:visible')).to_contain_text('Riot Games API')
        expect(overview.locator('.entry[data-current-rank]:not([data-current-rank=""])').first).to_be_visible()
        expect(overview.locator('.entry [data-rank-mode="current"] .ranklabel:visible').first).to_be_visible()
    page.get_by_text('Sezónny peak', exact=True).click()
    expect(page.get_by_role('radio', name='Sezónny peak')).to_be_checked()
    expect(overview.locator('[data-rank-mode="current"]:visible')).to_have_count(0)

    def ranks():
        return all_entries.evaluate_all('entries => entries.map(row => row.dataset.peakRank)')

    populated = sorted((value for value in ranks() if value), key=float)
    missing = [''] * (all_entries.count() - len(populated))
    assert ranks() == list(reversed(populated)) + missing
    overview.locator('[data-sort=rank]').click()
    assert ranks() == populated + missing

    chosen = all_entries.first.get_attribute('data-code')
    overview.get_by_role('searchbox').fill(chosen)
    assert all_entries.filter(visible=True).count() >= 1
    overview.get_by_role('searchbox').fill('qzxqzx-no-such-team')
    expect(overview.locator('.empty')).to_be_visible()
    overview.get_by_role('searchbox').fill('')

    for group in 'ABCDEF':
        page.locator(f'nav [for=tab-{group}]').click()
        panel = page.locator(f'#panel-{group}')
        expect(panel).to_be_visible()
        expect(page.get_by_role('radio', name='Sezónny peak')).to_be_checked()
        entries = panel.locator('.entry')
        codes = entries.count()
        assert codes >= 2
        panel.locator('.expand').first.click()
        expect(panel.locator('.roster:visible')).to_have_count(1)
        assert panel.locator('.roster:visible [data-rank-mode="peak"]:visible').count() >= 10
        expect(panel.locator('.roster:visible [data-rank-mode="current"]:visible')).to_have_count(0)
        panel.locator('.match-link').click()
        expect(panel.locator('.matches tbody tr:visible')).to_have_count(codes * (codes - 1) // 2)
        measured = page.evaluate('document.documentElement.scrollWidth')
        assert measured <= width, f'Skupina {group}: {measured}px v okne {width}px'

    page.get_by_text('Aktuálny rank', exact=True).click()
    expect(page.get_by_role('radio', name='Aktuálny rank')).to_be_checked()
    panel = page.locator('#panel-F')
    expect(panel.locator('.roster:visible [data-rank-mode="peak"]:visible')).to_have_count(0)
    assert panel.locator('.roster:visible [data-rank-mode="current"]:visible').count() >= 10
    page.locator('nav [for=tab-all]').click()
    page.locator('.card.E').click()
    expect(page.locator('#panel-E')).to_be_visible()
    playoff_tab = page.locator('nav [for=tab-playoff]')
    if playoff_tab.count():
        playoff_tab.click()
        playoff = page.locator('#panel-playoff')
        expect(playoff.get_by_role('heading', name='Playoff')).to_be_visible()
        expect(playoff.locator('.series')).to_have_count(18)
        expect(playoff.get_by_text('Víťaz zápasu #1', exact=True)).to_be_visible()
        expect(playoff.get_by_text('Víťaz zápasu #2', exact=True)).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth') <= width
    assert not errors, errors


if __name__ == '__main__':
    parser = ArgumentParser(description='Verify both rank modes, all group tabs and mobile layouts.')
    parser.add_argument('page', nargs='?', default=str(Path(__file__).resolve().parent.parent / 'SAME_LoL_skupiny.html'))
    parser.add_argument('--require-current-rank', action='store_true', help='Require published Riot rank values.')
    args = parser.parse_args()
    remote = args.page.startswith(('http://', 'https://'))
    url = args.page if remote else Path(args.page).resolve().as_uri()
    with sync_playwright() as playwright, playwright.chromium.launch(headless=True) as browser:
        for width in (1280, 390, 320, 300):
            page = browser.new_page(offline=not remote)
            check(page, url, width, args.require_current_rank)
            page.close()
            print(f'Browser checks passed at {width}px')

"""Check current site list, strategy detail and paginated rendered rows against published certificates."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import time
from urllib.parse import quote
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
SITE = 'http://127.0.0.1:8788'


def get(path):
    for attempt in range(3):
        try:
            with urlopen(SITE + path + '?scope=quant_research', timeout=180) as response:
                return json.load(response)
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2)


def check_detail(lane, sid, expected):
    detail = get(f'/api/strategies/{lane}/{quote(sid, safe="")}')
    assert detail['lookahead'] == detail['strategy']['lookahead'] == expected, (lane, sid)


def check_pages(browser, lane, certificates):
    page = browser.new_page()
    page.set_default_timeout(90000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(f'{SITE}/#lane/{lane}', wait_until='domcontentloaded')
    rows = page.locator('tr[data-open-strategy]')
    rows.first.wait_for()
    seen = set()
    pages = []
    opened = []
    while True:
        ids = rows.evaluate_all('(xs) => xs.map(x => x.dataset.openStrategy)')
        assert ids and not seen.intersection(ids), (lane, ids[:2])
        seen.update(ids)
        pages.append(len(ids))
        for position, sid in enumerate(ids):
            sample = certificates[sid]
            if not (len(pages) == 1 and position == 0) and sample['item_id'] not in {'TS90-01','TS103-01','TS87-01'}:
                continue
            rows.nth(position).click()
            box = page.locator('#detail-content')
            box.get_by_text('选择偏差', exact=True).wait_for()
            verdict = sample['verdict']
            assert all(f['reason'] in box.inner_text() for f in verdict['findings'])
            box.get_by_text('核验比较与原账引用', exact=True).click()
            assert verdict['example']['result_sha256'] in box.inner_text()
            assert verdict['example']['comparison_id'] in box.inner_text()
            box.locator('[data-action="close-detail"]').click()
            opened.append(sample['item_id'])
        button = page.locator('[data-action="next-page"]')
        if not button.count() or button.is_disabled():
            break
        button.click()
    assert seen == certificates.keys() and not errors, (lane, len(seen), errors)
    page.close()
    return pages, opened


def check_filters(browser, lane, strategies):
    page = browser.new_page(viewport={'width': 390 if lane == 'adaptive_etf_rotation' else 1280, 'height': 850})
    page.goto(f'{SITE}/#lane/{lane}', wait_until='domcontentloaded')
    timing = page.get_by_role('group', name='前视偏差', exact=True)
    choice = page.get_by_role('group', name='选择偏差', exact=True)
    historic = choice.locator('[data-selection-pill="recorded"]')
    selected = {row['id'] for row in strategies if row['lookahead'].get('selection_finding') in
                ('historical_rank_reuse', 'documented_retrospective_selection')}
    assert int(historic.locator('span').inner_text()) == len(selected)
    historic.click()
    rows = page.locator('tr[data-open-strategy]')
    def visible():
        return set(rows.evaluate_all('(items) => items.map(r => r.dataset.openStrategy)'))
    assert visible() == selected and historic.get_attribute('aria-pressed') == 'true'
    hard = timing.locator('[data-filter-pill="hard"]')
    intersection = {r['id'] for r in strategies if r['id'] in selected and r['lookahead']['status'] == 'unusable_hard_lookahead'}
    assert int(hard.locator('span').inner_text()) == len(intersection)
    hard.click()
    assert visible() == intersection and historic.get_attribute('aria-pressed') == 'true'
    choice.locator('[data-selection-pill="all"]').click()
    assert hard.get_attribute('aria-pressed') == 'true'
    timing.locator('[data-filter-pill="all"]').click()
    assert int(choice.locator('[data-selection-pill="all"] span').inner_text().replace(',', '')) == len(strategies)
    if lane == 'adaptive_etf_rotation':
        assert page.locator('#bias-filters').evaluate('(e) => e.scrollWidth <= e.clientWidth')
    page.close()
    return dict(strategies=len(strategies), historical_selection=len(selected), also_hard_lookahead=len(intersection))


def run():
    results = {}
    filter_receipts = {}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        for path in sorted(ROOT.glob('*/certificates.json')):
            lane = path.parent.name
            cert_bytes = path.read_bytes()
            cert = json.loads(cert_bytes)
            strategies = cert['strategies']
            api = get('/api/lanes/' + lane)
            revision = api['source_revision']
            assert revision == cert['source_revision']
            assert {s['id']: s['lookahead'] for s in api['strategies']} == {
                sid: r['verdict'] for sid, r in strategies.items()}, lane
            stats = api['lane']['lookahead_stats']
            statuses = [r['verdict']['status'] for r in strategies.values()]
            assert stats['total'] == len(strategies)
            assert stats['hard_lookahead'] == statuses.count('unusable_hard_lookahead')
            assert stats['verified_debiased'] == statuses.count('verified_debiased')
            assert stats['limited_or_pending'] == statuses.count('audit_limited')
            digest = sha256(cert_bytes).hexdigest()
            pages, opened = check_pages(browser, lane, strategies)
            filter_receipts[lane] = check_filters(browser, lane, api['strategies'])
            def detail(sid):
                check_detail(lane, sid, strategies[sid]['verdict'])
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(detail, strategies))
            results[lane] = dict(url=f'{SITE}/#lane/{lane}', certificate_sha256=digest,
                                 list_rows=len(strategies), detail_responses=len(strategies), rendered_pages=pages,
                                 stats=stats, rendered_details=opened, javascript_errors=[])
            print(lane, len(strategies), flush=True)
        older = dict(adaptive_etf_rotation=(248, 248), bank_fire_cashflow=(212, 209))
        for lane, (total, hard) in older.items():
            live = get('/api/lanes/' + lane)
            assert len(live['strategies']) == total and live['lane']['lookahead_stats']['hard_lookahead'] == hard
            assert all(any(f['label'] == '选择偏差' for f in s['lookahead']['findings'])
                       and len(s['lookahead']['findings']) >= 2 for s in live['strategies'])
            filter_receipts[lane] = check_filters(browser, lane, live['strategies'])
        browser.close()
    assert len(results) == 4
    for item in get('/api/overview')['recent_spirals']:
        assert item['status'] != 'verified_debiased' or item['usable'] is True
    receipt = dict(source_revision=revision, lanes=results, detail_responses=sum(r['detail_responses']
                   for r in results.values()), older_lanes_checked=list(older), bias_filter_checks=filter_receipts)
    (ROOT/'website-acceptance.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


if __name__ == '__main__':
    run()

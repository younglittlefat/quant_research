"""Read-only browser acceptance against the running observatory; never refreshes it."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import time
import traceback

from playwright.sync_api import sync_playwright


@contextmanager
def ephemeral_observatory():
    import socket
    from threading import Thread

    import uvicorn
    from quant_research_observatory.app import DashboardService, create_app
    from quant_research_observatory.data import ObservatoryData

    app = create_app(DashboardService(reader=ObservatoryData(), refresh_seconds=0), start=False)
    server = uvicorn.Server(uvicorn.Config(app, log_level='warning'))
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
        worker = Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic()+30
            while not server.started:
                if not worker.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError('Ephemeral Observatory startup failed')
                time.sleep(.05)
            print(f'Engineering browser on 127.0.0.1:{port}', flush=True)
            yield f'http://127.0.0.1:{port}'
        finally:
            server.should_exit = True
            worker.join(30)


BOARD_FITS = '''(box) => ({container: [box.scrollWidth, box.clientWidth],
    clipped: [...box.querySelectorAll('th, td')].filter(c => c.scrollWidth > c.clientWidth + 1)
        .map(c => c.textContent.trim().replace(/\\s+/g, ' ').slice(0, 48))})'''
REVEALED = '''() => { const drawer = document.querySelector('#blind-compare');
    const box = drawer.getBoundingClientRect();
    const chart = document.querySelector('#blind-chart').getBoundingClientRect().top;
    return drawer.open && box.top === 0 && Math.abs(box.right - innerWidth) < 2 && chart < innerHeight; }'''


def verify_blind_research(base_url, output=None):
    """Exercise the separate blind view against an engineering Observatory instance."""
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='chrome', headless=True)
        page = browser.new_page(viewport={'width':1440, 'height':1000})
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('requestfailed', lambda r: errors.append((r.url, r.failure)))
        page.on('response', lambda r: errors.append((r.url, r.status)) if r.status >= 400 else None)
        page.set_default_timeout(60000)
        page.goto(base_url + '/#blind-research')
        page.locator('.blind-lane').first.wait_for()
        page.locator('button[data-font-scale=xlarge]').click()

        def responsive():
            for width, height in [(3840,2160), (1440,1000), (390,844)]:
                page.set_viewport_size({'width':width, 'height':height})
                assert page.evaluate("document.documentElement.dataset.fontScale === 'xlarge'")
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (page.url, width)
                summary = page.locator('.blind-round')
                if width >= 1440 and summary.count():
                    # Picker, result and action must share a line on landscape screens.
                    assert summary.evaluate("""s => {
                        const boxes = [...s.children].map(n => n.getBoundingClientRect());
                        return Math.max(...boxes.map(b => b.top)) < Math.min(...boxes.map(b => b.bottom));
                    }""")
                if page.locator('.blind-board').count():
                    # The leaderboard must never clip its right-most window column or any cell.
                    fit = page.locator('.blind-board').evaluate(BOARD_FITS)
                    assert fit['container'][0] <= fit['container'][1] and not fit['clipped'], (page.url, width, fit)
            page.set_viewport_size({'width':1440, 'height':1000})

        responsive()
        assert page.locator('.blind-lane').count() >= 3
        picker = page.get_by_role('combobox', name='选择研究轮次')
        names = picker.locator('option').all_text_contents()
        assert picker.input_value() == max(names, key=lambda name: int(name[1:]))
        trigger = page.locator('[data-open-round]')
        round_drawer = page.locator('#blind-round-detail')
        assert not round_drawer.is_visible() and not round_drawer.locator('article').count()
        picker.select_option('R107')
        assert '23.23%' in page.locator('.blind-round-result').inner_text()  # excludes the 25.45% continuous account
        trigger.click()
        assert round_drawer.get_by_role('heading', name='R107 研究详情').is_visible()
        report = round_drawer.get_by_text('A 路验收报告', exact=True)
        report.click()
        assert round_drawer.locator('details[open] pre').is_visible()
        candidate = round_drawer.locator('button[data-round-candidate]').first
        candidate.click()
        page.locator('#blind-chart path[data-series="strategy"]').wait_for()
        page.keyboard.press('Escape')
        assert round_drawer.is_visible() and candidate.evaluate('b => b === document.activeElement')
        assert round_drawer.locator('details[open] pre').is_visible()
        round_drawer.locator('[data-close-round]').click()
        assert trigger.evaluate('b => b === document.activeElement')
        page.locator('.blind-lane[href$="/aer_etf"]').click()
        chart = page.locator('#blind-chart')
        page.locator('[data-candidate]').first.wait_for()
        assert not page.locator('#blind-compare').evaluate('(d) => d.open')
        responsive()
        picker.select_option('R108')
        assert '21.92%' in page.locator('.blind-round-result').inner_text()
        trigger.scroll_into_view_if_needed()
        page.locator('.blind-board').evaluate('b => { b.scrollTop = 220; }')
        positions = '() => [window.scrollY, document.querySelector(".blind-board").scrollTop]'
        before_round = page.evaluate(positions)
        trigger.click()
        titles = round_drawer.locator('article h3').all_text_contents()
        assert titles and all(title.startswith('R108 ') for title in titles)
        assert round_drawer.locator('[data-batch="r108c-factorial"]').count() == 3
        page.keyboard.press('Escape')
        assert trigger.evaluate('b => b === document.activeElement') and page.evaluate(positions) == before_round
        rows = page.locator('[data-candidate]')
        groups = rows.evaluate_all('(rows) => rows.map(r => r.dataset.batch)')
        assert groups.count('m3b-aer-mvp-01') == 3 and groups.count('r104d-aer17-offense') == 3
        if output:
            page.screenshot(path=str(output/'blind-desktop-1440-board.png'))
        top = "window.scrollTo({top: 0, behavior: 'instant'})"
        board = page.locator('.blind-board')
        board.evaluate('(b) => { b.scrollIntoView({block:"start",behavior:"instant"}); b.scrollTop=0; }')
        before = board.locator('th').first.bounding_box()['y']
        board.evaluate('(b) => b.scrollTop = 350')
        assert abs(board.locator('th').first.bounding_box()['y'] - before) < 2
        assert '夏普' in rows.first.inner_text()
        for batch_id in ('r104d-aer17-offense', 'm3b-aer-mvp-01'):
            page.evaluate(top)
            button = page.locator(f'[data-batch="{batch_id}"] button').first
            with page.expect_response(lambda r: f'/batches/{batch_id}/candidates/' in r.url) as response:
                button.focus()
                button.press('Enter')
            assert response.value.ok
            # The right-side modal receives focus; the underlying leaderboard stays in place.
            page.wait_for_function(REVEALED, timeout=5000)
            assert page.evaluate('document.activeElement.matches("[data-close]")')
            chart.locator('.blind-source').wait_for()
            assert button.get_attribute('aria-pressed') == 'true'
            assert batch_id in page.locator('#blind-selected').inner_text()
            page.keyboard.press('Escape')
            assert button.evaluate('(b) => b === document.activeElement')
        page.evaluate(top)
        second = rows.nth(1)
        second_id = second.get_attribute('data-candidate')
        with page.expect_response(lambda r: f'/candidates/{second_id}/curves' in r.url):
            second.locator('td').nth(3).click()
        page.wait_for_function(REVEALED, timeout=5000)
        chart.locator('.blind-source').wait_for()
        assert '#2' in page.locator('#blind-selected .blind-rank-big').inner_text()
        if output:
            page.screenshot(path=str(output/'blind-desktop-1440-compare.png'))
        page.locator('[data-close]').click()
        page.wait_for_function("document.activeElement.matches('[data-pick]')")
        page.locator('[data-batch="m3b-aer-mvp-01"] button').first.click()
        page.wait_for_function(REVEALED, timeout=5000)
        chart.locator('.blind-source').wait_for()
        assert chart.locator('[data-group="market"] input').count() == 6
        assert chart.locator('[data-group="live"] input').count() == 6
        assert chart.locator('input[value="treasury_etf"]').is_checked()
        assert chart.locator('input:disabled').count() == 0
        for box in chart.locator('input').all():
            box.check()
            path = chart.locator(f'path[data-series="{box.input_value()}"]')
            assert path.evaluate('(p) => p.getTotalLength() > 0')
        assert chart.locator('path[data-series]').count() == 13
        assert '2020-01-02 至 2024-12-31' in chart.inner_text()
        assert chart.locator('.blind-bars > div').count() == 12
        chart.locator('[value="sp500_etf"]').uncheck()
        assert chart.locator('path[data-series="sp500_etf"]').count() == 0
        for label in ('早段留出 (V3-Early) · 补充诊断', '近段留出 (V3-Recent)', '探索期 (V1)'):
            chart.locator('select').select_option(label=label)
            assert chart.locator('path[data-series="strategy"]').is_visible()
            assert chart.locator('input[value="aer255_live_base"]').is_enabled() == ('Early' not in label)
        assert chart.locator('.blind-exposure').is_visible()
        page.locator('[data-close]').click()
        definition = '2b8f822dbb64bfe17dfad06ccb42a1c63c270229130cdbf55a02035d11899013'
        repeated = page.locator(f'.blind-board tr[data-definition="{definition}"]')
        assert repeated.count() == 1
        assert '不建议换成它' in repeated.inner_text()
        repeated.locator('button').click()
        appearance = page.get_by_label('查看哪次研究')
        batches = {option.split(' · ')[0] for option in appearance.locator('option').all_text_contents()}
        assert {'r107a-aer17-selection', 'r108a-aer17-persistence', 'r108b-aer17-volume-breakout'} <= batches
        with page.expect_response(lambda r: '/batches/r108a-aer17-persistence/candidates/' in r.url) as response:
            appearance.select_option(label='r108a-aer17-persistence · 批内 #1')
        assert response.value.ok
        pending = '还缺数据，暂时看不出该不该换'
        assert pending in page.locator('#blind-selected').inner_text()
        assert page.locator('#blind-nomination .blind-nomination-verdict').inner_text() == pending
        assert repeated.locator('button').get_attribute('aria-pressed') == 'true'
        page.locator('[data-close]').click()
        page.locator('[data-candidate="c5e6d94d94ae46239e13917a4f92dada"] button').click()
        page.locator('#blind-nomination-title').wait_for()
        assert page.locator('#blind-nomination .blind-nomination-verdict').inner_text() == '不建议换成它'
        chart.locator('select').select_option(value='continuous-2020')
        assert '1679 个交易日' in chart.inner_text()
        assert chart.locator('path[data-series="strategy"]').is_visible()
        assert page.locator('.blind-health article').count() == 10
        page.locator('[data-close]').click()
        page.locator('#blind-batch').select_option('m3b-aer-mvp-01')
        page.get_by_text('迭代推理日志', exact=True).click()
        assert page.locator('#blind-records pre').is_visible()
        page.locator('.blind-tabs a[href$="/trend_etf"]').click()
        page.locator('[data-batch="r104c-etf1878-rot"]').first.wait_for()
        page.locator('[data-batch="r104c-etf1878-rot"] button').first.click()
        chart.locator('path[data-series="live_t43_opening"]').wait_for()
        assert chart.locator('input[value="pool_equal_weight"]').is_disabled()
        responsive()
        page.locator('[data-close]').click()
        page.locator('.blind-tabs a[href$="/trend_mainboard"]').click()
        for batch_id in ('r104a-main-mom','r104b-main-rev'):
            page.locator('#blind-batch').select_option(batch_id)
            page.locator('#blind-records h3', has_text=batch_id).wait_for()
            assert '已完成，无入围策略' in page.locator('#blind-records').inner_text()
            assert page.locator('#blind-records pre, #blind-records code').count() == 0
        # Only unsealed batches may surface shortlisted rows or curves; locked batches stay redacted.
        mainboard = page.request.get(base_url + '/api/blind-research/lanes/trend_mainboard').json()
        unsealed = {b['id'] for b in mainboard['batches'] if b['phase'] == 'unsealed'}
        shown = set(page.locator('[data-candidate]').evaluate_all('(rows) => rows.map(r => r.dataset.batch)'))
        assert shown <= unsealed and not shown & {'r104a-main-mom', 'r104b-main-rev'}, (shown, unsealed)
        if shown:
            page.locator('[data-candidate] button').first.click()
            chart.locator('.blind-source').wait_for()
        else:
            assert chart.locator('svg,input,select').count() == 0
        responsive()
        page.wait_for_load_state('networkidle')
        assert not errors, errors
        print('PASS: lane cards, cross-batch AER rows, zero leaderboard overflow or clipped cells at 4K/1440/390, '
              'sticky header, Sharpe, right-side drawer, keyboard close and return focus, both benchmark groups, '
              'continuous R105-D account and C1-C10 verdict, completed empty batches, '
              '13 SVG paths, paired intervals, windows, iteration log, ETF and locked stock lanes, '
              '4K/desktop/mobile xlarge; zero console, page, request or HTTP errors.')
        browser.close()


def verify_polling(context, base_url, check):
    """Real browser timers/DOM with controlled responses; no production writes."""
    lane_id = 'financial_sector_tactical_allocation'
    overview = context.request.get(base_url+'/api/overview').json()
    lane = context.request.get(base_url+'/api/lanes/'+lane_id).json()
    counters = dict(status=0, overview=0, lane=0)
    version = ['browser-0']
    fail_lane = [False]
    def respond(route):
        url = route.request.url
        if '/api/status' in url:
            counters['status'] += 1
            route.fulfill(json=dict(view_revision=version[0], refreshing=False, stale=False, error=None))
        elif '/api/overview' in url:
            counters['overview'] += 1
            route.fulfill(json={**overview, 'view_revision': version[0], 'refreshing': False})
        elif '/api/lanes/' in url:
            counters['lane'] += 1
            if fail_lane[0]: route.fulfill(status=503, json={'detail': 'synthetic outage'})
            else: route.fulfill(json={**lane, 'lane': {**lane['lane'], 'description': 'poll-version '+version[0]}, 'loading': False})
        elif '/api/commits' in url: route.fulfill(json={'commits': []})
        else: route.continue_()
    page = context.new_page()
    page.route('**/api/**', respond)
    page.clock.install()
    page.goto(base_url+'/#lane/'+lane_id)
    page.locator('#strategy-search').wait_for()
    page.clock.pause_at(datetime.now(timezone.utc))
    initial = dict(counters)
    page.clock.run_for(30001)
    page.wait_for_function('document.querySelector("#strategy-search") !== null')
    check('idle_checks_small_status_only', counters['status'] == initial['status'] + 1 and
          counters['overview'] == initial['overview'] and counters['lane'] == initial['lane'])
    page.locator('#strategy-search').fill('FSTA')
    page.locator('#strategy-filter').select_option('results')
    page.locator('[data-sort="annual_return"]').click()
    if page.locator('[data-action="next-page"]:enabled').count():
        page.locator('[data-action="next-page"]').click()
    controls = '''() => ({query: document.querySelector('#strategy-search').value,
        sort: document.querySelector('th[aria-sort]').textContent,
        direction: document.querySelector('th[aria-sort]').getAttribute('aria-sort'),
        scope: document.querySelector('[data-scope][aria-pressed="true"]').dataset.scope,
        filter: document.querySelector('#strategy-filter').value,
        page: document.querySelector('.pagination span')?.textContent,
        cohort: document.querySelector('[data-control="cohort"]')?.value,
        benchmark: document.querySelector('#benchmark-select').value})'''
    context_before = page.evaluate(controls)
    version[0] = 'browser-1'
    page.clock.run_for(30001)
    page.wait_for_function('document.querySelector(".page-description").textContent.includes("browser-1")')
    page.wait_for_load_state('networkidle')
    check('idle_page_discovers_new_version', counters['overview'] == initial['overview'] + 1)
    check('automatic_update_preserves_controls', page.evaluate(controls) == context_before)
    page.evaluate('Object.defineProperty(document,"hidden",{configurable:true,value:true});document.dispatchEvent(new Event("visibilitychange"))')
    hidden = dict(counters)
    version[0] = 'browser-2'; page.clock.run_for(300001)
    check('hidden_page_stops_polling', counters == hidden)
    page.evaluate('Object.defineProperty(document,"hidden",{configurable:true,value:false});document.dispatchEvent(new Event("visibilitychange"))')
    page.clock.run_for(1)
    page.wait_for_function('document.querySelector(".page-description").textContent.includes("browser-2")')
    page.wait_for_load_state('networkidle')
    check('visible_page_immediately_catches_up', counters['status'] == hidden['status'] + 1)
    version[0] = 'browser-3'; fail_lane[0] = True
    page.clock.run_for(30001)
    page.wait_for_function('document.querySelector("#source-status").textContent.includes("自动更新失败")')
    page.wait_for_load_state('networkidle')
    check('failed_list_keeps_retry_pending', 'browser-2' in page.locator('.page-description').inner_text())
    fail_lane[0] = False; page.clock.run_for(30001)
    page.wait_for_function('document.querySelector(".page-description").textContent.includes("browser-3")')
    check('automatic_retry_recovers_without_click', '自动更新失败' not in page.locator('#source-status').inner_text())
    page.wait_for_load_state('networkidle')
    # Hold a request across hide/show. Returning must retain the immediate check
    # until the prior request completes, without overlapping poll loops.
    held = []
    page.route('**/api/status', lambda route: held.append(route))
    page.evaluate('document.dispatchEvent(new Event("visibilitychange"))')
    page.clock.run_for(1)
    page.wait_for_timeout(50)
    check('poll_in_flight_fixture', len(held) == 1, held_requests=len(held))
    page.evaluate('Object.defineProperty(document,"hidden",{configurable:true,value:true});document.dispatchEvent(new Event("visibilitychange"));Object.defineProperty(document,"hidden",{configurable:true,value:false});document.dispatchEvent(new Event("visibilitychange"))')
    version[0] = 'browser-4'
    page.unroute('**/api/status')
    held[0].fulfill(json=dict(view_revision='browser-3', refreshing=False, stale=False, error=None))
    page.wait_for_load_state('networkidle')
    page.clock.run_for(1)
    page.wait_for_function('document.querySelector(".page-description").textContent.includes("browser-4")')
    check('visible_during_request_preserves_immediate_check', True)
    page.close()


def run(base_url, output, annual=False):
    output.mkdir(parents=True, exist_ok=True)
    report = dict(started_at=datetime.now(timezone.utc).isoformat(), base_url=base_url,
                  checks=[], page_errors=[], console_errors=[], request_failures=[], api_errors=[], refresh_requests=0)
    def check(name, condition, **extra):
        report['checks'].append(dict(name=name, passed=bool(condition), **extra))
        print(json.dumps(report['checks'][-1], ensure_ascii=False), flush=True)
        if not condition:
            raise AssertionError(name)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='chrome', headless=True)
        context = browser.new_context(viewport={'width': 1440, 'height': 1000}, device_scale_factor=1)
        page = context.new_page()
        page.on('pageerror', lambda error: report['page_errors'].append(str(error)))
        page.on('console', lambda message: report['console_errors'].append(message.text) if message.type == 'error' else None)
        page.on('requestfailed', lambda request: report['request_failures'].append(dict(url=request.url, failure=request.failure)))
        def response_event(response):
            if '/api/' in response.url and response.status >= 400:
                report['api_errors'].append(dict(url=response.url, status=response.status))
        page.on('response', response_event)
        def request_event(request):
            if request.url.endswith('/api/refresh'):
                report['refresh_requests'] += 1
        page.on('request', request_event)
        page.set_default_timeout(30000)
        try:
            page.goto(base_url, wait_until='domcontentloaded')
            page.locator('.lane-ledger-row').first.wait_for()
            check('five_lane_overview', page.locator('.lane-ledger-row').count() == 5)
            check('desktop_no_document_overflow', page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            page.screenshot(path=str(output/'browser-desktop-overview.png'), full_page=True)
            # Read-only overview calls do not enqueue research or refresh work.
            for _ in range(48):
                # Idle keep-alive sockets can close at the five-second boundary.
                # Retry only connection resets for this idempotent readiness GET.
                overview = context.request.get(base_url+'/api/overview', max_retries=2).json()
                if not overview.get('refreshing'):
                    break
                time.sleep(5)
            report['source'] = {key: overview.get(key) for key in ('generated_at','source_revision','refreshing','stats','error')}
            check('initial_evidence_loading_completed', not overview.get('refreshing'))
            check('default_scope_is_project', overview.get('research_scope') == 'quant_research')
            fonts = page.locator('body,.summary-hint,.nav-link,.lane-title h3').evaluate_all(
                '(nodes)=>nodes.map(n=>parseFloat(getComputedStyle(n).fontSize))')
            check('desktop_readable_type', min(fonts) >= 14, font_sizes=fonts)
            for scope in ('historical_reference', 'unverified', 'quant_research'):
                page.locator(f'[data-scope="{scope}"]').click()
                page.locator(f'[data-scope="{scope}"][aria-pressed="true"]').wait_for()
                scoped = context.request.get(base_url+'/api/overview?scope='+scope).json()
                displayed = page.locator('.summary-number').first.inner_text().replace(',', '')
                check('scope_counts_'+scope, int(displayed) == scoped['stats']['strategy_count'])
                check('scope_preserves_live_'+scope, scoped['live'] == overview['live'])
            page.locator('[data-scope="historical_reference"]').click()
            page.locator('[data-scope="historical_reference"][aria-pressed="true"]').wait_for()
            page.locator('#navigation a[href="#lane/trend_following"]').click()
            page.locator('.strategy-name').first.wait_for()
            check('historical_reference_searchable', 'TREND-RISK-RECENT-54' in page.locator('#strategy-table').inner_text())
            page.locator('[data-scope="quant_research"]').click()
            page.locator('[data-scope="quant_research"][aria-pressed="true"]').wait_for()
            page.locator('#navigation a[href="#overview"]').click()
            page.locator('.lane-ledger-row').first.wait_for()
            lane_ids = [lane['id'] for lane in overview['lanes']]
            lane_names = {lane['id']:lane['name'] for lane in overview['lanes']}
            def navigate(lane_id):
                if page.url.split('#')[-1] != 'lane/'+lane_id:
                    with page.expect_response(lambda r: '/api/lanes/'+lane_id+'?' in r.url):
                        page.locator(f'#navigation a[href="#lane/{lane_id}"]').click()
                page.get_by_role('heading',name=lane_names[lane_id],exact=True).wait_for()
                page.locator('#strategy-table tbody tr').first.wait_for()
            for lane_id in lane_ids:
                navigate(lane_id)
                check('lane_navigation_'+lane_id, page.locator('#strategy-table tbody tr').count() > 0)
                check('no_nan_'+lane_id, 'NaN' not in page.locator('#strategy-table').inner_text())
            # FSTA has a bounded catalog and current result evidence.
            lane_id = 'financial_sector_tactical_allocation'
            navigate(lane_id)
            if page.locator('[data-action="next-page"]').count():
                first_id = page.locator('.strategy-name').first.get_attribute('data-strategy')
                page.locator('[data-action="next-page"]').click()
                check('pagination_changes_rows', page.locator('.strategy-name').first.get_attribute('data-strategy') != first_id)
                page.locator('[data-action="previous-page"]').click()
            page.locator('#strategy-search').fill('__no_such_strategy_for_browser_acceptance__')
            check('search_empty_state', page.locator('#strategy-table .empty-state').is_visible())
            page.locator('#strategy-search').fill('')
            page.locator('[data-sort="annual_return"]').click()
            check('sort_updates_aria', page.locator('th[aria-sort]').count() == 1)
            options = page.locator('#comparison-group option').evaluate_all('(nodes)=>nodes.map(n=>n.value)')
            group = next((value for value in options if value not in ('all','unknown')), None)
            if group:
                page.locator('#comparison-group').select_option(group)
                check('group_filter_has_results', page.locator('#strategy-table tbody tr').count() > 0)
                labels = page.locator('#strategy-table .comparison-group-badge').all_text_contents()
                check('group_filter_single_group', len(set(labels)) == 1)
                page.locator('#comparison-group').select_option('all')
            with page.expect_response(lambda r: '/api/lanes/' in r.url and 'benchmark=treasury' in r.url):
                page.locator('#benchmark-select').select_option('treasury')
            page.locator('#strategy-table tbody tr').first.wait_for()
            check('benchmark_selection_retained', page.locator('#benchmark-select').input_value() == 'treasury')
            check('market_difference_wording', '年化差 · 国债参考' in page.locator('#strategy-table').inner_text())
            page.screenshot(path=str(output/'browser-desktop-lane.png'), full_page=True)
            # Only an explicitly requested run loads one annual lane/window.
            if annual and page.locator('[data-action="cohort-annual"]').is_enabled():
                with page.expect_response(lambda r: '/api/lanes/' in r.url and 'cohort=cash_start_' in r.url):
                    page.locator('[data-action="cohort-annual"]').click()
                page.locator('#strategy-search').wait_for()
                check('annual_cohort_real_option', page.locator('[data-control="cohort"]').input_value().startswith('cash_start_'))
                page.screenshot(path=str(output/'browser-desktop-annual.png'), full_page=True)
                page.locator('[data-action="cohort-continuous"]').click()
                page.locator('#strategy-table tbody tr').first.wait_for()
            if page.locator('[data-action="cohort-custom"]').count():
                with page.expect_response(lambda r: '/api/lanes/' in r.url and 'cohort=custom_' in r.url):
                    page.locator('[data-action="cohort-custom"]').click()
                page.locator('#strategy-search').wait_for()
                check('custom_dates_preserved', page.locator('[data-control="cohort"]').input_value().startswith('custom_'))
                check('custom_not_labeled_annual', '年度' not in page.locator('[data-control="cohort"] option:checked').inner_text())
                page.locator('[data-action="cohort-continuous"]').click()
                page.locator('#strategy-table tbody tr').first.wait_for()
            lane_data = context.request.get(base_url+f'/api/lanes/{lane_id}?cohort=continuous&benchmark=treasury').json()
            chosen = next((row for row in lane_data['strategies'] if row.get('metrics',{}).get('annual_return') is not None), None)
            check('real_detail_candidate_available', chosen is not None)
            page.locator('#strategy-search').fill(chosen['id'])
            page.locator('.strategy-name').first.click()
            page.locator('.detail-body').wait_for(timeout=60000)
            check('detail_opens', page.locator('#strategy-dialog').is_visible())
            check('detail_has_actual_nav', page.locator('.nav-chart path').count() >= 1)
            actual_detail = context.request.get(base_url+f'/api/strategies/{lane_id}/{chosen["id"]}?cohort=continuous').json()
            expected_points = [sum(isinstance(point.get(key),(float,int)) for point in actual_detail['nav'])
                               for key in ('strategy','base','treasury','csi300','nasdaq100')]
            rendered_points = page.locator('.nav-chart path').evaluate_all(
                '(nodes)=>nodes.map(node=>(node.getAttribute("d").match(/[ML]/g)||[]).length)')
            check('nav_keeps_every_daily_point', rendered_points == [n for n in expected_points if n],
                  rendered_points=rendered_points, expected_points=expected_points)
            check('detail_has_four_references', page.locator('.comparison-table tbody tr').count() == 4)
            check('candidate_not_inferred_live', '本候选实盘待核验' in page.locator('#detail-content').inner_text())
            check('detail_relative_capital_wording', '相对起账资金' in page.locator('#detail-content').inner_text())
            page.locator('#strategy-dialog').evaluate('(node)=>node.scrollTop=0')
            page.screenshot(path=str(output/'browser-desktop-detail.png'), full_page=False)
            page.locator('.benchmark-notes summary').click()
            check('benchmark_notes_accessible', page.locator('.benchmark-notes').get_attribute('open') is not None)
            page.screenshot(path=str(output/'browser-desktop-benchmark-gaps.png'), full_page=False)
            page.keyboard.press('Escape')
            check('escape_closes_detail', not page.locator('#strategy-dialog').is_visible())
            page.locator('#navigation a[href="#overview"]').click()
            page.locator('.lane-ledger-row').first.wait_for()
            page.locator('#commits-content .commit-list').wait_for()
            check('real_commits_visible', page.locator('.commit-sha').count() > 0)
            check('source_time_visible', bool(page.locator('#source-status').inner_text()))
            page.screenshot(path=str(output/'browser-desktop-overview.png'), full_page=True)
            page.set_viewport_size({'width':390,'height':844})
            mobile_fonts = page.locator('body,.summary-hint,.nav-link,.lane-title h3,.research-scope button').evaluate_all(
                '(nodes)=>nodes.map(n=>parseFloat(getComputedStyle(n).fontSize))')
            check('mobile_readable_type', min(mobile_fonts) >= 14, font_sizes=mobile_fonts)
            check('mobile_overview_no_document_overflow', page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            page.screenshot(path=str(output/'browser-mobile-overview.png'), full_page=True)
            navigate(lane_id)
            check('mobile_lane_no_document_overflow', page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            check('mobile_table_scrolls_inside_region', page.locator('#strategy-table .table-container').evaluate('(node)=>node.scrollWidth > node.clientWidth'))
            table_fonts = page.locator('#strategy-table td,.strategy-name,.strategy-code,.ownership-label').evaluate_all(
                '(nodes)=>nodes.map(n=>parseFloat(getComputedStyle(n).fontSize))')
            check('table_readable_type', min(table_fonts) >= 14, font_sizes=sorted(set(table_fonts)))
            page.screenshot(path=str(output/'browser-mobile-lane.png'), full_page=True)
            page.locator('#strategy-search').fill(chosen['id'])
            page.locator('.strategy-name').first.click()
            page.locator('.detail-body').wait_for(timeout=60000)
            check('mobile_dialog_fits', page.locator('#strategy-dialog').evaluate('(node)=>node.getBoundingClientRect().width <= innerWidth'))
            page.locator('#strategy-dialog').evaluate('(node)=>node.scrollTop=0')
            page.screenshot(path=str(output/'browser-mobile-detail.png'), full_page=False)
            check('no_page_errors', not report['page_errors'], errors=report['page_errors'])
            check('no_console_errors', not report['console_errors'], errors=report['console_errors'])
            check('no_api_errors', not report['api_errors'], errors=report['api_errors'])
            check('no_refresh_requests', report['refresh_requests'] == 0)
            verify_polling(context, base_url, check)
            report['passed'] = True
        except Exception as exc:
            report.update(passed=False,error=str(exc),traceback=traceback.format_exc())
            page.screenshot(path=str(output/'browser-failure.png'),full_page=True)
            print(report['traceback'],flush=True)
        finally:
            report['finished_at'] = datetime.now(timezone.utc).isoformat()
            stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
            (output/f'browser-results-{stamp}.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
            (output/'browser-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
            browser.close()
    return report['passed']


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--url')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--blind', action='store_true', help='Verify the blind batch, archived curves and responsive layout')
    parser.add_argument('--annual',action='store_true',help='Request one real annual lane/window; never refresh')
    args=parser.parse_args()
    if args.blind:
        if args.output:
            args.output.mkdir(parents=True, exist_ok=True)
        if args.url:
            verify_blind_research(args.url.rstrip('/'), args.output)
        else:
            with ephemeral_observatory() as url:
                verify_blind_research(url, args.output)
        raise SystemExit(0)
    if not args.output:
        parser.error('--output is required for the overview and lane checks')
    raise SystemExit(0 if run((args.url or 'http://127.0.0.1:8788').rstrip('/'),args.output,args.annual) else 1)

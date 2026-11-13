"""Read-only browser acceptance against the running observatory; never refreshes it."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time
import traceback

from playwright.sync_api import sync_playwright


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
                overview = context.request.get(base_url+'/api/overview').json()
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
    parser.add_argument('--url',default='http://127.0.0.1:8788')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--annual',action='store_true',help='Request one real annual lane/window; never refresh')
    args=parser.parse_args()
    raise SystemExit(0 if run(args.url.rstrip('/'),args.output,args.annual) else 1)

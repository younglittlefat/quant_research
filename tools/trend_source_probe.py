"""Pre-design, preregistered Tushare data acquisition with bounded calls.

No signal, ranking, parameter selection, or candidate return is calculated.
The fixed requested symbols come from previously documented research/Base
universes. Each response and failure has its own immutable receipt.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
import urllib.request

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-continuous-v1'
TRIAL = 'TREND-DATA-SOURCE-04'


def ref(path):
    return {'path': str(Path(path).resolve()), 'sha256': file_hash(path)}


def request_plan(retry_failed=False):
    if retry_failed:
        previous = read_json(OUT/'source-probe-latest.json')['receipts_ref']
        receipts = read_json(verify_ref(previous, ROOT))
        pending = [{k: r[k] for k in ['id', 'endpoint', 'points', 'cap', 'params']}
                   for r in receipts if r['status'] == 'failed']
        assert pending, 'No failed request to retry'
        return {'requests': pending, 'previous_receipts_ref': previous,
                'selection': 'Retry only individually failed transport requests; all original responses and failures retained.',
                'candidate_designs': 0, 'candidate_returns': 0}
    # Read only instrument identities, not returns or strategy metrics.
    broad_path = Path('D:/git/quant-research/artifacts/snapshots-v3/etf/etf_quotes.parquet')
    broad = pd.read_parquet(broad_path, columns=['ts_code'])
    base = pd.read_csv(OUT/'base-recovery/compatible_pool.csv')
    symbols = sorted(set(base.ts_code)|set(broad.ts_code))
    requests = [
        {'id': 'calendar', 'endpoint': 'trade_cal', 'points': 2000, 'cap': 10000,
         'params': {'exchange': 'SSE', 'start_date': '20190101', 'end_date': '20260908'}},
        {'id': 'fund_basic', 'endpoint': 'fund_basic', 'points': 2000, 'cap': 15000,
         'params': {'market': 'E'}},
        {'id': 'etf_basic', 'endpoint': 'etf_basic', 'points': 8000, 'cap': 5000,
         'params': {'list_status': 'L'}}]
    for symbol in symbols:
        for endpoint, points, cap in [('fund_daily', 2000, 2000), ('fund_adj', 5000, 2000),
                                      ('fund_div', 2000, 2000), ('etf_limit', 2000, 3000)]:
            params = {'ts_code': symbol}
            if endpoint != 'fund_div':
                params.update(start_date='20190101', end_date='20260908')
            requests.append({'id': endpoint+'-'+symbol, 'endpoint': endpoint, 'points': points,
                             'cap': cap, 'params': params})
    return {'symbols': symbols, 'period': {'start': '2019-01-01', 'end': '2026-09-08'},
        'selection': 'union of existing deployed Base and already documented broad ETF research universe; no candidate data/returns inspected to select symbols',
        'symbol_inventory_refs': [ref(broad_path), ref(OUT/'base-recovery/compatible_pool.csv')],
        'docs': {'fund_daily': 'https://tushare.pro/document/1?doc_id=108',
                 'fund_adj': 'https://tushare.pro/document/1?doc_id=108',
                 'fund_div': 'https://tushare.pro/document/1?doc_id=108',
                 'etf_limit': 'https://tushare.pro/document/2?doc_id=491',
                 'permission_boundary': 'https://tushare.pro/document/1?doc_id=290'},
        'requests': requests, 'candidate_designs': 0, 'candidate_returns': 0}


def main(retry_failed=False):
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    if TRIAL not in state['trials']:
        plan = request_plan(retry_failed)
        plan_path = OUT/('source-request-plan-'+TRIAL+'.json')
        write_json(plan_path, plan)
        registration = {'trial_id': TRIAL, 'direction_id': 'trend-source-base-admission',
            'kind': 'diagnostic', 'stage': 'source_check',
            'window': {'start': '2019-01-01', 'end': '2026-09-08'},
            'expected': 'Documented <=8000-point daily prices, adjustments, dividends, identity and limits are actually returned for the predeclared instrument universe; full source readiness is judged only after the coverage/action audit.',
            'falsifier': 'Permission denial, capped/truncated results, missing listed-session prices or unexplained corporate actions block design for the affected source; an empty response is not passed coverage.',
            'resources': {'seconds': 1800., 'data_calls': len(plan['requests']), 'storage_bytes': 134217728},
            'memory_application': 'Use current etf_limit, preserve old quote-gap and suspension failures. 8000 points alone is not proof of actual permission or historical data.',
            'diagnostic_question': 'Which already documented ETF source families are truly complete and executable before any new strategy design?',
            'diagnostic_code_ref': ref(Path(__file__)), 'data_refs': [ref(plan_path)],
            'network_requests_ref': ref(plan_path)}
        if not retry_failed:
            registration.update(repair_of='TREND-DATA-SOURCE-03',
                repair_reason='Use official HTTP API with standard library; missing optional SDK caused failure before network activity.',
                repair_refs=[ref(OUT/'source-environment-failure.json')])
        ledger.plan(registration)
    state = ledger.status()['state']
    if state['trials'][TRIAL]['status'] == 'completed':
        print('Source trial already completed; no duplicate calls.')
        return
    # Verify exact preregistered code and requests before consuming provider data.
    trial = state['trials'][TRIAL]
    verify_ref(trial['diagnostic_code_ref'], ROOT)
    plan = read_json(verify_ref(trial['network_requests_ref'], ROOT))
    lease = ledger.claim(TRIAL, owner='trend-continuous', lease_seconds=1800)
    started = time.perf_counter()
    root = OUT/TRIAL/lease['token']
    root.mkdir(parents=True, exist_ok=False)
    write_json(root/'request-plan.json', plan)
    receipts = []
    calls = 0
    # Existing secure credential source, never printed, serialized or copied.
    token = os.environ.get('TUSHARE_TOKEN', '').strip()
    if not token:
        token = Path('D:/git/backtesting/doc/tushare_token.txt').read_text(encoding='utf-8').strip()
    for item in plan['requests']:
        assert item['points'] <= 8000
        t0 = time.perf_counter()
        calls += 1
        receipt = {**item, 'requested_at': datetime.now(timezone.utc).isoformat()}
        try:
            payload = json.dumps({'api_name': item['endpoint'], 'token': token,
                                  'params': item['params'], 'fields': ''}).encode('utf-8')
            request = urllib.request.Request('https://api.tushare.pro', data=payload,
                headers={'Content-Type': 'application/json'}, method='POST')
            with urllib.request.urlopen(request, timeout=25) as response:
                result = json.loads(response.read().decode('utf-8'))
            receipt['provider_code'] = result.get('code')
            if result.get('code') != 0:
                raise RuntimeError('provider returned error code')
            frame = pd.DataFrame(result['data']['items'], columns=result['data']['fields'])
            path = root/(item['id']+'.parquet')
            frame.to_parquet(path, index=False)
            receipt.update(status='cap_hit' if len(frame) >= item['cap'] else 'returned',
                rows=len(frame), columns=list(frame), data_ref=ref(path))
            for column in ['trade_date', 'ann_date', 'ex_date', 'cal_date']:
                if column in frame:
                    values = frame[column].dropna().astype(str)
                    if len(values):
                        receipt[column] = {'min': values.min(), 'max': values.max(), 'unique': values.nunique()}
        except Exception as exc:
            # Exception strings may contain credentials or URLs. Keep only type.
            receipt.update(status='failed', error_type=type(exc).__name__)
        receipt['seconds'] = time.perf_counter()-t0
        receipts.append(receipt)
        write_json(root/'receipts.json', receipts)
        if calls % 16 == 0 or calls == len(plan['requests']):
            print(json.dumps({'completed': calls, 'total': len(plan['requests']),
                'last': item['id'], 'last_status': receipt['status'],
                'failed': sum(r['status'] == 'failed' for r in receipts),
                'seconds': time.perf_counter()-started}), flush=True)
        if time.perf_counter()-started > 1600:
            break
        time.sleep(.13)
    finding = {'requested': len(plan['requests']), 'attempted': calls,
        'failed': sum(r['status'] == 'failed' for r in receipts),
        'cap_hits': sum(r['status'] == 'cap_hit' for r in receipts),
        'empty': sum(r.get('rows') == 0 for r in receipts),
        'candidate_designs': 0, 'candidate_returns': 0,
        'readiness': 'pending completeness, event and execution audit; returned data is not an admission certificate'}
    write_json(root/'result.json', finding)
    combined = {}
    if plan.get('previous_receipts_ref'):
        combined.update({r['id']: r for r in read_json(verify_ref(plan['previous_receipts_ref'], ROOT))})
    combined.update({r['id']: r for r in receipts})
    write_json(root/'combined-receipts.json', list(combined.values()))
    bundle = CentralStore().freeze_tree(root)
    usage = {'seconds': time.perf_counter()-started, 'data_calls': calls,
        'storage_bytes': sum(p.stat().st_size for p in root.rglob('*') if p.is_file())}
    ledger.finish(lease['token'], outcome={'finding': finding, 'evidence_refs': [bundle, ref(root/'receipts.json')]},
        usage=usage, reflection={'observed': f"Actual API attempt receipt: {calls} requests, {finding['failed']} failures, {finding['cap_hits']} cap hits, {finding['empty']} empty responses.",
            'explanation': 'Permissions and returned bytes are now observed; empty dividends may be valid only after corporate-action cross-check, and completeness still needs a calendar/listing/price audit.',
            'next_action': 'Audit exact expected sessions, dated asset identities, factor/action discrepancies, missing quotes and native execution fields before designing any candidate.',
            'memory_application': 'Old missing-quote and suspension cases remain distinct from economic negative results; no sample becomes independent OOS.',
            'failure_boundary': 'This is data preparation only. Price availability cannot certify historical first release, opening depth or a profitable strategy.'})
    write_json(OUT/'source-probe-latest.json', {'result_ref': ref(root/'result.json'),
        'receipts_ref': ref(root/'combined-receipts.json'), 'bundle': bundle})
    print('Source acquisition archived.', finding, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--trial-id', default=TRIAL)
    parser.add_argument('--retry-failed', action='store_true')
    args = parser.parse_args()
    TRIAL = args.trial_id
    main(args.retry_failed)

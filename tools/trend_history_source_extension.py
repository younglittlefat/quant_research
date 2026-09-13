"""Registered acquisition for the 33 selected early symbols not fetched in T04/05."""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import subprocess
import sys
import time
import urllib.request

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
TRIAL = 'TREND-HISTORY-SOURCE-35'
DIRECTION = 'trend-selected-historical-source-correction'


def request_plan():
    inventory = OUT / 'input-preparation/early-source-metadata-v1/inventory.json'
    old_ref = read_json(ROOT / 'artifacts/trend-continuous-v1/source-probe-latest.json')['receipts_ref']
    old = read_json(verify_ref(old_ref, ROOT))
    previous = {r['params']['ts_code'] for r in old if r['endpoint'] == 'fund_daily'}
    symbols = sorted(set(read_json(inventory)['symbols']) - previous)
    assert len(symbols) == 33
    requests = []
    for symbol in symbols:
        for endpoint, points, cap in [('fund_daily', 2000, 2000), ('fund_adj', 5000, 2000),
                                      ('fund_div', 2000, 2000), ('etf_limit', 2000, 3000)]:
            params = {'ts_code': symbol}
            if endpoint != 'fund_div':
                params.update(start_date='20190101', end_date='20260908')
            requests.append(dict(id=endpoint + '-' + symbol, endpoint=endpoint, points=points, cap=cap, params=params))
    return dict(symbols=symbols, requests=requests, inventory_ref=ref(inventory), previous_receipts_ref=old_ref,
                selection_ref=ref(OUT / 'selection-contract.json'),
                source_preparation_checkpoint_ref=ref(OUT / 'source-stop-checkpoint.json'),
                public_preparation_usage=dict(requests=332, accounting='288 explicit captures +13 futures-unit tool requests +18 northbound calendar/notices/page requests +3 original northbound documents +6 option term documents +2 option margin documents +1 split proof +1 failed manual DCE retry. Every earlier capture and failure remains in the frozen preparation bundle.',
                                              execution_seconds_charged_allowance=3600.,
                                              seconds_boundary='Conservative additional preparation charge; not claimed to be a measured sum of all parallel elapsed times.'),
                candidate_returns_computed=0, scope='Previously selected early pool only; no refetch of62 already captured symbols and no production database mutation.')


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    assert state['lease'] is None and TRIAL not in state['trials']
    plan = request_plan()
    plan_path = OUT / 'source-extension35-request-plan.json'
    assert not plan_path.exists()
    write_json(plan_path, plan)
    searched = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search',
                               '--lane', 'trend_following', '--query', 'halt source', '--limit', '4'],
                              cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True)
    search_path = OUT / 'source-extension35-history.json'
    write_json(search_path, json.loads(searched.stdout))
    mandate = ledger.mandate(state)
    checkpoint = read_json(OUT / 'source-stop-checkpoint.json')
    ledger.direction(dict(direction_id=DIRECTION, mechanism='Restore executable sources for the frozen historical capital selection',
        difference='Recovered exchange notices invalidate prior opening fills. Preserve all earlier prices and accounts while preparing exact halt intervals and fetching only the33 previously selected early symbols without actual source receipts.',
        scope=dict(assets=mandate['constraints']['assets'], holding_sessions=1, max_gross=1., tushare_points=8000),
        data_status='backfillable', first_falsifier='Unavailable source, capped response, unexplained quote/action date or forbidden fill prevents that source from admission.',
        priority_reason='Complete the existing678-definition/17-cohort task after the verified T34 source failure.',
        memory_query='halt source', memory_application='Retain T34 data failure, T33/T22 source correction, northbound semantic break, derivative unit/term defects, original formula clocks and all failed charges.',
        history_refs=[ref(search_path), ref(plan_path), checkpoint['report_ref'], checkpoint['preparation_bundle']],
        reopening=dict(reason='Verified source correction and missing original-pool acquisition; no new economic mechanism.',
                       evidence_refs=[checkpoint['report_ref'], checkpoint['preparation_bundle']])))
    ledger.decide(dict(mode='focused', direction_id=DIRECTION,
                       reason='Acquire and archive frozen missing sources before corrected execution admission.',
                       next_action='Capture132 provider responses once, retain failures, and validate calendar, actions, signal clocks and engine interfaces in the next source acceptance.'))
    ledger.plan(dict(trial_id=TRIAL, direction_id=DIRECTION, kind='diagnostic', stage='source_check',
        repair_of='TREND-HISTORY-REST-34', repair_reason='Primary exchange evidence disproves assumed opening execution; this trial acquires and archives source repair inputs without new candidate returns.',
        repair_refs=[checkpoint['report_ref'], checkpoint['stopped_bundle'], checkpoint['preparation_bundle']],
        window=dict(start='2019-01-01', end='2026-09-08'),
        diagnostic_question='Can missing selected early instruments return actual raw prices, factors, dividends and limits, while exact source corrections remain separately audited?',
        diagnostic_code_ref=ref(__file__), data_refs=[ref(plan_path), checkpoint['preparation_bundle']], network_requests_ref=ref(plan_path),
        resources=dict(seconds=7200., data_calls=464, storage_bytes=4294967296),
        expected='132 bounded provider requests return exact source bytes; all existing independent source/engine preparations and their known limits remain archived.',
        falsifier='Error, cap hit or empty required prices/limits is recorded as missing source. No response count certifies full executability or first-publication vintage.',
        memory_application='No selected definition is dropped by return. Original failed reservations remain; charge332 public preparation requests in addition to132 new provider calls.'))
    lease = ledger.claim(TRIAL, owner='trend-continuous', lease_seconds=3600)
    started = time.perf_counter()
    root = OUT / TRIAL / lease['token']
    root.mkdir(parents=True)
    write_json(root / 'request-plan.json', plan)
    receipts = []
    token = os.environ.get('TUSHARE_TOKEN', '').strip()
    if not token:
        token = Path('D:/git/backtesting/doc/tushare_token.txt').read_text(encoding='utf-8').strip()
    assert token
    for index, item in enumerate(plan['requests']):
        record = dict(**item, requested_at=datetime.now(timezone.utc).isoformat())
        try:
            payload = json.dumps(dict(api_name=item['endpoint'], token=token, params=item['params'], fields='')).encode('utf-8')
            request = urllib.request.Request('https://api.tushare.pro', data=payload,
                                             headers={'Content-Type': 'application/json'}, method='POST')
            with urllib.request.urlopen(request, timeout=25) as response:
                result = json.loads(response.read().decode('utf-8'))
            record['provider_code'] = result.get('code')
            if result.get('code') != 0:
                raise RuntimeError('provider returned error code')
            frame = pd.DataFrame(result['data']['items'], columns=result['data']['fields'])
            path = root / (item['id'] + '.parquet')
            frame.to_parquet(path, index=False)
            record.update(status='cap_hit' if len(frame) >= item['cap'] else 'returned', rows=len(frame), data_ref=ref(path))
        except Exception as exc:
            record.update(status='failed', error_type=type(exc).__name__)
        receipts.append(record)
        write_json(root / 'receipts.json', receipts)
        ledger.heartbeat(lease['token'], lease_seconds=3600)
        print(json.dumps(dict(completed=index + 1, total=len(plan['requests']), id=item['id'], status=record['status'], rows=record.get('rows'))), flush=True)
    previous = read_json(verify_ref(plan['previous_receipts_ref'], ROOT))
    assert not {r['id'] for r in previous} & {r['id'] for r in receipts}
    write_json(root / 'combined-receipts.json', previous + receipts)
    finding = dict(status='source_acquired_not_admitted', requests=len(receipts), provider_api_calls=len(receipts),
                   prior_public_requests_charged=332, failed=sum(r['status'] == 'failed' for r in receipts),
                   cap_hits=sum(r['status'] == 'cap_hit' for r in receipts), empty=sum(r.get('rows') == 0 for r in receipts),
                   covered_symbols=95, candidate_returns_computed=0, preparation_bundle=checkpoint['preparation_bundle'])
    write_json(root / 'result.json', finding)
    bundle = ledger.store.freeze_tree(root)
    preparation_bytes = sum(p.stat().st_size for p in (OUT / 'input-preparation').rglob('*') if p.is_file())
    usage = dict(seconds=time.perf_counter() - started + 3600., data_calls=len(receipts) + 332,
                 storage_bytes=preparation_bytes + sum(p.stat().st_size for p in root.rglob('*') if p.is_file()))
    ledger.finish(lease['token'], outcome=dict(finding=finding, evidence_refs=[bundle, checkpoint['preparation_bundle'], ref(root / 'receipts.json')]),
        usage=usage, reflection=dict(observed=f"Captured{len(receipts)} bounded provider responses with{finding['failed']} failures and{finding['cap_hits']} cap hits; preserved332 earlier public requests and source/account corrections.",
            explanation='Actual returned raw data and primary halt proof can now be reconciled with calendar, issuer actions, observed signal bars and independently funded engines. Acquisition is distinct from source admission.',
            next_action='Repair/validate exact sources per symbol and cohort, then admit corrected Base and candidate execution interfaces before new account returns.',
            memory_application='Keep all old data failures, forbidden opening fills, northern-flow semantics and original formula/account limitations. No new OOS or strategy qualification.',
            failure_boundary='Required empty or failed source remains blocked; historical vintage and opening depth are not certified by a successful HTTP response.'))
    write_json(OUT / 'source-extension35-latest.json', dict(root=str(root), bundle=bundle, finding=finding,
                                                          receipts_ref=ref(root / 'combined-receipts.json')))
    print(json.dumps(finding), flush=True)


if __name__ == '__main__':
    main()

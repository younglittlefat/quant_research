"""Acquire the frozen recent-source plan without executing any candidate NAV."""
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_history_recent_source_plan import ROOT, OUT, EXCHANGES


def fetch(item, fields, token):
    data = json.dumps(dict(api_name=item['endpoint'], token=token, params=item['params'], fields=fields)).encode('utf-8')
    request = urllib.request.Request('https://api.tushare.pro', data=data,
        headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode('utf-8'))
    code = result.get('code')
    # Provider error messages are retained only after removing the credential.
    message = str(result.get('msg') or '').replace(token, '[credential removed]')
    if code != 0:
        return None, code, message
    body = result.get('data') or {}
    return pd.DataFrame(body.get('items') or [], columns=body.get('fields') or []), code, message


def dates(frame, field):
    raw = frame[field].astype(str).str.replace('-', '', regex=False).str[:8]
    parsed = pd.to_datetime(raw, format='%Y%m%d', errors='raise')
    require(parsed.notna().all(), 'provider returned a null date')
    return raw


def validate(frame, item, fields):
    require(set(fields.split(',')) <= set(frame.columns), 'provider schema omitted requested fields')
    if frame.empty:
        return
    params = item['params']
    if item.get('date_field'):
        value = dates(frame, item['date_field'])
        if 'start_date' in params:
            require(value.between(params['start_date'], params['end_date']).all(), 'returned dates leave requested interval')
        if 'trade_date' in params:
            require(value.eq(params['trade_date']).all(), 'returned dates differ from requested session')
        if item.get('expected_period'):
            require(value.eq(item['expected_period']).all(), 'returned financial reporting period changed')
    for field in ['ts_code', 'symbol', 'fut_code', 'opt_code', 'market_type']:
        if field in params and field in frame:
            # The yc_cb documentation itself shows numeric101 for requested1001.CB;
            # preserve it for the original ingestion mapping rather than inventing a replacement.
            if item['endpoint'] == 'yc_cb' and field == 'ts_code':
                require(set(frame[field].astype(str)) <= {'1001.CB', '101'}, 'unknown curve identifier')
            else:
                expected = {str(params[field]).upper()}
                if field == 'ts_code' and item['endpoint'] in {'stk_managers', 'stk_rewards'}:
                    expected = {code.strip().upper() for code in str(params[field]).split(',')}
                require(frame[field].astype(str).str.upper().isin(expected).all(), 'provider returned an unrelated requested identifier')
    if item['endpoint'] == 'yc_cb':
        require(frame.curve_type.astype(str).eq(params['curve_type']).all(), 'curve type differs from original source')
        require(pd.to_numeric(frame.curve_term).eq(params['curve_term']).all(), 'curve term differs from original source')
    if item['endpoint'] == 'hsgt_top10':
        rank = pd.to_numeric(frame['rank'], errors='raise')
        require(len(frame) <= 10 and rank.between(1, 10).all() and rank.mod(1).eq(0).all(), 'invalid top10 rank or count')
        require(not frame.duplicated(['trade_date', 'market_type', 'rank']).any() and
                not frame.duplicated(['trade_date', 'market_type', 'ts_code']).any(), 'duplicate top10 rank or stock')


def split_interval(item, number):
    begin, end = [pd.Timestamp(item['params'][k]) for k in ['start_date', 'end_date']]
    if begin == end:
        return []
    middle = begin + pd.Timedelta(days=(end - begin).days // 2)
    return [dict(item, params={**item['params'], 'start_date': a.strftime('%Y%m%d'), 'end_date': b.strftime('%Y%m%d')},
                 parent=number, attempt=1)
            for a, b in [(begin, middle), (middle + pd.Timedelta(days=1), end)]]


def holding_requests(frame, item, number):
    """Use each returned monthly contract's actual mapped dates, never a root total."""
    result = []
    root = item['params']['ts_code']
    require(not frame.duplicated(['ts_code', 'trade_date']).any(), 'root mapping contains duplicate dates')
    for contract, rows in frame.groupby('mapping_ts_code', sort=True):
        require(isinstance(contract, str) and '.' in contract, 'mapping lacks a monthly contract')
        sessions = sorted(dates(rows, 'trade_date').unique())
        symbol, suffix = contract.split('.')
        require(suffix == root.split('.')[1] and
                re.fullmatch(re.escape(root.split('.')[0]) + r'\d{3,4}', symbol),
                'mapped contract is not a monthly contract of the requested root')
        result.append(dict(endpoint='fut_holding', mode='interval', cap=2000,
            params=dict(symbol=symbol, exchange=EXCHANGES[suffix], start_date=sessions[0], end_date=sessions[-1]),
            date_field='trade_date', query_id=item['query_id'] + ':' + contract,
            mapped_root=root, mapped_contract=contract, mapped_dates=sessions, parent=number, attempt=1))
    return result


def capture(plan, root, ledger, token_id):
    credential = os.environ.get('TUSHARE_TOKEN', '').strip()
    if not credential:
        credential = Path('D:/git/backtesting/doc/tushare_token.txt').read_text(encoding='utf-8').strip()
    require(credential, 'existing provider credential unavailable')
    pending, receipts, leaves, pages, denied = deepcopy(plan['requests']), [], [], {}, set()
    started, last_beat = time.perf_counter(), time.perf_counter()
    while pending and len(receipts) < plan['max_provider_calls'] and time.perf_counter() - started < plan['max_seconds'] - 300:
        item = pending.pop(0)
        endpoint = item['endpoint']
        if endpoint in denied:
            leaves.append(dict(item, coverage='not_attempted_after_permission_denial'))
            continue
        number = len(receipts) + 1
        record = dict(item, number=number, requested_at=datetime.now(timezone.utc).isoformat())
        try:
            frame, code, message = fetch(item, plan['fields'][endpoint], credential)
            record.update(provider_code=code, provider_message=message)
            if code != 0 and ('权限' in message or 'permission' in message.lower()):
                denied.add(endpoint)
                record.update(status='permission_denied', coverage='unresolved_permission')
                leaves.append(deepcopy(record))
            else:
                require(code == 0, 'provider error')
                path = root / 'raw' / (f'{number:04d}-' + endpoint + '.parquet')
                path.parent.mkdir(parents=True, exist_ok=True)
                frame.to_parquet(path, index=False)
                record.update(rows=len(frame), data_ref=ref(path), duplicate_raw_rows=int(frame.duplicated().sum()))
                validate(frame, item, plan['fields'][endpoint])
                if item['mode'] == 'pages':
                    state = pages.setdefault(item['query_id'], dict(seen=set(), page_hashes=set(), completed_pages=[], rows=0))
                    row_hashes = set(pd.util.hash_pandas_object(frame, index=False).tolist())
                    digest = sha256(frame.to_json(orient='split', index=False).encode()).hexdigest()
                    require(frame.empty or (digest not in state['page_hashes'] and row_hashes - state['seen']),
                            'pagination repeated a page or made no progress')
                    record['cross_page_duplicate_rows'] = len(row_hashes & state['seen'])
                    state['seen'].update(row_hashes)
                    state['page_hashes'].add(digest)
                    state['completed_pages'].append(number)
                    state['rows'] += len(frame)
                    if frame.empty:
                        record.update(status='empty_continuation', coverage='complete_pagination')
                        leaves.append(dict(record, completed_page_numbers=state['completed_pages'], total_rows=state['rows']))
                    elif len(state['completed_pages']) >= item['max_pages']:
                        record.update(status='page_bound', coverage='unresolved_page_bound')
                        leaves.append(deepcopy(record))
                    else:
                        record['status'] = 'page_progress'
                        pending.insert(0, dict(item, params={**item['params'], 'offset': item['params']['offset'] + len(frame)},
                                               parent=number, attempt=1))
                elif len(frame) >= item['cap']:
                    record['status'] = 'cap_hit'
                    children = split_interval(item, number) if item['mode'] == 'interval' else []
                    if children:
                        pending[0:0] = children
                    else:
                        leaves.append(dict(record, coverage='unresolved_single_request_cap'))
                else:
                    record.update(status='empty' if frame.empty else 'returned', coverage='complete_uncapped_query')
                    leaves.append(deepcopy(record))
                    if endpoint == 'fut_mapping':
                        pending.extend(holding_requests(frame, item, number))
        except Exception as exc:
            record.update(status='failed', error_type=type(exc).__name__, error=str(exc).replace(credential, '[credential removed]'))
            if item['attempt'] < 2:
                pending.insert(0, dict(item, parent=number, attempt=item['attempt'] + 1))
            else:
                leaves.append(dict(record, coverage='unresolved_error'))
        receipts.append(record)
        write_json(root / 'receipts.json', receipts)
        write_json(root / 'leaf-coverage.json', leaves)
        write_json(root / 'pending-requests.json', pending)
        print(json.dumps(dict(calls=len(receipts), pending=len(pending), endpoint=endpoint, status=record['status'], rows=record.get('rows'))), flush=True)
        if time.perf_counter() - last_beat > 30:
            ledger.heartbeat(token_id, lease_seconds=3600)
            last_beat = time.perf_counter()
        require(sum(p.stat().st_size for p in (root / 'raw').glob('*.parquet')) < plan['max_storage_bytes'] - 100_000_000,
                'raw source capture exceeded its byte budget')
        time.sleep(1.05)
    write_json(root / 'receipts.json', receipts)
    write_json(root / 'leaf-coverage.json', leaves)
    write_json(root / 'pending-requests.json', pending)
    return receipts, leaves, pending


def main(trial, plan_path):
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    require(state['lease'] is None and trial not in state['trials'], 'inspect existing trial and active lease before acquisition')
    require(not any(t.get('reflection', {}).get('pending') for t in state['trials'].values()), 'prior batch review is pending')
    plan_ref = ref(plan_path)
    plan = read_json(verify_ref(plan_ref, ROOT))
    verify_ref(plan['code_ref'], ROOT)
    sources = [plan_ref, ref(__file__), plan['extension_ref'], plan['calendar_ref'], plan['prior_horizon_ref'],
               plan['docs_ref'], plan['accounting_profile_ref'], plan['accounting_snapshot_ref'],
               *plan.get('preparation_source_refs', [])]
    for reference in sources:
        verify_ref(reference, ROOT)
    mandate = ledger.mandate(state)
    search_path = OUT / (trial + '-history.json')
    searched = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search', '--lane',
        'trend_following', '--query', 'recent source', '--limit', '4'], cwd=ROOT, capture_output=True,
        text=True, encoding='utf-8', check=True)
    write_json(search_path, json.loads(searched.stdout))
    direction = 'trend-selected-recent-source-tail'
    ledger.direction(dict(direction_id=direction,
        mechanism='Complete known source tails for the same selected original historical definitions',
        difference='Frozen metadata proves missing recent financial, fund-holding, derivative and other feature inputs; this extends their exact input scope only.',
        scope=dict(assets=mandate['constraints']['assets'], holding_sessions=1, max_gross=1., tushare_points=8000),
        data_status='backfillable', first_falsifier='A capped, repeated, missing-field or failed source stays explicitly unresolved.',
        priority_reason='The selected17-cohort task includes recent windows beyond the original source horizon.',
        memory_query='recent source', memory_application='Retain source failures, current-revision limits, original controls and unavailable northbound semantics. No zero filling or new economic selection.',
        history_refs=[ref(search_path), *sources],
        reopening=dict(reason='Same authorized678 definitions and17 cohorts, with no new mechanism or new OOS.',
                       evidence_refs=[mandate['requirements_ref'], *sources])))
    ledger.decide(dict(mode='focused', direction_id=direction, reason='Prepare missing recent source intervals for selected original formulas.',
        next_action='Capture bounded raw requests and explicit pagination/cap/error coverage, then reconcile original formulas before account admission.'))
    ledger.plan(dict(trial_id=trial, direction_id=direction, kind='diagnostic', stage='source_check',
        diagnostic_code_ref=ref(__file__), network_requests_ref=plan_ref,
        window=plan.get('window', dict(start='2026-04-30', end='2026-09-08')), data_refs=[ref(search_path), *sources],
        diagnostic_question='Can the frozen known recent source gaps be acquired without silently accepting truncation, missing schemas or unmapped member positions?',
        resources=dict(seconds=plan['max_seconds'], data_calls=plan['max_provider_calls'] + plan['already_incurred_preparation_data_calls'],
                       storage_bytes=plan['max_storage_bytes']),
        expected='Every selected raw leaf is complete and uncapped, or has an explicit unresolved reason.',
        falsifier='Permission, date, schema, page progress, cap or bounded-resource failure blocks that source projection.',
        memory_application=f"Charge all{plan['already_incurred_preparation_data_calls']} preparation operations and actual provider calls. Preserve old snapshots, all failed requests and original publication/clock boundaries. No candidate NAV."))
    lease = ledger.claim(trial, owner='trend-continuous', lease_seconds=3600)
    root = OUT / trial / lease['token']
    root.mkdir(parents=True)
    started = time.perf_counter()
    try:
        write_json(root / 'request-plan.json', plan)
        preparation_copies = []
        for number, reference in enumerate(plan.get('preparation_source_refs', []), 1):
            source = verify_ref(reference, ROOT)
            target = root / 'preparation-sources' / f'{number:03d}-{source.name}'
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            require(ref(target)['sha256'] == reference['sha256'], 'preparation copy identity changed')
            preparation_copies.append(dict(original_ref=reference, copied_ref=ref(target)))
        write_json(root / 'preparation-source-copies.json', preparation_copies)
        accounting_path = verify_ref(plan['accounting_snapshot_ref'], ROOT)
        accounting_snapshot = read_json(accounting_path)
        accounting_bundle = ledger.store.freeze_tree(accounting_path.parent)
        preparation_bytes = sum(p.stat().st_size for p in accounting_path.parent.rglob('*') if p.is_file())
        for name, reference in [('documentation', plan['docs_ref']), ('source-horizons', plan['prior_horizon_ref']),
                                ('accounting-profiles', plan['accounting_profile_ref'])]:
            write_json(root / (name + '.json'), read_json(verify_ref(reference, ROOT)))
        receipts, leaves, pending = capture(plan, root, ledger, lease['token'])
        by_endpoint = {}
        complete_status = {'complete_pagination', 'complete_uncapped_query'}
        for endpoint in plan['fields']:
            selected = [r for r in leaves if r['endpoint'] == endpoint]
            by_endpoint[endpoint] = dict(requests=sum(r['endpoint'] == endpoint for r in receipts),
                complete_leaves=sum(r['coverage'] in complete_status for r in selected),
                unresolved_leaves=[{k: v for k, v in r.items() if k in ['query_id', 'params', 'coverage', 'number']} for r in selected if r['coverage'] not in complete_status],
                unattempted_requests=sum(r['endpoint'] == endpoint for r in pending))
        finding = dict(status='raw_source_acquisition_finished_not_admitted', provider_calls=len(receipts),
            preparation_data_calls=plan['already_incurred_preparation_data_calls'], candidate_returns_computed=0,
            accounting_snapshot_bundle=accounting_bundle, accounting_snapshot_ref=plan['accounting_snapshot_ref'],
            endpoints=by_endpoint, remaining_requests=len(pending),
            receipts_ref=ref(root / 'receipts.json'), leaf_coverage_ref=ref(root / 'leaf-coverage.json'),
            boundary='Query completion describes returned current revisions; candidate source projections and old-formula overlap are not yet admitted.')
        write_json(root / 'summary.json', finding)
        bundle = ledger.store.freeze_tree(root)
        ledger.finish(lease['token'], outcome=dict(finding=finding, evidence_refs=[bundle, accounting_bundle]),
            usage=dict(seconds=time.perf_counter() - started + accounting_snapshot['seconds'] + plan.get('supplemental_preparation_seconds', 0.),
                       data_calls=len(receipts) + plan['already_incurred_preparation_data_calls'],
                       storage_bytes=preparation_bytes + sum(p.stat().st_size for p in root.rglob('*') if p.is_file())),
            reflection=dict(observed='Every request and its raw schema, date, cap, error or pagination result is preserved.',
                explanation='Source acquisition completes only the declared raw requests; unresolved inputs remain ineligible and are not zero-event or zero-return observations.',
                next_action='Use the original ingestion transforms and frozen prefix, reproduce all original target overlaps, then admit each eligible recent definition/cohort.',
                memory_application='Same678-definition retest; preserve old evidence, initial source failures, current-revision limits and all original clock/control defects.',
                failure_boundary='Incomplete source coverage cannot be labeled an executed strategy loss.'))
        write_json(OUT / 'recent-sources-latest.json', dict(root=str(root), bundle=bundle, finding=finding, plan_ref=plan_ref))
        print(json.dumps(finding), flush=True)
    except BaseException as exc:
        write_json(root / 'failure.json', dict(type=type(exc).__name__, reason=str(exc)))
        ledger.store.freeze_tree(root)
        current = ledger.status()['state']['lease']
        if current and current['token'] == lease['token']:
            ledger.fail(lease['token'], kind='data', reason=type(exc).__name__ + ': ' + str(exc))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--trial', required=True)
    parser.add_argument('--plan', required=True)
    args = parser.parse_args()
    main(args.trial, args.plan)

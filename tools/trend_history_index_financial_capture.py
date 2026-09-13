"""Capture the observed monthly-index gap and individual financial cross-checks.

The running broad capture remains immutable. This separate registered trial
reuses its pagination/error engine with stricter endpoint-specific validation.
"""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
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
import trend_history_recent_sources_capture as engine

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-final'
BASE_VALIDATE = engine.validate


def validate(frame, item, fields):
    BASE_VALIDATE(frame, item, fields)
    if frame.empty:
        return
    if item['endpoint'] == 'index_weight':
        require(frame.index_code.astype(str).eq(item['params']['index_code']).all(),
                'returned index identity differs')
        require(frame.con_code.astype(str).str.fullmatch(item.get('constituent_pattern', r'\d{6}\.(SH|SZ|BJ)')).all(),
                'unrecognized constituent identifier')
        weight = pd.to_numeric(frame.weight, errors='coerce')
        require(weight.notna().all() and weight.between(0, 100).all(), 'invalid index weight')
    elif item['endpoint'] == 'balancesheet':
        require(frame.report_type.astype(str).eq('1').all(), 'financial report type differs')


def prepare(out):
    require(not out.exists(), 'follow-up source plan already exists')
    out.mkdir(parents=True)
    started = time.perf_counter()
    shutil.copyfile(__file__, out / Path(__file__).name)
    documentation = []
    for endpoint, doc_id in [('index_weight', 96), ('balancesheet', 36)]:
        url = f'https://tushare.pro/wctapi/documents/{doc_id}.md'
        path = out / f'{endpoint}-documentation.md'
        with urllib.request.urlopen(url, timeout=30) as response:
            body = response.read()
        body.decode('utf-8')
        path.write_bytes(body)
        documentation.append(dict(endpoint=endpoint, url=url, retrieved_at=datetime.now(timezone.utc).isoformat(),
                                  source_ref=ref(path)))
    weights_ref = ref(PREP / 'extended-margin-targets-v2/query-001.parquet')
    weights = pd.read_parquet(verify_ref(weights_ref, ROOT))
    codes = sorted(weights.index_code.unique())
    require(len(codes) == 15, 'original index universe changed')
    conflict_ref = ref(PREP / 'financial-captured-conflicts-v1/debt-conflicts.parquet')
    conflicts = pd.read_parquet(verify_ref(conflict_ref, ROOT))
    stocks = sorted(conflicts.ts_code.unique())
    require(stocks == ['001236.SZ', '002961.SZ', '600927.SH', '603093.SH'], 'financial conflict scope changed')
    broad_ref = ref(PREP / 'recent-source-request-plan-v4.json')
    broad = read_json(verify_ref(broad_ref, ROOT))
    requests = []
    for code in codes:
        has_hk = weights.loc[weights.index_code.eq(code), 'con_code'].astype(str).str.fullmatch(r'\d{4,5}\.HK').any()
        for start, end in [('20260801', '20260831'), ('20260901', '20260908')]:
            requests.append(dict(endpoint='index_weight', mode='pages', page_limit=2000, max_pages=12,
                params=dict(index_code=code, start_date=start, end_date=end, limit=2000, offset=0),
                date_field='trade_date', constituent_pattern=r'(?:\d{6}\.(?:SH|SZ|BJ)|\d{4,5}\.HK)' if has_hk else r'\d{6}\.(SH|SZ|BJ)'))
    for code in stocks:
        requests.append(dict(endpoint='balancesheet', mode='pages', page_limit=2000, max_pages=5,
            params=dict(ts_code=code, period='20260630', report_type='1', limit=2000, offset=0),
            date_field='end_date', expected_period='20260630'))
    for number, item in enumerate(requests, 1):
        item.update(query_id=f'IF{number:03d}', attempt=1, parent=None)
    write_json(out / 'plan.json', dict(status='frozen_source_request_plan_not_executed',
        code_ref=ref(out / Path(__file__).name), capture_engine_ref=ref(engine.__file__),
        source_refs=[weights_ref, conflict_ref, broad_ref,
                     ref(PREP / 'index-reconstitution-source-prefix-v2/preparation.json'),
                     ref(PREP / 'financial-captured-conflicts-v1/diagnostic.json')],
        documentation=documentation, requests=requests, request_counts=dict(Counter(r['endpoint'] for r in requests)),
        fields=dict(index_weight='index_code,con_code,trade_date,weight', balancesheet=broad['fields']['balancesheet_vip']),
        window=dict(start='2026-06-30', end='2026-09-08'), max_provider_calls=200, max_seconds=1800,
        max_storage_bytes=256 * 1024**2, preparation_seconds=time.perf_counter() - started,
        preparation_data_calls=5,
        preparation_counting='One earlier official index-document search, two official-document browser opens and these two exact-document downloads. Other already-incurred SQL/formula preparations remain separately chargeable.',
        acceptance='Require exact code/date/schema, actual-offset progress and an empty continuation. Preserve repeated pages, conflicting keys, provider errors and every unresolved request. Empty current queries do not certify historical publication timing.',
        boundary='Same selected original definitions. Monthly index queries close the observed August/September gap. Single-stock financial responses cross-check bulk conflicts but never automatically choose or replace a version. No candidate returns or source admission.'))
    print(dict(plan_ref=ref(out / 'plan.json'), initial_requests=len(requests)), flush=True)


def run(trial_id, plan_path):
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    require(state['lease'] is None and trial_id not in state['trials'], 'active lease or existing trial must be inspected')
    require(not any(t.get('reflection', {}).get('pending') for t in state['trials'].values()), 'prior reflection pending')
    plan_ref = ref(plan_path)
    plan = read_json(verify_ref(plan_ref, ROOT))
    sources = [plan_ref, plan['code_ref'], plan['capture_engine_ref'], *plan['source_refs'],
               *[r['source_ref'] for r in plan['documentation']]]
    for source in sources:
        verify_ref(source, ROOT)
    require(ref(__file__)['sha256'] == plan['code_ref']['sha256'], 'registered follow-up code changed')
    mandate = ledger.mandate(state)
    history_path = OUT / (trial_id + '-' + plan_ref['sha256'][:12] + '-history.json')
    result = subprocess.run([sys.executable, '-B', '-m', 'quant_research.cli', 'storage', 'search',
        '--lane', 'trend_following', '--query', 'index financial source', '--limit', '4'], cwd=ROOT,
        capture_output=True, text=True, encoding='utf-8', check=True)
    write_json(history_path, json.loads(result.stdout))
    direction = 'trend-selected-index-financial-source-crosscheck-' + plan_ref['sha256'][:12]
    ledger.direction(dict(direction_id=direction,
        mechanism='Close actual monthly source gaps, cross-check conflicting financial keys and retry specifically evidenced transient failures',
        difference='Preparation identified July-only index snapshots, four conflicting Q2 cash keys and any explicitly referenced transient failures in the prior completed capture.',
        scope=dict(assets=mandate['constraints']['assets'], holding_sessions=1, max_gross=1., tushare_points=8000),
        data_status='backfillable', first_falsifier='Inconsistent or incomplete source stays blocked.',
        priority_reason='Complete the same selected678-definition17-cohort source scope.',
        memory_query='index financial source', memory_application='Retain every bulk conflict and historical revision/PIT limitation; no automatic version selection.',
        history_refs=[ref(history_path), *sources],
        reopening=dict(reason='Same authorized selected scope with specific source-gap evidence.',
                       evidence_refs=[mandate['requirements_ref'], *sources])))
    ledger.decide(dict(mode='focused', direction_id=direction,
        reason='Acquire observed index tails, independent per-stock responses and the exact evidenced transient retries in the frozen plan.',
        next_action='Review returned keys and source coverage before original formula admission.'))
    ledger.plan(dict(trial_id=trial_id, direction_id=direction, kind='diagnostic', stage='source_check',
        diagnostic_code_ref=ref(__file__), network_requests_ref=plan_ref, window=plan['window'],
        data_refs=[ref(history_path), *sources], diagnostic_question='Can the observed missing index months and financial conflicts be resolved with exact original source identities?',
        resources=dict(seconds=plan['max_seconds'], data_calls=plan['max_provider_calls'] + plan['preparation_data_calls'],
                       storage_bytes=plan['max_storage_bytes']),
        expected='Complete raw requests or exact unresolved evidence.',
        falsifier='Cap, identifier, schema, permission, non-progress, or conflict prevents admission.',
        memory_application='Charge the five documentation operations plus actual provider calls; preserve all previous source and formula failures. No NAV.'))
    lease = ledger.claim(trial_id, owner='trend-continuous', lease_seconds=3600)
    root = OUT / trial_id / lease['token']
    root.mkdir(parents=True)
    started = time.perf_counter()
    try:
        shutil.copyfile(__file__, root / Path(__file__).name)
        write_json(root / 'request-plan.json', plan)
        engine.validate = validate
        receipts, leaves, pending = engine.capture(plan, root, ledger, lease['token'])
        finding = dict(status='index_financial_raw_capture_finished_not_admitted', provider_calls=len(receipts),
            preparation_data_calls=plan['preparation_data_calls'], candidate_returns_computed=0,
            complete_leaves=sum(r['coverage'] in {'complete_pagination', 'complete_uncapped_query'} for r in leaves),
            unresolved_leaves=[r for r in leaves if r['coverage'] not in {'complete_pagination', 'complete_uncapped_query'}],
            remaining_requests=len(pending), receipts_ref=ref(root / 'receipts.json'),
            leaf_coverage_ref=ref(root / 'leaf-coverage.json'), plan_ref=plan_ref, boundary=plan['boundary'])
        write_json(root / 'summary.json', finding)
        preparation_bundle = ledger.store.freeze_tree(plan_path.parent)
        bundle = ledger.store.freeze_tree(root)
        byte_count = sum(p.stat().st_size for base in [root, plan_path.parent] for p in base.rglob('*') if p.is_file())
        ledger.finish(lease['token'], outcome=dict(finding=finding, evidence_refs=[bundle, preparation_bundle]),
            usage=dict(seconds=time.perf_counter() - started + plan['preparation_seconds'],
                       data_calls=len(receipts) + plan['preparation_data_calls'], storage_bytes=byte_count),
            reflection=dict(observed='All bounded returned pages and unresolved leaves are preserved.',
                explanation='Raw query completion requires later consumed-source and original-formula reconciliation.',
                next_action='Reconcile index snapshots and financial versions, then run only admitted accounts.',
                memory_application='Preserve bulk conflicts and original calendar/clock/current-revision limitations.',
                failure_boundary='Missing or conflicting evidence is not an executed strategy loss.'))
        write_json(OUT / 'index-financial-sources-latest.json', dict(root=str(root), bundle=bundle, finding=finding))
        print(json.dumps(finding), flush=True)
    except BaseException as exc:
        write_json(root / 'failure.json', dict(type=type(exc).__name__, reason=str(exc)))
        ledger.store.freeze_tree(root)
        active = ledger.status()['state']['lease']
        if active and active['token'] == lease['token']:
            ledger.fail(lease['token'], kind='data', reason=type(exc).__name__ + ': ' + str(exc))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--prepare-out')
    parser.add_argument('--trial')
    parser.add_argument('--plan')
    args = parser.parse_args()
    if args.prepare_out:
        prepare(Path(args.prepare_out))
    else:
        require(args.trial and args.plan, 'trial and frozen plan required')
        run(args.trial, Path(args.plan))

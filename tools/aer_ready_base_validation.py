"""Verify the exact Base and archived signal fields before economic selection."""
from copy import deepcopy
from pathlib import Path
import json
import subprocess
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, Snapshot, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare, variants, account_request
from quant_research.continuity.contracts import runtime_identity
from quant_research.core.experiment import canonical_hash
from quant_research.lanes.aer_correlation import complete_base_risk_returns
from quant_research.runner import execute_account

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('D:/git/quant-research')
OUT = ROOT/'artifacts/aer-ready-base-v3'
PRIOR = ROOT/'artifacts/aer-ready-base-v2'
TRIAL = 'AER-READY-BASE-27'


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    OUT.mkdir()
    inputs = ROOT/'artifacts/aer-data-readiness-v2'
    mandate = deepcopy(ledger.mandate(state))
    provider = read_json(inputs/'base-provider.json')
    provider['entrypoint'] = ref(ROOT/'src/quant_research/lanes/aer_actual.py')
    mandate['benchmarks']['deployed'] = provider
    mandate['qualification'] = {**deepcopy(provider), 'function': 'qualify'}
    ledger.revise({'mandate': mandate,
        'reason': 'Freeze the absolute-import repair after a direct source-loader regression. Preserve all previous failed charges and six provider responses; retain every nonzero Base target and scientific threshold.',
        'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    direction = 'ready-base-account-source-validation-repair'
    ledger.direction({'direction_id': direction,
        'mechanism': '已取得来源的Base通用provider入口修复与逐表验证（工程）',
        'difference': 'Repair the ImportError in attempt26 and reuse its six independent endpoint responses; no new source calls or candidate targets.',
        'scope': {'assets': mandate['constraints']['assets'], 'holding_sessions': 1,
                  'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available',
        'first_falsifier': 'Any nonzero Base target or financial ledger changes, or source permission fails.',
        'priority_reason': 'A quote-completeness census is insufficient to authorize strategy design.',
        'memory_query': 'execution',
        'memory_application': 'Reuse original accounting and source corrections; preserve unproven opening depth and historical first-publication boundaries.'})
    ledger.decide({'mode': 'focused', 'direction_id': direction,
        'reason': 'Complete source and account validation before economic design.',
        'next_action': 'Reconcile six Base accounts and record five endpoint permissions.'})
    requests = [
        ('fund_daily', 5000, 127, {'ts_code': '513500.SH', 'start_date': '20210701', 'end_date': '20260716'}, ['ts_code', 'trade_date', 'open', 'close', 'pre_close', 'vol', 'amount'], 5000),
        ('fund_daily', 5000, 127, {'ts_code': '511260.SH', 'start_date': '20210701', 'end_date': '20260716'}, ['ts_code', 'trade_date', 'open', 'close', 'pre_close', 'vol', 'amount'], 5000),
        ('fund_adj', 2000, 199, {'ts_code': '513500.SH', 'start_date': '20210701', 'end_date': '20260716'}, ['ts_code', 'trade_date', 'adj_factor'], 2000),
        ('fund_div', 400, 120, {'ts_code': '510300.SH'}, ['ts_code', 'record_date', 'ex_date', 'pay_date', 'div_cash'], 5000),
        ('trade_cal', 2000, 26, {'exchange': 'SSE', 'start_date': '20210701', 'end_date': '20260716'}, ['cal_date', 'is_open'], 5000),
        ('etf_basic', 8000, 385, {'list_status': 'L'}, ['ts_code', 'list_date', 'index_code'], 5000),
    ]
    write_json(OUT/'requests.json', {'requests': [{'endpoint': e, 'minimum_points': p,
        'documentation': f'https://tushare.pro/document/2?doc_id={doc}',
        'parameters': params, 'required_fields': fields, 'row_limit': cap}
        for e, p, doc, params, fields, cap in requests]})
    ledger.plan({'trial_id': TRIAL, 'direction_id': direction, 'kind': 'diagnostic',
        'stage': 'base_reconciliation', 'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Six Base accounts remain exactly equal except explicit zero-only target columns. Required data endpoints respond under the stated points ceiling.',
        'falsifier': 'A financial ledger or target changes; required input missing or access denied.',
        'resources': {'seconds': 600., 'data_calls': 0, 'storage_bytes': 33554432},
        'diagnostic_question': 'Are available fields, permissions, calendar and the exact actual Base sufficient to begin a price-data strategy design?',
        'memory_application': 'Daily first prints are a historical execution assumption; neither current data nor this replay certifies strict 9:30 capacity.',
        'diagnostic_code_ref': ref(Path(__file__)),
        'repair_of': 'AER-READY-BASE-26',
        'repair_reason': 'Absolute provider import fixes loading outside package context; six retrieved responses are reusable. Explicit zero-entitlement corporate-action rows are reconciled separately from common financial rows.',
        'repair_refs': [ref(PRIOR/'artifact_bundle.json')],
        'data_refs': [ref(OUT/'requests.json'), ref(ROOT/'tools/aer_data_source_probe.py'),
                      ref(inputs/'artifact_bundle.json'), ref(SOURCE/'artifacts/aer-base-accounts-v2/accounts.json')]})
    token = ledger.claim(TRIAL, owner='primary-agent-aer197', lease_seconds=900)['token']
    started = time.perf_counter()
    try:
        import shutil
        for source in (PRIOR/'provider').iterdir():
            if source.is_file():
                destination = OUT/'provider'/source.name
                destination.parent.mkdir(exist_ok=True)
                shutil.copyfile(source, destination)
                assert file_hash(destination) == file_hash(source)
        permission = read_json(OUT/'provider/receipt.json')
        assert all(r['status'] == 'received' for r in permission['requests']), 'required endpoint did not return data'
        receipt_refs = [{'endpoint': r['endpoint'], 'status': 'verified', 'points': r['minimum_points'],
                         'evidence_ref': ref(OUT/'provider'/r['file'])} for r in permission['requests']]
        old_refs = read_json(SOURCE/'artifacts/aer-base-accounts-v2/accounts.json')
        old_store = RunStore(SOURCE/'artifacts/aer-base-accounts-v2/run')
        store = RunStore(OUT/'run')
        accounts, checks = {}, []
        for end in ['2023-12-29', '2026-07-16']:
            request = {'lane': mandate['lane'], 'window': {'start': '2021-07-01', 'end': end},
                       'execution': mandate['execution'], 'constraints': mandate['constraints'],
                       'data_refs': [], 'experiment': {}, 'runtime': runtime_identity()}
            p = prepare(provider, request, ROOT)
            if end == '2026-07-16':
                full_prepared = p
            for variant, (cost, delay) in variants(mandate['execution']).items():
                key = '2021-07-01_'+end+':'+variant
                identity = account_request(request, provider, p, cost, delay)
                account_id = canonical_hash(identity)
                _, accounts[key] = execute_account(p['adapter'], store, store, account_id, identity,
                    p['targets'], p['details'], cost=cost, delay=delay, withdrawal=False)
                actual, _ = store.load_account(account_id, identity, required=True)
                old, _ = old_store.load_account(old_refs[key]['account_id'], old_refs[key]['identity'], required=True)
                assert set(actual) == set(old)
                for name in old:
                    a = actual[name].drop(columns=['item_id', 'account_id'], errors='ignore')
                    b = old[name].drop(columns=['item_id', 'account_id'], errors='ignore')
                    if name == 'frozen_targets':
                        union = sorted(set(a)-{'formation_date'} | set(b)-{'formation_date'})
                        a = a.set_index('formation_date').reindex(columns=union, fill_value=0.)
                        b = b.set_index('formation_date').reindex(columns=union, fill_value=0.)
                    if name in ['corporate_action_ledger', 'dividend_entitlements']:
                        old_codes = set(old['frozen_targets'])-{'formation_date'}
                        extra = a[~a.ts_code.isin(old_codes)]
                        assert extra.entitled_shares.eq(0).all() and extra.entitlement_cny.eq(0).all()
                        a = a[a.ts_code.isin(old_codes)].reset_index(drop=True)
                        b = b.reset_index(drop=True)
                    pd.testing.assert_frame_equal(a, b, check_exact=True)
                checks.append({'cohort': key, 'tables_equal': len(old), 'max_nav_difference_cny': 0.})
        # A full daily source field library is validated; no rank, factor,
        # candidate formula, window search or candidate return is computed.
        snapshot = full_prepared['adapter'].snapshot
        q = snapshot.table('etf_quotes').copy()
        q.trade_date = pd.to_datetime(q.trade_date)
        raw_total = q.pivot(index='trade_date', columns='ts_code', values='total_return_index')
        risk_returns = complete_base_risk_returns(snapshot, raw_total.pct_change(fill_method=None))
        risk_returns = risk_returns.reindex(index=full_prepared['sessions'], columns=p['targets'].columns)
        assert np.isfinite(risk_returns.iloc[1:].to_numpy()).all()
        risk_returns.rename_axis('trade_date').reset_index().to_parquet(OUT/'legacy-return-library.parquet', index=False)
        current_calendar = pd.read_parquet(OUT/'provider/04-trade_cal.parquet')
        actual_days = pd.DatetimeIndex(pd.to_datetime(current_calendar.loc[current_calendar.is_open.eq(1), 'cal_date'])).sort_values()
        assert actual_days.equals(full_prepared['sessions'])
        source_checks = []
        for index, code in [(0, '513500.SH'), (1, '511260.SH')]:
            current = pd.read_parquet(OUT/'provider'/f'{index:02d}-fund_daily.parquet')
            current.trade_date = pd.to_datetime(current.trade_date)
            current = current.set_index('trade_date').sort_index()
            source_checks.append({'code': code, 'returned_rows': len(current), 'fields': {
                field: int((current[field].reindex(full_prepared['sessions'])-
                    full_prepared['adapter'].quotes[field][code]).abs().gt(1e-9).sum())
                for field in ['open', 'close', 'pre_close']}})
        # An absent quote is valid only as the already documented, split-adjusted
        # last-trade valuation; it must never become an executable price.
        panel_gaps = q[q.ts_code.isin(p['targets'].columns) & q.trade_date.isin(full_prepared['sessions']) & q.raw_close.isna()]
        gap_rows = panel_gaps[['trade_date', 'ts_code', 'close', 'raw_close', 'total_return_index']]
        gap_rows.to_parquet(OUT/'signal-source-gaps.parquet', index=False)
        assert set(zip(panel_gaps.trade_date.dt.strftime('%Y-%m-%d'), panel_gaps.ts_code)) == {('2022-03-29', '513500.SH')}
        mark_path = next(snapshot.root/e['file'] for e in snapshot.manifest['entries'].values()
                         if e['file'].endswith('nontradeable_valuation_marks.json'))
        mark = next(r for r in read_json(mark_path) if r['ts_code'] == '513500.SH' and r['date'] == '2022-03-29')
        assert mark['tradable'] is False and mark['mark'] == 1.3675
        quote = full_prepared['adapter'].quotes
        assert quote['volume'].at[pd.Timestamp('2022-03-29'), '513500.SH'] == 0.
        assert quote['close'].at[pd.Timestamp('2022-03-29'), '513500.SH'] == quote['close'].at[pd.Timestamp('2022-03-28'), '513500.SH']/2
        share_events = read_json(snapshot.root/'base_share_actions.json')
        assert any(r['ts_code'] == '513500.SH' and r['effective_date'] == '2022-03-29' and float(r['ratio']) == 2 for r in share_events)
        write_json(OUT/'valuation-only-evidence.json', {'mark': mark, 'mark_ref': ref(mark_path),
            'split_ref': ref(snapshot.root/'base_share_actions.json'), 'raw_current_absence_ref': ref(OUT/'provider/00-fund_daily.parquet'),
            'rule': 'Prior observed close divided by the sourced split ratio, zero volume and no trade. No new value is imputed.'})
        write_json(OUT/'accounts.json', accounts)
        write_json(OUT/'permission-receipts.json', receipt_refs)
        result = {'status': 'data_ready',
            'base_accounts': len(checks), 'native_tables_equal': sum(c['tables_equal'] for c in checks),
            'base_parity': checks, 'calendar_sessions': len(actual_days), 'current_source_differences': source_checks,
            'endpoint_permissions': [{'endpoint': r['endpoint'], 'points': r['minimum_points'], 'status': r['status']} for r in permission['requests']],
            'source_backed_valuation_only_days': len(panel_gaps), 'candidate_design_allowed': True,
            'ready_fields': ['execution open/close/pre_close/volume', 'corporate-action adjusted daily returns', 'prior ADV20'],
            'risk_warmup': 'Eight Base-only carriers begin on 2021-07-01; 63-return covariance is unavailable before the 64th session. Candidate must equal Base until its declared input lookback is complete.',
            'candidate_returns': None, 'deployment_qualified': False,
            'next_action': 'Read exact prior mechanisms and freeze one data-qualified economic study.'}
        write_json(OUT/'result.json', result)
        bundle = CentralStore().freeze_tree(OUT)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                   'storage_bytes': sum(f.stat().st_size for f in OUT.rglob('*') if f.is_file())},
            reflection={'observed': f'Six Base accounts reconciled; {len(panel_gaps)} source-backed split/no-trade mark checked; six previous source responses reused.',
                'explanation': 'The signal-panel absence is the already sourced 2:1 split valuation at previous close, not a trade. All Base financial rows are preserved; additional corporate actions have exactly zero entitlements. The direct provider-loading fault is repaired.',
                'memory_application': 'Preserve original snapshots and prior results; source repair does not become a new economic mechanism.',
                'next_action': result['next_action']})
        write_json(ROOT/'reports/aer-ready-base-v2.json', {'result': result, 'evidence_ref': bundle})
        print(json.dumps(result, ensure_ascii=True))
    except Exception as exc:
        ledger.fail(token, kind='data', reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()

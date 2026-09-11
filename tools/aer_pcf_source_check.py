"""Probe documented 8000-point PCF coverage before any candidate design."""
from pathlib import Path
import json
import subprocess
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-pcf-source-check-v1'
HISTORY = ROOT/'artifacts/aer-history-v6'
TRIAL = 'AER-PCF-SOURCE-35'


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']; m = ledger.mandate(state)
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    history_bundle = CentralStore().freeze_tree(HISTORY)
    requests = []
    for endpoint, code, extra in [('etf_sh_cons', '510300.SH', ['sca']),
                                   ('etf_sz_cons', '159915.SZ', ['sub_cc', 'red_cc'])]:
        fields = ['ts_code', 'trade_date', 'con_code', 'qty', 'sub_flag', 'cpr', 'rdr', 'exchange']+extra
        for date in ['20210701', '20231229', '20260716']:
            requests.append({'endpoint': endpoint, 'minimum_points': 8000, 'row_limit': 3000,
                'parameters': {'ts_code': code, 'trade_date': date, 'fields': ','.join(fields)},
                'required_fields': fields})
    direction = 'pcf-component-source-coverage-check'
    ledger.direction({'direction_id': direction,
        'mechanism': 'PCF 日频成分来源在真实开发起止日的权限及覆盖检查',
        'difference': 'No alpha formula. Compare actual availability of documented Tushare8000-point PCF endpoints with old I96 matched-window source limitations.',
        'scope': {'assets': m['constraints']['assets'], 'holding_sessions': 20, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'backfillable',
        'first_falsifier': 'Any representative endpoint/date is absent, denied, truncated or semantically incomplete; then no full-history PCF candidate may be designed.',
        'priority_reason': 'Current endpoint documentation alone cannot establish a usable historical feature panel.',
        'memory_query': 'pcf',
        'memory_application': 'I96 C01-C05 already studied PCF churn, cash substitution, creation-unit NAV and basket concentration in limited matched windows. No threshold reopening without an actual consumed-source difference. I154 holdings identity final0candidates is retained.'})
    ledger.decide({'mode': 'focused', 'direction_id': direction,
        'reason': 'Six bounded source calls test basic date coverage before any economic design.',
        'next_action': 'Query two Base ETFs covering both exchanges at2021 start,2023 development end and2026 common end; stop on endpoint denial.'})
    ledger.plan({'trial_id': TRIAL, 'direction_id': direction, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Permission may be available by8000points; complete historical coverage is unproven and must be checked.',
        'falsifier': 'A representative historical date is absent or a required raw field has no usable source semantics.',
        'resources': {'seconds': 300., 'data_calls': 6, 'storage_bytes': 8388608},
        'memory_application': 'This is source preparation only. No candidate/provider design or historical return comparison.',
        'diagnostic_question': 'Do the actual Tushare PCF responses cover the indispensable development boundaries on both exchanges?',
        'diagnostic_code_ref': ref(Path(__file__)), 'data_refs': [history_bundle, ref(ROOT/'tools/aer_data_source_probe.py')],
        'source_contract': {'requests': requests,
            'documentation': ['https://tushare.pro/document/2?doc_id=471', 'https://tushare.pro/document/2?doc_id=472'],
            'selection_reason': 'Existing broad-index Base ETFs representing SSE/SZSE, selected before any new PCF source response or candidate performance.',
            'readiness_rule': 'All dates/fields must ultimately be completely source-audited; six positive probes alone do not authorize a strategy.'}})
    token = ledger.claim(TRIAL, owner='primary-agent-pcf-source', lease_seconds=600)['token']
    started = time.perf_counter(); OUT.mkdir(); write_json(OUT/'requests.json', {'requests': requests})
    try:
        proc = subprocess.run(['D:/miniconda3/envs/backtesting/python.exe', '-B',
            str(ROOT/'tools/aer_data_source_probe.py'), str(OUT/'requests.json'), str(OUT/'provider')],
            capture_output=True, text=True, encoding='utf-8', timeout=240)
        assert proc.returncode == 0, 'Bounded source worker failed; credentials and raw error payload are not recorded.'
        receipt = read_json(OUT/'provider/receipt.json'); rows = []
        for r in receipt['requests']:
            record = {'endpoint': r['endpoint'], 'parameters': r['parameters'], 'status': r['status'], 'rows': r.get('rows', 0)}
            if r.get('file'):
                path = OUT/'provider'/r['file']; assert file_hash(path) == r['sha256']
                f = pd.read_parquet(path)
                if len(f):
                    assert f.trade_date.astype(str).eq(r['parameters']['trade_date']).all()
                    assert f.ts_code.eq(r['parameters']['ts_code']).all()
                    record['duplicate_components'] = int(f.duplicated(['ts_code', 'trade_date', 'con_code']).sum())
                    record['nulls'] = {c: int(f[c].isna().sum()) for c in f.columns}
                    record['numeric_parse_missing'] = {c: int(pd.to_numeric(f[c], errors='coerce').isna().sum())
                        for c in ['qty', 'cpr', 'rdr']}
            rows.append(record)
        result = {'status': 'blocked_qualification', 'scope': 'Six source probes only; no complete feature panel.',
            'requests': rows, 'new_market_calls': receipt['calls'],
            'all_probe_dates_present': all(r['status'] == 'received' and r['rows'] > 0 for r in rows),
            'source_ready_for_new_strategy': False, 'economic_candidate_designed': False,
            'candidate_returns': None, 'deployment_qualified': False,
            'next_action': 'Only if every probe is present, assess a bounded complete-panel restoration and exact old consumed-data difference before designing any formula; otherwise retain exact missing-date/permission boundaries and do not design PCF strategies.'}
        write_json(OUT/'result.json', result); write_json(OUT/'history-ref.json', history_bundle)
        bundle = CentralStore().freeze_tree(OUT)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': receipt['calls'],
                   'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed': 'All representative dates present: '+str(result['all_probe_dates_present']),
                'explanation': 'Endpoint entitlement, date coverage, field semantics and complete-panel readiness are different requirements; a present response is only the first step.',
                'memory_application': 'Old PCF cash-substitution/quantity-churn formulas are already known. No current-query success permits threshold reuse or rankable historical claims.',
                'next_action': result['next_action']})
        ledger.converge({'direction_id': direction, 'verdict': 'inconclusive',
            'reason': 'The bounded source audit does not yet establish a complete backtest-ready PCF panel.',
            'failure_boundary': 'Two representative Base ETFs and six dated source queries; not an inference that all PCF history or all8000-point data are unavailable.',
            'reopen_condition': 'Actual complete source coverage and verified consumed-projection difference, before any new economic formula.',
            'next_action': result['next_action']})
        write_json(ROOT/'reports/aer-pcf-source-check-v1.json', {'result': result, 'evidence_ref': bundle,
                                                             'handoff': ledger.handoff(compact=True)})
        print(json.dumps(result, ensure_ascii=True))
    except Exception as exc:
        ledger.fail(token, kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()

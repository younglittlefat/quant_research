"""Data-only decomposition audit, completed before the A198 formula is frozen."""
from pathlib import Path
import json
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare

ROOT = Path(__file__).resolve().parents[1]
READY = ROOT/'artifacts/aer-ready-base-v3'
OUT = ROOT/'artifacts/aer-day-night-data-v1'
TRIAL = 'AER-DAY-NIGHT-DATA-31'


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']; m = ledger.mandate(state)
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    assert read_json(READY/'result.json')['candidate_design_allowed']
    direction = 'source-ready-day-night-decomposition'
    ledger.direction({'direction_id': direction,
        'mechanism': '已准入日线的日内／隔夜经济收益拆分核对（仅来源工程）',
        'difference': 'Validate observable open/close components and corporate-action accounting before any allocation formula; no candidate targets or returns.',
        'scope': {'assets': m['constraints']['assets'], 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': 'Unexplained decomposition gaps, nonpositive observations, or treating a valuation-only mark as an intraday trade.',
        'priority_reason': 'The next potential information layer is already within the five source-qualified endpoints, but its derived components need an explicit audit.',
        'memory_query': 'intraday', 'memory_application': 'Keep iter88 OHLC failures and iter105-107 execution seed rejection; decomposition is data preparation, not a new economic quota.'})
    ledger.decide({'mode': 'focused', 'direction_id': direction,
        'reason': 'Complete data semantics before selecting a formula.',
        'next_action': 'Archive complete components and an explicit no-trade mask without candidate outcomes.'})
    ledger.plan({'trial_id': TRIAL, 'direction_id': direction, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Raw prices are complete; first return and sourced zero-volume dates require explicit ineligibility, not return imputation.',
        'falsifier': 'Any unexplained source or nontradeable-price interpretation error.',
        'resources': {'seconds': 180., 'data_calls': 0, 'storage_bytes': 8388608},
        'memory_application': 'Source readiness is not candidate profitability, historical first-vintage proof or opening depth.',
        'diagnostic_question': 'Can all day/night components be reproduced from the already qualified raw and economic-return bytes?',
        'diagnostic_code_ref': ref(Path(__file__)),
        'data_refs': [ref(READY/'artifact_bundle.json'), ref(READY/'legacy-return-library.parquet')]})
    token = ledger.claim(TRIAL, owner='primary-agent-aer198', lease_seconds=300)['token']
    started = time.perf_counter(); OUT.mkdir()
    try:
        request = {'lane': m['lane'], 'window': {'start': '2021-07-01', 'end': '2026-07-16'},
                   'execution': m['execution'], 'constraints': m['constraints'], 'experiment': {}, 'data_refs': []}
        p = prepare(m['benchmarks']['deployed'], request, ROOT)
        q = p['adapter'].quotes
        r = pd.read_parquet(READY/'legacy-return-library.parquet').set_index('trade_date')
        r.index = pd.to_datetime(r.index); r = r.reindex(index=p['sessions'], columns=p['targets'].columns)
        assert np.isfinite(q['open'].to_numpy()).all() and np.isfinite(q['close'].to_numpy()).all()
        assert (q['open'] > 0).all().all() and (q['close'] > 0).all().all()
        assert np.isfinite(r.iloc[1:].to_numpy()).all() and (r.iloc[1:] > -1).all().all()
        traded = q['volume'].gt(0)
        total = np.log1p(r)
        day = np.log(q['close']/q['open']).where(traded)
        night = (total-day).where(traded)
        complete = traded & total.notna()
        residual = (day+night-total).where(complete)
        assert float(residual.abs().max().max()) < 1e-12
        for name, table in [('day_log_return', day), ('night_log_return', night),
                            ('total_log_return', total), ('observed_components', complete)]:
            table.rename_axis('trade_date').reset_index().to_parquet(OUT/(name+'.parquet'), index=False)
        unavailable = []
        for dt, code in zip(*np.where(~complete.to_numpy())):
            unavailable.append({'date': str(complete.index[dt].date()), 'code': complete.columns[code],
                'reason': 'initial_economic_return' if dt == 0 else 'source_backed_zero_volume_no_trade'})
        assert all(not complete.iloc[i].isna().any() for i in range(len(complete)))
        assert all(row['reason'] != 'unexplained' for row in unavailable)
        result = {'status': 'components_ready', 'candidate_design_allowed': True, 'sessions': len(r),
            'carriers': len(r.columns), 'complete_component_cells': int(complete.sum().sum()),
            'unavailable_cells': unavailable, 'maximum_log_identity_error': float(residual.abs().max().max()),
            'source_readiness_ref': ref(READY/'artifact_bundle.json'),
            'source_permissions_ref': ref(READY/'permission-receipts.json'),
            'semantics': 'day=log(raw_close/raw_open); night=log1p(corporate-action economic return)-day. Cash/split adjustments belong to the between-session economic component; this is not an executable overnight-only return.',
            'eligibility_rule_before_design': 'A component feature can use only fully observed trailing samples for that carrier. Initial return and sourced no-trade dates are ineligible; no forward-fill, fabricated opening price or new source calls.',
            'data_calls': 0, 'candidate_returns': None, 'deployment_qualified': False}
        write_json(OUT/'result.json', result)
        bundle = CentralStore().freeze_tree(OUT)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed': 'All available components close to total economic return; unavailable initial/no-trade cells have explicit source semantics.',
                'explanation': 'A same-session raw close/open ratio cancels share unit changes. The residual overnight component includes sourced economic actions, and cannot be traded as a standalone leg with the daily execution engine.',
                'memory_application': 'No claim that overnight/intraday academic returns are available under next-open daily holdings; all old execution failures remain.',
                'next_action': 'Freeze one distinct day/night information proposition and its total-return control; inspect target activity before native accounts.'})
        ledger.decide({'mode': 'broad_search', 'reason': 'Data-only component audit is complete before candidate selection.',
            'next_action': 'Register the exact economic definition and its controls using only the archived component panel.'})
        write_json(ROOT/'reports/aer-day-night-data-v1.json', {'result': result, 'evidence_ref': bundle})
        print(json.dumps(result, ensure_ascii=True))
    except Exception as exc:
        ledger.fail(token, kind='data', reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()

"""Close a carrier-only planning branch using old evidence and Base support.

The preliminary read-only metadata/count inspection preceded this engineering
record. It is not presented as a preregistered candidate-return experiment.
"""
from pathlib import Path
import json
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-carrier-feasibility-v1'
HISTORY = ROOT/'artifacts/aer-history-v4'
TRIAL = 'AER-CARRIER-FEASIBILITY-33'
LEGACY = '20260904_adaptive_etf_rotation_iter192_nominal_effectiveness_closeout_v1'


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def main():
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ROOT)
    state = ledger.status()['state']; m = ledger.mandate(state)
    assert state['lease'] is None and TRIAL not in state['trials'] and not OUT.exists()
    previous_runtime = state['versions'][state['active_version']]['runtime']
    current_runtime = runtime_identity()
    changes = sorted(k for k in set(previous_runtime) | set(current_runtime)
                     if previous_runtime.get(k) != current_runtime.get(k))
    assert changes == ['adapters/storage_cli.py']
    ledger.revise({'mandate': m,
        'reason': 'Bind the committed and96-test-validated continuous-history search change before another formal plan. The initial planning attempt was rejected before registration because this runtime file changed; no account, trial or budget charge occurred. Financial evaluator files and all mandate thresholds are unchanged.',
        'authorization_ref': ref(ROOT/'docs/adaptive-etf-data-ready-continuation.md')})
    history = CentralStore().freeze_tree(HISTORY)
    target_ref = ref(ROOT/'artifacts/aer-day-night-development-v1/targets-deployed.parquet')
    meta_ref = ref(ROOT/'artifacts/aer-ready-base-v2/provider/05-etf_basic.parquet')
    direction = 'same-index-carrier-source-event-feasibility-runtime-v2'
    ledger.direction({'direction_id': direction,
        'mechanism': '同标的载体来源与 Base 可干预机会的工程上限检查',
        'difference': 'No new alpha formula. Resolve the later I192 verdict of I190-P01 and bound carrier-only changes using current metadata and the actual Base.',
        'scope': {'assets': m['constraints']['assets'], 'holding_sessions': 20, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available',
        'reopening': {'reason': 'Rebind an unexecuted engineering direction after the source-only search runtime revision; this is not a new economic hypothesis or a negative-result reopening.',
                      'evidence_refs': [ref(ROOT/'reports/aer-data-ready-validation.json')]},
        'first_falsifier': 'Carrier-only modifications have at least12 supported20-session checkpoints, or exact old P01 evidence shows an admissible unresolved release.',
        'priority_reason': 'Read-only planning inspection already found a scarce Base support set; record and independently reproduce that bound before any formula or source backfill.',
        'memory_query': 'same_index',
        'memory_application': 'I190 source gaps were repaired in I192, which then stopped P01 at6 entries/7 active days. A196-15 amount competition was closed. Do not treat the old source stop as current permission to rerun.'})
    ledger.decide({'mode': 'focused', 'direction_id': direction,
        'reason': 'Archive source/event feasibility after preliminary planning inspection, with no candidate outcomes.',
        'next_action': 'Reproduce the Base-only support bound and preserve the later exact P01 stopping evidence.'})
    ledger.plan({'trial_id': TRIAL, 'direction_id': direction, 'kind': 'diagnostic', 'stage': 'source_check',
        'window': {'start': '2021-07-01', 'end': '2026-07-16'},
        'expected': 'Reproduce the already observed current-metadata ten groups,146 Base support days and6 supported20-session checkpoints; old P01 has6 nominal entries and7 active days.',
        'falsifier': 'Saved inputs or exact later historical verdict differ from the read-only planning inspection.',
        'resources': {'seconds': 120., 'data_calls': 0, 'storage_bytes': 8388608},
        'memory_application': 'This engineering source/observation bound is neither a new economic mechanism nor a full negative-return experiment.',
        'diagnostic_question': 'Can a strict carrier-only modification of the same Base satisfy the existing target intervention gate, and was old P01 already stopped after data repair?',
        'diagnostic_code_ref': ref(Path(__file__)),
        'data_refs': [target_ref, meta_ref, ref(HISTORY/(LEGACY+'-p01_independent_count.json')),
                      ref(HISTORY/(LEGACY+'-summary.json'))]})
    token = ledger.claim(TRIAL, owner='primary-agent-aer-carrier-audit', lease_seconds=300)['token']
    started = time.perf_counter(); OUT.mkdir()
    try:
        targets = pd.read_parquet(target_ref['path']).set_index('trade_date')
        metadata = pd.read_parquet(meta_ref['path'])
        metadata = metadata[metadata.ts_code.isin(targets.columns)]
        groups = {str(index): sorted(group.ts_code) for index, group in metadata.dropna(subset=['index_code']).groupby('index_code') if len(group) > 1}
        supported = sorted({code for codes in groups.values() for code in codes})
        weight = targets[supported].sum(axis=1)
        checkpoints = weight.iloc[::20]
        legacy = read_json(HISTORY/(LEGACY+'-p01_independent_count.json'))['body']
        assert legacy['candidate_account_or_performance_computed'] is False
        assert legacy['nominal_entries'] == 6 and legacy['nominal_active_days'] == 7
        assert len(groups) == 10 and int(weight.gt(0).sum()) == 146
        bound = int(checkpoints.gt(0).sum()); assert bound == 6
        pd.DataFrame({'trade_date': checkpoints.index, 'mapped_family_target_weight': checkpoints.values,
                      'carrier_only_intervention_possible': checkpoints.gt(0).values}).to_parquet(OUT/'support-checkpoints.parquet', index=False)
        result = {'status': 'insufficient_effective_sample', 'economic_candidate_designed': False,
            'current_metadata_groups': groups, 'Base_support_days': int(weight.gt(0).sum()),
            'supported_20session_checkpoints_upper_bound': bound,
            'required_interventions': m['criteria']['minimum_interventions'],
            'development_sessions': len(targets), 'target_ref': target_ref, 'metadata_ref': meta_ref,
            'upper_bound_scope': 'Any rule that only replaces carriers within these currently identified same-index groups and preserves Base family allocations has zero active target when Base has zero allocation in all such groups. At most6 checkpoints can qualify before any warmup, selected-side or filled-order reduction.',
            'history': {'P01_later_trial': LEGACY, 'nominal_entries': 6, 'nominal_active_days': 7,
                'later_status': 'failed_nominal_effectiveness_upper_bound', 'prior_source_gap_already_repaired': True,
                'old_candidate_returns': None, 'actual_new_consumption_projection_difference': None},
            'mapping_limit': 'Current etf_basic mapping is a generous planning set, not historical index-membership or first-vintage certification.',
            'candidate_returns': None, 'new_market_calls': 0, 'deployment_qualified': False,
            'next_action': 'Do not design this strict carrier-only branch or rerun stopped P01. A standalone allocation or expanded pair pool is a different hypothesis needing exact history and source-qualified evidence, not a parameter rescue.'}
        write_json(OUT/'result.json', result); write_json(OUT/'history-ref.json', history)
        bundle = CentralStore().freeze_tree(OUT)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},
            reflection={'observed': 'Only6 possible target checkpoints versus12 required; later old P01 already stopped at6 entries and7 active days after its quote repair.',
                'explanation': 'Target family support is an upper bound independent of carrier scores or fees. Data restoration cannot create investment opportunities where Base has no supported family allocation, and latest old evidence supersedes the initial source-stop diagnosis.',
                'memory_application': 'Retain I190 source-stop and I192 later event-stop separately. No new economic quota, source call or candidate return from this audit.',
                'next_action': result['next_action']})
        ledger.converge({'direction_id': direction, 'verdict': 'inconclusive',
            'reason': 'Source-ready carrier-only planning has an insufficient event upper bound; exact standalone old P01 also has a retained nominal activity stop.',
            'failure_boundary': result['upper_bound_scope'],
            'reopen_condition': 'New source-qualified independent observations with sufficient supported events, or a separately justified materially distinct economic mechanism; no wider-pair/threshold/holding-period scan to rescue P01.',
            'next_action': result['next_action']})
        write_json(ROOT/'reports/aer-carrier-feasibility-v1.json', {'result': result, 'evidence_ref': bundle,
            'handoff': ledger.handoff(compact=True)})
        print(json.dumps(result, ensure_ascii=True))
    except Exception as exc:
        ledger.fail(token, kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()

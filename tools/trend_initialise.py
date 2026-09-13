"""Recover the pinned Base and initialize the unique trend lane once.

Only existing evidence is read. No market API or candidate computation runs.
Legacy Parquet parts are verified against their central manifest's compound
hash before entering the new NAS object archive.
"""
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import shutil
import zipfile

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.core.knowledge import search_memory

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-continuous-v1'
RUN = '20260909_deployment_base_cohorts_v2'


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def capture_document(store, logical, destination):
    record = store.legacy_document(RUN, logical)
    if 'path' in record:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(record['path'], destination)
        assert file_hash(destination) == record['sha256']
    else:
        write_json(destination, record['body'])
    return ref(destination), record


def capture_table(store, logical, destination):
    manifest_ref, _ = capture_document(store, 'artifact_paths/'+logical,
                                      destination.with_suffix('.legacy-manifest.json'))
    manifest = read_json(manifest_ref['path'])
    assert manifest['format'] == 'parquet_dataset' and len(manifest['files']) == 1
    part = manifest['files'][0]
    relative = part['path'].replace('\\', '/')
    assert relative == 'part-00000.parquet'
    source = Path(manifest['dataset_uri'])/relative
    data = source.read_bytes()
    assert len(data) == part['byte_size']
    name = relative.encode('utf-8')
    compound = hashlib.sha256(len(name).to_bytes(4, 'big')+name+data).hexdigest()
    assert compound == manifest['sha256'], 'local part does not match authoritative NAS manifest'
    destination.write_bytes(data)
    frame = pd.read_parquet(destination)
    assert len(frame) == manifest['row_count'] and list(frame) == manifest['columns']
    return ref(destination), {'legacy_manifest': manifest_ref, 'compound_sha256': compound,
        'rows': len(frame), 'original_path': str(source)}


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    try:
        ledger.status()
    except EvidenceError as exc:
        if 'empty lane ledger' not in str(exc):
            raise
    else:
        raise RuntimeError('Lane already exists; use handoff/revise, never initialize another ledger.')
    store = CentralStore()
    out = OUT/'base-recovery'
    out.mkdir(parents=True, exist_ok=True)
    records = {}
    for name in ['base_contract', 'data_admission', 'code_identity', 'production_input_bridge',
                 'frozen_inputs', 'legacy_engine', 'repository_source']:
        suffix = '.zip' if name in ['frozen_inputs', 'legacy_engine', 'repository_source'] else '.json'
        records[name], _ = capture_document(store, 'artifact_paths/'+name, out/(name+suffix))
    with zipfile.ZipFile(records['frozen_inputs']['path']) as archive:
        for name in ['corporate_actions.json', 'trade_calendar.json', 'compatible_pool.csv']:
            (out/name).write_bytes(archive.read('inputs/'+name))
    accounts, provenance = {}, {}
    for variant, prefix in [('normal', 'continuous'), ('cost', 'continuous_stress')]:
        accounts[variant] = {}
        for name in ['daily_account', 'fills', 'positions', 'targets', 'corporate_actions']:
            dest = out/(variant+'-'+name+'.parquet')
            accounts[variant][name], provenance[variant+':'+name] = capture_table(store, prefix+'_'+name, dest)
    write_json(out/'table-provenance.json', provenance)
    pool = pd.read_csv(out/'compatible_pool.csv')
    assets = sorted(pool.ts_code.unique())
    calendar = read_json(out/'trade_calendar.json')
    sessions = [r['cal_date'] for r in calendar if int(r['is_open']) == 1 and '20200813' <= r['cal_date'] <= '20260908']
    write_json(out/'calendar.json', {'sessions': [d[:4]+'-'+d[4:6]+'-'+d[6:] for d in sorted(sessions)],
                                   'source_ref': ref(out/'trade_calendar.json')})
    published, revision = store.get('memory', 'published')
    history = {q: {'legacy': store.legacy_search(query=q, lane='trend_following', limit=8),
        'current': search_memory(published, query=q, lane='trend_following', limit=15)}
        for q in ['deployment', 'trend', 'execution', 'cash', 'risk']}
    write_json(OUT/'history/live-search.json', {'memory_revision': revision, 'queries': history,
        'observed_at': datetime.now(timezone.utc).isoformat(),
        'coverage': 'bounded lexical search, unknown older attempts stay unknown'})
    config = {'source_identity': canonical_hash(records), 'accounts': accounts,
              'events_ref': ref(out/'corporate_actions.json'), 'base_evidence': records}
    provider = {'entrypoint': ref(ROOT/'tools/trend_archived_provider.py'), 'function': 'prepare',
        'dependencies': [], 'config': config, 'strategy_id': 'trend_current_default_family_mix',
        'reference_refs': [records['base_contract'], records['code_identity'], records['production_input_bridge'],
                           ref(OUT/'deployment-current.json'), ref(out/'table-provenance.json')]}
    mandate = {'lane': 'trend_following', 'purpose': 'research', 'target': 'deployed',
        'objective': '持续寻找足以替代实际每日趋势策略的收益风险改善；先数据验收，再设计，最终需未来确认及替代评审。',
        'benchmarks': {'deployed': provider}, 'qualification': {**provider, 'function': 'qualify'},
        'constraints': {'assets': assets, 'holding_sessions': [1, 252], 'max_gross': 1., 'tushare_points': 8000,
            'data_before_design': 'Each new direction requires an already completed evidence-bound source and executable-data gate, not merely an API permission label.',
            'universe_policy': 'Initial current Base pool only; broader economically distinct tradable assets may enter only through completed pre-design data admission and a versioned mandate before candidate outcomes.'},
        'execution': {'initial_cash': 10000., 'cost_multiple': 1., 'stress_cost_multiple': 2.,
            'delay_sessions': 1, 'stress_delay_sessions': 2, 'initial_positions': {},
            'calendar_ref': ref(out/'calendar.json'),
            'description': 'Exact trend subaccount, 100-share buys, odd-lot liquidation, commission 3bps minimum CNY5, 5bps adverse slippage (stress10); T-close decision, T+1 raw-open execution. Original stateful Base; T+2 requires a fresh stateful replay, not shifted archived NAV.',
            'recovery_boundary': 'The initial archived provider recovers normal/cost paths only. Full replay and current production parity must be admitted before candidate plans.'},
        'criteria': {'min_annual_return_gap': .01, 'min_sharpe_gap': .1, 'max_volatility_increment': 0.,
            'max_drawdown_increment': 0., 'min_stress_return_gap': 0.,
            'cash_hurdle': 'candidate net return must exceed a realizable cash comparator; less-negative returns alone do not qualify',
            'switching_hurdle': 'annual improvement must also exceed twice annualized one-time switching cost',
            'es95_limit': 'candidate <= 1.05 * actual Base; no risk increase hidden by idle capital',
            'target_power': .8, 'minimum_effective_interventions': 12,
            'source_readiness': 'complete prices, dated identities, actions and declared executable information clock before strategy design',
            'qualification': 'future OOS, accounting, capacity, controls, shadow and explicit replacement review all required'},
        'statistics': {'block_sessions': 20, 'bootstrap_draws': 10000, 'min_sessions': 126,
            'max_confirmations': 2, 'alpha': .05,
            'sample_policy': 'all pre-registration history exposed; >=126 future sessions plus sufficient power; exploratory families Holm-corrected with all attempted independent mechanisms; no historical holdout relabeling'},
        'budget': {'trials': 64, 'attempts': 80, 'seconds': 86400., 'data_calls': 600, 'storage_bytes': 8589934592},
        'plan_allocation': {'engineering': 16, 'research': 48},
        'history_note': 'New shared trend stream did not previously exist. iter42 has 15 closed native definitions; legacy iter1-41, partial/unclassified plans and unknown attempt counts retained, never reset to zero. Archived current-pool Base is a retrospective counterfactual, not historical live PnL.',
        'requirements_ref': ref(ROOT/'docs/trend-continuous-requirement.md'),
        'historical_base_gate_ref': records['base_contract'],
        'authorization': '2026-09-11 user requested continuous research in worktree until replacement-quality strategy, data <=8000 and ready before design, evidence archive and cleanup. Bounded stage resources may be revised with cumulative costs and exposures retained under this continuing authorization; criteria cannot be relaxed after results.'}
    write_json(OUT/'mandate-v1.json', mandate)
    ledger.create(mandate)
    ledger.import_history({'last_round': 42, 'reason': 'Current published iter42 and live legacy search agree on older trend lineage; preserve unknown historical consumption and partial records.',
        'evidence_refs': [ref(OUT/'history/live-search.json')], 'attempts': []})
    ledger.direction({'direction_id': 'trend-source-base-admission',
        'mechanism': '真实趋势 Base 恢复及设计前数据验收（工程来源检查）',
        'difference': 'Recover actual stateful production orders and balances; do not reuse AER targets or treat old native top-four research controls as deployment Base.',
        'scope': {'assets': assets, 'holding_sessions': 1, 'max_gross': 1., 'tushare_points': 8000},
        'data_status': 'available', 'first_falsifier': 'Any archive hash or accounting discrepancy blocks Base recovery; unsupported endpoint/coverage or missing execution input blocks strategy design.',
        'priority_reason': 'User requires data ready before any candidate design and exact deployment comparison.',
        'memory_query': 'deployment',
        'memory_application': 'Preserve v1 supersession, v2 historical scope and all iter42 failures. No novel alpha or replacement claim from engineering recovery.'})
    ledger.decide({'mode': 'focused', 'direction_id': 'trend-source-base-admission',
        'reason': 'Restore and qualify data before designing candidates.',
        'next_action': 'Register source check, verify recovered accounts, then probe only <=8000-point APIs and full executable inputs.'})
    write_json(OUT/'handoff-initial.json', ledger.handoff(compact=True))
    print('Initialized the single NAS trend lane; original 10 tables recovered; no new economic direction or candidate return computed.')


if __name__ == '__main__':
    main()

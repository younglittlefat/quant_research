"""Use the existing FIRE task, native campaign, representative and delivery APIs."""
from pathlib import Path
from copy import deepcopy
import argparse
import json
import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import (reference, session_scope, prepare_session, record_validation,
    record_review)
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.execution import prepare
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6, MODELS
from quant_research.core.experiment import canonical_hash
from quant_research.runner import account_identity, run_campaign

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'artifacts/round6-fire'
REPORT = ROOT/'reports/round6-fire'
SNAPSHOTS = 'D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'
RUN = 'research-45483c7bfbbf429a84db1d2fe63ee8b1'


def ledger():
    return MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)


def representative():
    a = FIRERound6(Context(SNAPSHOTS), start='2019-01-02', end='2019-01-31')
    targets, details = a.base_targets()
    old = read_json(OUT/'base-engineering-v4/results.json')[0]['account']
    tables, _ = RunStore(OUT/'base-engineering-v4/original-policy').load_account(
        'original-policy-normal', old['identity'], required=True)
    tables['frozen_targets'], tables['formation_receipt'] = targets, details['receipt']
    ident = account_identity(a, targets, details, cost=1., delay=1, withdrawal=False)
    aid = canonical_hash(ident)
    refroot = OUT/'study-representative-v3/reference'
    if RunStore(refroot).load_account(aid, ident) is None:
        RunStore(refroot).save_account(aid, tables, ident, a.audit(tables, targets))
    rec = validate_delivery(lambda: {'adapter':a, 'targets':targets, 'details':details},
        root=OUT/'study-representative-v3/actual', reference_root=refroot,
        reference_account={'account_id':aid, 'identity':ident}, cost=1., delay=1, store=ledger().store,
        bindings={'scope':'January engineering, not candidate quota or formal historical ranking',
                  'original_policy_ref':reference(ROOT/'tools/verify_legacy_parity.py'),
                  'independent_cross_process_ref':reference(OUT/'cross-process-parity.json')})
    write_json(OUT/'study-representative-ref-v3.json', rec)
    print(json.dumps(rec))


def initialize():
    l = ledger(); s = l.status()['state']; m = deepcopy(l.mandate(s))
    if m.get('round6_native_bridge'):
        print('existing Round6 revision; continue original task')
        return
    a = FIRERound6(Context(SNAPSHOTS))
    deps = {name:reference(ROOT/'src'/Path(*name.split('.')).with_suffix('.py')) for name in (
        'quant_research.lanes.fire_complements', 'quant_research.lanes.fire_reference',
        'quant_research.lanes.stocks', 'quant_research.lanes.capital')}
    provider = {'entrypoint':reference(ROOT/'tools/research/round6-fire/candidate_provider.py'),
        'function':'prepare', 'dependencies':list(deps.values()), 'dependency_modules':deps,
        'dependency_mode':'frozen', 'strategy_id':'bank_fire_i9a3_exdiv_reentry_margin_veto',
        'config':{'snapshot_root':SNAPSHOTS, 'source_identities':a.sources},
        'reference_refs':m['benchmarks']['deployed']['reference_refs'] + [
            reference(OUT/'base-target-overlap.json'), reference(OUT/'cross-process-parity.json'),
            reference(OUT/'study-representative-ref.json')]}
    m['benchmarks']['deployed'] = provider
    m['execution']['initial_cash'] = 1_000_000.
    m['execution']['cashflow_stress'] = {'initial_reserve_cny':80_000., 'year_one_withdrawal_cny':40_000., 'annual_inflation':.02}
    m['execution']['description'] = '100万元独立空仓；原始价格、100股整手、10bps最低5元、1% ADV；形成后T+1开盘；提款8%储备/4%首年支出年增2%；原Base每日目标carry。'
    m['authorization'] = '2026-09-20用户批准Round6开发、测试及实机验证；研究本金100万元，不改生产。'
    m['round6_native_bridge'] = True
    m['requirements_ref'] = reference(REPORT/'plan.md')
    m['round6_reference_matrix_ref'] = reference(OUT/'cohorts.json')
    m['history_note'] += ' Round6保留原50k失败、时钟、曝光；本金1m；独立原生Base bridge。12身份/全周期对照建设与新5变体研究分别计数，前者存在首日期初国债容量缺口。'
    # Preflight real preparation before mutating the existing contract.
    prepared = prepare(provider, {'lane':m['lane'], 'mandate':m,'execution':m['execution'],
        'constraints':m['constraints'], 'window':m['constraints']['window']}, ROOT)
    write_json(OUT/'mandate-readiness.json', {'contract_preparation':'passed',
        'target_rows':len(prepared['targets']), 'sessions':len(prepared['sessions']),
        'representative_ref':read_json(OUT/'study-representative-ref.json'),
        'scope':'native Base investment preparation; full research/withdrawal matrix remains to execute'})
    l.revise({'mandate':m,'reason':'Authorized Round6 million-capital correction and independently verified native Base bridge; preserve original unresolved task and statistical plan.',
              'authorization_ref':reference(REPORT/'plan.md')})
    task = prepare_session(l, resume=True, run_id=RUN,
        round_scope='Round6: build current Base + ten genuine historical strategies + initial buy-hold Treasury reference across all mapped cohorts; separately execute at least5 distinct complementary-accounting variants, full2022-2025 native11roles plus trueBase matched paths,100%economic review. Reference recovery does not fill new-candidate quota. Do not close whole task while reference/source gaps remain.')
    record_validation(l, read_json(OUT/'study-representative-ref.json'))
    record_review(l, trigger='one_hour_since_evidence',
        reason='Recovered793 historical originals and136 target definitions; repaired actual Base model and passed six scenarios plus independent-process parity. Continuing already-ready economics while reference source recovery proceeds.',
        gap='Full 26-cohort historical Top10 and one-ETF full-million initial-fill capacity remain unresolved; no false complete claim.',
        alternative='Execute five distinct newly frozen accounting-complement variants using already admitted2022-2025 source; keep historical references separate and persist failures.')
    write_json(OUT/'mandate-revision.json', {'version':l.status()['state']['active_version'], 'task':task['run_id'], 'mandate':m})
    print('revised existing contract and continued', task['run_id'])


def execute():
    l = ledger(); a = FIRERound6(Context(SNAPSHOTS))
    availability = read_json(OUT/'complement-source-availability.json')
    histories = [reference(OUT/'history/initial-search.json'), reference(OUT/'history/recovered-index.json'),
                 reference(ROOT/'src/quant_research/data/research_memory.json'), reference(REPORT/'plan.md')]
    f = a.feature_frame()
    available = f[(f.formation_date>=a.start)&(f.formation_date<=a.end)]
    cards = {e.item_id:{'classification':'variant', 'parent_mechanism':'F40 complementary accounting: '+key,
        'history_refs':histories, 'source_status':'available',
        'coverage':'Original 2022-01-04 through2025-12-31 financial and native FIRE snapshots; source SHA '+canonical_hash(a.sources),
        'publication_frequency':'Annual reports; 60-session portfolio formation with original visible-date logic.',
        'effective_events':int(available.loc[available[key].notna(),'formation_date'].nunique()),
        'vintage_status':'conditional', 'question':e.hypothesis, 'decision':'proceed_historical',
        'reason':'Two actual available accounting dimensions must jointly support the retirement equity sleeve; inherited F40 mechanisms, explicitly new min-percentile conjunction portfolio, not a rerun of either old single feature.',
        'next_step':'Complete all11native roles and5trueBase paths, then review all economics; historical and current-vintage qualification remains blocked.'}
        for e,key in zip(a.specs,a.keys)}
    with session_scope(l):
        results = run_campaign(a, OUT/'new-research-v2', feasibility=cards)
    print('complete candidate comparisons',len(results))


def refresh():
    import shutil
    from quant_research.continuity.session import load_session, task_logs
    from quant_research.adapters.research_efficiency import summarize, efficiency_alerts
    l=ledger(); m=deepcopy(l.mandate(l.status()['state']))
    provider=m['benchmarks']['deployed']
    for name,old in provider['dependency_modules'].items():
        if not Path(old['path']).exists() or reference(old['path'])['sha256']!=old['sha256']:
            source=l.store.resolve(old['sha256'])
            saved=OUT/'frozen-prior-codes'/(old['sha256']+'.py')
            saved.parent.mkdir(parents=True,exist_ok=True)
            if not saved.exists():shutil.copyfile(source,saved)
        live=ROOT/'src'/Path(*name.split('.')).with_suffix('.py')
        current=reference(live)
        frozen=OUT/'frozen-provider-v3'/(current['sha256']+'-'+live.name)
        frozen.parent.mkdir(parents=True,exist_ok=True)
        if not frozen.exists():shutil.copyfile(live,frozen)
        provider['dependency_modules'][name]=reference(frozen)
    provider['dependencies']=list(provider['dependency_modules'].values())
    provider['reference_refs'].append(reference(OUT/'missing-carrier-correction.json'))
    l.revise({'mandate':m, 'reason':'Preserve first failed campaign and all old source cells; add actual absent stock carriers from the same already verified v3 stock snapshot. Formula/statistics unchanged. Pin provider modules to immutable copies.',
              'authorization_ref':reference(REPORT/'plan.md')})
    prepare_session(l,resume=True,run_id=RUN)
    record_validation(l,read_json(OUT/'study-representative-ref-v3.json'))
    body,path,_=load_session(l)
    for alert in efficiency_alerts(summarize(task_logs(body,path))):
        record_review(l,trigger=canonical_hash(alert),
            reason='Base6-scenario and cross-process parity passed;136 historical target definitions recovered; five new accounting-complement candidate definitions frozen before targets/returns. Shared efficiency error fixed without weakening gate.',
            gap='Reference Top10/full-period matrix and treasury initial-fill capacity incomplete; no economic candidate accounts executed yet.',
            alternative='Proceed with ready2022-2025 native5-candidate campaign, then finish economic review; reference source recovery independently continues.')
    print('refreshed original task and exact checkpoint keys')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['representative','initialize','execute','refresh'])
    globals()[p.parse_args().action]()

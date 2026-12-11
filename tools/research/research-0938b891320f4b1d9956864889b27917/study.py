"""FIRE67 native CNY1m comparisons and source-bound design checks."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference,session_scope,record_validation,load_session
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.runner import run_campaign

ROOT=Path(__file__).resolve().parents[3]
RUN='research-0938b891320f4b1d9956864889b27917'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
PLAN=REPORT/'plan-v3.md'
POLICY=Path(__file__).with_name('policy.py')
SOURCE_AUDIT=OUT/'source-audit-executable-v1.json'
PEER_AUDIT=OUT/'source-audit-peer-v1.json'
SNAPSHOTS=Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
spec=importlib.util.spec_from_file_location('fire67_study_policy',POLICY)
policy=importlib.util.module_from_spec(spec);spec.loader.exec_module(policy)

TITLES={
 'gap_repair':'负隔夜跳空后的日内修复能力',
 'inventory_receipts':'存货变化与客户收款增长双排序',
 'peer_coloss':'已付股相对同池股票下跌共振',
 'stress_sell_gate':'压力期开盘不可卖股票排除门',
 'loss_run':'历史最长连续负收益日簇',
}
CLASS={'gap_repair':'variant','inventory_receipts':'variant','peer_coloss':'new',
       'stress_sell_gate':'new','loss_run':'variant'}
HYPOTHESES={
 'gap_repair':'负隔夜开盘后同日日内价格修复较强的股票，能否胜同有效日无条件日内、旧隔夜下行半波动和已付率控制，改善完整财富与提款。',
 'inventory_receipts':'库存账面变化与客户销售收款同比变化的联合排序，能否胜两个单项及FIRE56-04旧净营运资本残差规则；排序不强制两项为正。',
 'peer_coloss':'与同池其他股票共同下跌的历史损失负担较小，能否胜自身负半波动、总波动和已付率，并改善组合风险与提款。',
 'stress_sell_gate':'排除历史60个压力会话中有不可卖日的股票后，能否胜相同已付率平手规则及全240日可卖率高排序。',
 'loss_run':'历史连续负日收益最长簇较短，能否胜同有效日负收益频率、负半波动与已付率，改善提款风险。',
}
FORMULAS={
 'gap_repair':'mean(log(close/open) on gap=log(open/prior close)<0) for >=8 such gaps, >=45 same valid pairs of last60; controls unconditional intraday mean, negative-gap RMS, paid yield',
 'inventory_receipts':'min(pct_rank((prior_inventory-current_inventory)/prior_assets),pct_rank((current-prior sales receipts)/prior sales receipts)) on same visible annual source; controls each component and FIRE56-04 direct working-capital release residual on identical pool',
 'peer_coloss':'-mean(max(-own daily log return,0)*median(max(-other-stock daily log returns,0))) on last240 shared per-stock valid dates; >=20 leave-one-out peers/day, >=180 own days; controls own negative RMS, daily vol and paid yield',
 'stress_sell_gate':'Past240 valid market-pool median returns sorted by (return,date), lowest exact60 stress sessions; native-open executable requires 100-share lot under 1% ADV; candidate paid-yield rank only among stocks executable all60; control pure paid-yield, parent full240 executable-rate high then paid-yield, extra stress executable-rate low then paid-yield, reverse paid-yield low within gate',
 'loss_run':'-max consecutive negative raw close/previous-close log return days over last240; invalid quote, suspension or action-ex day breaks run; controls negative day frequency, negative RMS and paid yield',
}
JOBS=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),
      ('reverse','reverse',1.,1,False)]
for role in ('candidate','control','parent','extra'):
    if role in ('parent','extra'):JOBS.append((role,role,1.,1,False))
    JOBS.extend([(role+'_cost',role,2.,1,False),
                 (role+'_delay',role,1.,2,False),
                 (role+'_withdrawal',role,1.,1,True),
                 (role+'_withdrawal_cost',role,2.,1,True)])
assert len(JOBS)==21

def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)

def designs():
    result=[]
    for i,key in enumerate(policy.KEYS,1):
        result.append(Experiment(
            item_id=f'FIRE67-{i:02}',lane='bank_fire_cashflow',round_number=67,
            mechanism=TITLES[key],hypothesis=HYPOTHESES[key],
            falsifier='来源/执行不合法或同池强控未见相称净财富、实付、提款与风险增量，则当前冻结实现不支持晋级；真实Base和原科学门另判。',
            formula=FORMULAS[key]+'; exact executable policy.py and frozen plan-v3.md',
            formula_key='bank_fire_cashflow:fire67:'+key+':v1',
            sources=('SHA-verified current-vendor annual and native settled cash/share actions',
                     'native raw open/close/volume/limit/ADV formation prices',
                     'two native government bond quotes/action entitlements',
                     'deployed daily FIRE Base'),
            timing='T formation close visible 23:59 Asia/Shanghai, next session 09:30 native open execution; past actual pay strict prior to formation, current vendor revision is not certified first-publication PIT.',
            universe='Admitted liquid mainboard positive-paid stock pool; native 511010/511260; exact per-key common pool, board lot, source windows and controls in frozen plan',
            comparison='2022-01-04 through 2025-12-31, 969 sessions, CNY1m empty start; candidate/control/parent/extra/reverse and true daily Base, normal/double-cost/T+2/withdrawal/double-cost withdrawal',
            historical_delta=CLASS[key]+'; exact related source originals and matched controls in frozen plan; exposed descriptive cohort only',
            holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.))
    return result

def adapter():
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6))
    events=policy.actions(a.market);frame=policy.source_frame(a,events)
    pool_cache={};target_cache={};states={}
    def targets(key,direction):
        token=(key,direction)
        if token not in target_cache:
            t,d,s=policy.targets(a,key,direction,frame,events,pool_cache)
            target_cache[token]=(t,d);states[f'{key}:{direction}']=s
        return target_cache[token]
    a.targets=targets;a.keys=list(policy.KEYS);a.specs=designs();a.account_jobs=JOBS
    a.target_directions={'candidate':1,'control':0,'parent':2,'extra':3,'reverse':-1}
    a.source_frame=frame;a.state_receipts=states
    a.research_policy={'study_ref':reference(Path(__file__)),'policy_ref':reference(POLICY),
        'plan_ref':reference(PLAN),'models':{k:(TITLES[k],CLASS[k]) for k in policy.KEYS},
        'scope':'FIRE67 frozen million-CNY formation60 exposed descriptive cohort'}
    return a

def freeze():
    audit=read_json(SOURCE_AUDIT)
    peer=read_json(PEER_AUDIT)
    assert audit['schema']=='fire67_executable_source_audit_v1'
    assert not audit['returns_observed'] and not audit['targets_generated']
    assert audit['policy_sha256']==hashlib.sha256(POLICY.read_bytes()).hexdigest()
    assert audit['formations']==17 and all(v['min_industry_capacity']>=10 for v in audit['by_key'].values())
    assert peer['policy_sha256']==audit['policy_sha256'] and len(peer['rows'])==17
    assert all(r['minimum_other_valid_peers_on_scored_stock_days']>=20 and
               r['inventory_receipts_prior_cash_fiscal_one_year_before'] for r in peer['rows'])
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==67 and task['round_scope']
    assert task['reference_inheritance']['status']=='inherited'
    assert PLAN.exists()
    RunStore(OUT).freeze('designs-v1.json',{'experiments':[e.to_dict() for e in designs()],
        'study_ref':reference(Path(__file__)),'policy_ref':reference(POLICY),
        'plan_ref':reference(PLAN),'source_audit_ref':reference(SOURCE_AUDIT),
        'peer_audit_ref':reference(PEER_AUDIT),
        'returns_observed':False,'targets_generated':False})
    print('FIRE67 source, formulas, controls and actual code frozen before targets/returns',flush=True)

def prepare():
    assert (OUT/'designs-v1.json').exists()
    l=ledger();a=adapter();mandate=l.mandate(l.status()['state']);proof={}
    for e,key in zip(a.specs,a.keys):
        pairs={role:a.targets(key,direction) for role,direction in a.target_directions.items()}
        checks={role:a.preflight(*v) for role,v in pairs.items()}
        impl={role:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for role,v in pairs.items()}
        wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
              for role,(t,_) in pairs.items()}
        diff={role:int(wide['candidate'].sub(wide[role],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
              for role in ('control','parent','extra','reverse')}
        # Economic state differences, not only target-file or code differences.
        states={role:a.state_receipts[f'{key}:{direction}']
                for role,direction in a.target_directions.items()}
        proof[e.item_id]={'preflight':checks,'implementation':impl,
                          'target_interventions':diff,'formation_states':states,
                          'returns_observed':False}
        print(e.item_id,'target checks',diff,flush=True)
    RunStore(OUT).freeze('target-preflight-v1.json',proof)
    cards={e.item_id:{'classification':CLASS[key],'parent_mechanism':TITLES[key],
        'history_refs':[reference(PLAN)],'source_status':'available',
        'coverage':'969 sessions / 17 formations; exact source-common pools in audit',
        'publication_frequency':'annual statements, actual historical payments or native daily/session price',
        'effective_events':proof[e.item_id]['target_interventions']['control'],
        'effective_event_unit':'formation target difference vs matched control, not source event, fill or power',
        'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
        'reason':'frozen before account returns; historical window exposed',
        'next_step':'native comparison and immediate first-candidate economic review'}
        for e,key in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility-v1.json',cards)
    print('FIRE67 five-role target and implementation preflight complete; no account returns',flush=True)

def representative():
    l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31')
    t,d=a.base_targets();refroot=PRIOR/'study-representative-v3/reference'
    mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',
            reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},
            cost=1.,delay=1,store=l.store,
            bindings={'source_identities':a.sources,'scope':'FIRE67 million Base January2019 representative',
                      'reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative.json',rec)
    print('FIRE67 representative validation passed',flush=True)

def execute(limit):
    assert (OUT/'target-preflight-v1.json').exists() and (OUT/'feasibility-v1.json').exists()
    l=ledger();a=adapter()
    with session_scope(l):
        result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility-v1.json'),limit=limit)
    print('FIRE67 completed comparisons',len(result),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['freeze','prepare','representative','execute'])
    parser.add_argument('--limit',type=int)
    args=parser.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()

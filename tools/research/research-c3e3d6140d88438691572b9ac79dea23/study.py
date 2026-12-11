"""FIRE66 native CNY1m comparisons and source-bound design checks."""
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
RUN='research-c3e3d6140d88438691572b9ac79dea23'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
PLAN=REPORT/'plan-v3.md'
POLICY=Path(__file__).with_name('policy.py')
SOURCE_AUDIT=OUT/'source-audit-executable-v1.json'
SNAPSHOTS=Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
spec=importlib.util.spec_from_file_location('fire66_study_policy',POLICY)
policy=importlib.util.module_from_spec(spec);spec.loader.exec_module(policy)

TITLES={
 'season_due_budget':'同季历史现金相对三月提款缺口的股票预算切换',
 'paid_phase':'发行人已实付相位相对完整年度常态间隔',
 'ex_price_recovery':'已实付除权后的历史二十会话资本价修复',
 'bond_coloss':'固定股票篮子与双国债的共同下跌分债',
 'overnight_downside':'非行动作历史隔夜开盘下跳风险选股',
}
CLASS={'season_due_budget':'variant','paid_phase':'variant','ex_price_recovery':'new',
       'bond_coloss':'new','overnight_downside':'variant'}
HYPOTHESES={
 'season_due_budget':'同股名单下，历史同季毛现金低于原生未来三月提款时把股票50%降至40%并把差额分配双债，能否比40/50静态端点改善提款财富和卖本。',
 'paid_phase':'过去三完整年已付款个人节律的当前相位，能否比最近付款、最长无款与历史实付率更好支持下一期税后到账和财富。',
 'ex_price_recovery':'历史现金除权后20会话纯资本价修复，能否胜同事件除权前20会话、当前20会话动量和历史已付现金率。',
 'bond_coloss':'同十股下以24个五会话段股债共同下跌选择国债40/10，能否胜两静态端点和债自身下跌分债。',
 'overnight_downside':'原生开盘执行账户中，非行动作隔夜下跳半波动较低的股票，能否胜同窗日内下行、全日波动和已付率控制并减少提款卖本。',
}
FORMULAS={
 'season_due_budget':'Q=CNY1m*sum(.05*three-full-year historical 90d-season paid ratio); W=next90d actual first-session monthly dues; Q<W => stocks40,bonds42/18 else stocks50,bonds35/15; same-name static50/static40/static45/reverse',
 'paid_phase':'-abs((formation-latest settled pay day)/median(positive inter-payment days in three complete years)-1); same-day pay collapsed; controls recent pay, full-year endpoint max no-pay, paid yield',
 'ex_price_recovery':'median(log(P_ex+20/P_ex)) of >=2 clean historical same-ex merged episodes; controls identical episode pre20 log(P_ex-1/P_ex-21), current adjusted20, paid yield',
 'bond_coloss':'For same-stock 24 five-session returns, choose bond with lower mean(max(-stock,0)*max(-bond,0)); 40/10 vs 10/40 static and own-loss allocation',
 'overnight_downside':'Over last60 native sessions including formation, >=45 same valid quote pairs, rank -sqrt(mean(min(log(open_t/close_t-1),0)^2)); controls intraday down semideviation, ddof1 close-close volatility, paid yield',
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
            item_id=f'FIRE66-{i:02}',lane='bank_fire_cashflow',round_number=66,
            mechanism=TITLES[key],hypothesis=HYPOTHESES[key],
            falsifier='来源/执行不合法或同池强控未见相称净财富、实付、提款与风险增量，则当前冻结实现不支持晋级；真实Base和原科学门另判。',
            formula=FORMULAS[key]+'; exact executable policy.py and plan-v3.md',
            formula_key='bank_fire_cashflow:fire66:'+key+':v1',
            sources=('SHA-verified current-vendor annual and native settled cash/share actions',
                     'native raw open/close/volume and adjusted formation prices',
                     'two native government bond quotes/action entitlements',
                     'deployed daily FIRE Base'),
            timing='T formation close visible 23:59 Asia/Shanghai, next session 09:30 native open execution; past actual pay strict prior to formation, current vendor revision is not certified first-publication PIT.',
            universe='Admitted liquid mainboard positive-paid stock pool; native 511010/511260; exact per-key common pool, board lot, source windows and warmup in frozen plan',
            comparison='2022-01-04 through 2025-12-31, 969 sessions, CNY1m empty start; candidate/control/parent/extra/reverse and true daily Base, normal/double-cost/T+2/withdrawal/double-cost withdrawal',
            historical_delta=CLASS[key]+'; exact related source originals and matched controls in frozen plan; exposed descriptive cohort only',
            holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.))
    return result

def adapter():
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6))
    events=policy.actions(a.market);frame=policy.source_frame(a,events)
    adjusted,sampled=policy.adjusted_prices(a)
    pool_cache={};target_cache={};states={}
    def targets(key,direction):
        token=(key,direction)
        if token not in target_cache:
            t,d,s=policy.targets(a,key,direction,frame,adjusted,sampled,events,pool_cache)
            target_cache[token]=(t,d);states[f'{key}:{direction}']=s
        return target_cache[token]
    a.targets=targets;a.keys=list(policy.KEYS);a.specs=designs();a.account_jobs=JOBS
    a.target_directions={'candidate':1,'control':0,'parent':2,'extra':3,'reverse':-1}
    a.source_frame=frame;a.state_receipts=states
    a.research_policy={'study_ref':reference(Path(__file__)),'policy_ref':reference(POLICY),
        'plan_ref':reference(PLAN),'models':{k:(TITLES[k],CLASS[k]) for k in policy.KEYS},
        'scope':'FIRE66 frozen million-CNY formation60 exposed descriptive cohort'}
    return a

def freeze():
    audit=read_json(SOURCE_AUDIT)
    assert audit['schema']=='fire66_executable_source_audit_v1'
    assert not audit['returns_observed'] and not audit['targets_generated']
    assert audit['policy_sha256']==hashlib.sha256(POLICY.read_bytes()).hexdigest()
    assert audit['formations']==17 and all(v['min_industry_capacity']>=10 for v in audit['by_key'].values())
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==66 and task['round_scope']
    assert task['reference_inheritance']['status']=='inherited'
    assert PLAN.exists()
    RunStore(OUT).freeze('designs-v1.json',{'experiments':[e.to_dict() for e in designs()],
        'study_ref':reference(Path(__file__)),'policy_ref':reference(POLICY),
        'plan_ref':reference(PLAN),'source_audit_ref':reference(SOURCE_AUDIT),
        'returns_observed':False,'targets_generated':False})
    print('FIRE66 source, formulas, controls and actual code frozen before targets/returns',flush=True)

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
    print('FIRE66 five-role target and implementation preflight complete; no account returns',flush=True)

def representative():
    l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31')
    t,d=a.base_targets();refroot=PRIOR/'study-representative-v3/reference'
    mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',
            reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},
            cost=1.,delay=1,store=l.store,
            bindings={'source_identities':a.sources,'scope':'FIRE66 million Base January2019 representative',
                      'reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative.json',rec)
    print('FIRE66 representative validation passed',flush=True)

def execute(limit):
    assert (OUT/'target-preflight-v1.json').exists() and (OUT/'feasibility-v1.json').exists()
    l=ledger();a=adapter()
    with session_scope(l):
        result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility-v1.json'),limit=limit)
    print('FIRE66 completed comparisons',len(result),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['freeze','prepare','representative','execute'])
    parser.add_argument('--limit',type=int)
    args=parser.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()

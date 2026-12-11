"""FIRE68 native CNY1m comparisons and source-bound design checks."""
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
RUN='research-c5ede6d6e26342ce89d883fe4368189f'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
PLAN=REPORT/'plan-v4.md'
POLICY=Path(__file__).with_name('policy.py')
SOURCE_AUDIT=OUT/'source-audit-draft-v5.json'
POOL_AUDIT=OUT/'policy-source-check-v2.json'
FINANCE_AUDIT=OUT/'financial-residual-check-v1.json'
SNAPSHOTS=Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
spec=importlib.util.spec_from_file_location('fire68_study_policy',POLICY)
policy=importlib.util.module_from_spec(spec);spec.loader.exec_module(policy)

TITLES={
 'gross_entitlement_drawdown':'毛总回报权利回撤与同季现金联合',
 'cfo_margin_change':'经营现金转化率跨年变化',
 'due_phase_budget':'历史实付日期相位的提款预算',
 'two_year_fcf_floor':'两年现金自筹弱年排序',
 'monthly_bond_gap':'月首国债开盘负跳空分债',
}
CLASS={'gross_entitlement_drawdown':'variant','cfo_margin_change':'variant',
       'due_phase_budget':'new','two_year_fcf_floor':'variant','monthly_bond_gap':'new'}
HYPOTHESES={
 'gross_entitlement_drawdown':'F65同25点格的已发生毛现金和送转权利回撤，能否比原纯价格回撤与同季实付联合更好保存提款财富，同时胜毛总回报回撤单项与同季现金单项？',
 'cfo_margin_change':'相邻两年CFO/营业收入改善能否胜当前CFO/收入、客户收款/收入变化和F64-02实收减应收扩张残差控制？',
 'due_phase_budget':'历史实付周年映射到未来月首开盘之前的现金代理，能否比固定40%、固定50%及F66全90日金额预算更好保存真实提款财富与现金桥？',
 'two_year_fcf_floor':'相邻两年CFO减长期资产购建现金支付除当年资产的较弱年度，能否胜当前值、两年均值及上年值的同池残差排名？',
 'monthly_bond_gap':'历史真实月首开盘负跳空RMS较小债券超配，能否胜两固定债端点及同240会话全交易日同公式控制并减轻真实补储备卖出损失？',
}
FORMULAS={
 'gross_entitlement_drawdown':'Daily old-share gross entitlement factor=((1+ex share ratio)*close+ex cash per old share)/prior close, compound to F65 same 25-point five-session grid; rank min(pct_rank(gross max drawdown),pct_rank(three-year historical seasonal settled cash)). Same-pool controls original split-only price joint, gross drawdown alone, cash alone; same F65 cash_mean tie except gross-only.',
 'cfo_margin_change':'Raw CFO_t/revenue_t - CFO_prior/revenue_prior; same-pool raw controls current CFO/revenue, delta(customer receipts/revenue), F64 receipts delta minus positive AR expansion over prior assets. All four raw formulas individually pass through existing stocks.residual_score before choosing.',
 'due_phase_budget':'F65 joint ranking on F66 CNY39000 lot common pool; each historical positive settled event amount/3 projected to next anniversary then usable at first actual trading open strictly after anniversary; cumulative gross proxy versus next at most three actual first-month-session withdrawals; any prefix short gives 40% stock else 50%, zero due gives common 50%; controls fixed 40/50 and F66 90d Q/W.',
 'two_year_fcf_floor':'min((CFO_t-long-term-asset cash purchase_t)/assets_t,(CFO_prior-long-term-asset cash purchase_prior)/assets_prior) on exactly adjacent annual visible reports, both purchases>=0 and assets>0; controls current, two-year mean, prior; each raw formula residualized on identical pool before choosing.',
 'monthly_bond_gap':'On true first trading session of each month in last240 sessions, common-valid two-bond RMS of negative log(open/prior actual close); lower RMS bond 40%, other10%, same stocks and 50% budget; controls two fixed endpoints and all-session same-formula RMS. Native fund band/volume/ADV separately governs executable orders.',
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
            item_id=f'FIRE68-{i:02}',lane='bank_fire_cashflow',round_number=68,
            mechanism=TITLES[key],hypothesis=HYPOTHESES[key],
            falsifier='来源/执行不合法或同池强控未见相称净财富、实付、提款与风险增量，则当前冻结实现不支持晋级；真实Base和原科学门另判。',
            formula=FORMULAS[key]+'; exact executable policy.py and frozen plan-v4.md',
            formula_key='bank_fire_cashflow:fire68:'+key+':v1',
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
        'scope':'FIRE68 frozen million-CNY formation60 exposed descriptive cohort'}
    return a

def freeze():
    audit=read_json(SOURCE_AUDIT)
    pools=read_json(POOL_AUDIT)
    finance=read_json(FINANCE_AUDIT)
    assert audit['schema']=='fire68_pretarget_source_audit_draft_v5'
    assert not audit['returns_observed'] and not audit['targets_generated']
    assert audit['formations']==17 and len(audit['rows'])==17
    assert pools['schema']=='fire68_policy_pretarget_source_check_v2'
    assert pools['formations']==17 and not pools['target_generation_called'] and not pools['returns_observed']
    assert all(v['industry_capacity_two']>=10 for row in pools['rows'] for v in row['keys'].values())
    assert finance['schema']=='fire68_financial_residual_source_check_v1'
    assert finance['policy_sha256']==hashlib.sha256(POLICY.read_bytes()).hexdigest()
    assert finance['formations']==17 and not finance['targets_generated'] and not finance['returns_observed']
    assert all(row[k]['industry_capacity_two']>=10 for row in finance['rows']
               for k in (policy.KEYS[1],policy.KEYS[3]))
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==68 and task['round_scope']
    assert task['reference_inheritance']['status']=='inherited'
    assert PLAN.exists()
    RunStore(OUT).freeze('designs-v1.json',{'experiments':[e.to_dict() for e in designs()],
        'study_ref':reference(Path(__file__)),'policy_ref':reference(POLICY),
        'plan_ref':reference(PLAN),'source_audit_ref':reference(SOURCE_AUDIT),
        'pool_audit_ref':reference(POOL_AUDIT),'finance_audit_ref':reference(FINANCE_AUDIT),
        'returns_observed':False,'targets_generated':False})
    print('FIRE68 source, formulas, controls and actual code frozen before targets/returns',flush=True)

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
    print('FIRE68 five-role target and implementation preflight complete; no account returns',flush=True)

def representative():
    l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31')
    t,d=a.base_targets();refroot=PRIOR/'study-representative-v3/reference'
    mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',
            reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},
            cost=1.,delay=1,store=l.store,
            bindings={'source_identities':a.sources,'scope':'FIRE68 million Base January2019 representative',
                      'reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative.json',rec)
    print('FIRE68 representative validation passed',flush=True)

def execute(limit):
    assert (OUT/'target-preflight-v1.json').exists() and (OUT/'feasibility-v1.json').exists()
    l=ledger();a=adapter()
    with session_scope(l):
        result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility-v1.json'),limit=limit)
    print('FIRE68 completed comparisons',len(result),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['freeze','prepare','representative','execute'])
    parser.add_argument('--limit',type=int)
    args=parser.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()

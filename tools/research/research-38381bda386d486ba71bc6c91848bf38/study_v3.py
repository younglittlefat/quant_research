"""FIRE65 version-3 native comparisons after target-only integer-age tie diagnosis."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json

import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, session_scope, record_validation, load_session
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.runner import run_campaign

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-38381bda386d486ba71bc6c91848bf38'
OUT = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
PLAN = REPORT / 'plan-v3.md'
POLICY_PATH = Path(__file__).with_name('policy_v3.py')
SOURCE_AUDIT = OUT / 'source-audit-executable-v5.json'
SNAPSHOTS = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR = Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
spec = importlib.util.spec_from_file_location('fire65_policy', POLICY_PATH)
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)

TITLES = {
    'season_capital': '历史同季到账与纯价格资本持续性的共同筛选',
    'annual_cash_floor': '连续三个正支付自然年的最弱年度现金率',
    'net_liquidity_change': '货币资金扣列示近端义务的年度净变化',
    'underwater_age': '已处于水下股票的五会话网格当前状态持续性',
    'quarter_complement': '十发行人历史季度支付时序互补',
}
CLASS = {'season_capital': 'variant', 'annual_cash_floor': 'variant',
         'net_liquidity_change': 'new', 'underwater_age': 'new',
         'quarter_complement': 'new'}
HYPOTHESES = {
    'season_capital': '历史同季支付与低纯价格回撤共同筛选，能否在FIRE63季节父策略及同池价格控制之上改善真实提款财富、税后现金与风险。',
    'annual_cash_floor': '三个完整且均有正支付的自然年中最弱一年的实际现金率，能否比同窗均值更支持退休提款。',
    'net_liquidity_change': '已列账面现金增长扣近端义务增长，能否比现金变化或FIRE58当前静态比值更好解释提款资金韧性。',
    'underwater_age': '在形成日已低于观察窗口峰值的股票中，当前价格水下状态在25点五会话网格持续较短，能否较同窗深度、动量和波动控制减少提款时卖亏。',
    'quarter_complement': '十个不同发行人的历史支付季度槽位互补，能否比同池全年现金金额或逐股季度种类排序改善实际到账时序和提款账户。',
}
FORMULAS = {
    'season_capital': 'min(percentile(three-year 90-day-season paid cash/current price), percentile(-max 25-grid split-only price drawdown)); parent/controls in plan',
    'annual_cash_floor': 'min(three complete positive-payment calendar-year paid cash)/current share price; same-window mean and 365d controls',
    'net_liquidity_change': '[(money_cap_t-money_cap_t-1)-(st_borr+non_cur_liab_due_1y)_t+(st_borr+non_cur_liab_due_1y)_t-1]/prior_total_assets',
    'underwater_age': 'Among grid_age>0 names only, -count of consecutive terminal below-running-peak samples in 25 adjusted-price points, tie by shallower current depth then code; same-window depth/momentum/vol controls',
    'quarter_complement': 'Q1,Q4,Q3,Q2 distinct issuer rare-quarter slots under industry cap2, then top six three-year average paid cash/current price; same-window matched controls',
}
JOBS = [('candidate','candidate',1.,1,False),('control','control',1.,1,False),
        ('reverse','reverse',1.,1,False)]
for role in ('candidate','control','parent','extra'):
    if role in ('parent','extra'):
        JOBS.append((role,role,1.,1,False))
    JOBS.extend([(role+'_cost',role,2.,1,False),
                 (role+'_delay',role,1.,2,False),
                 (role+'_withdrawal',role,1.,1,True),
                 (role+'_withdrawal_cost',role,2.,1,True)])
assert len(JOBS) == 21

def ledger():
    return MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)

def designs():
    result = []
    for i,key in enumerate(policy.KEYS,1):
        result.append(Experiment(
            item_id=f'FIRE65-{i:02}', lane='bank_fire_cashflow', round_number=65,
            mechanism=TITLES[key], hypothesis=HYPOTHESES[key],
            falsifier='若来源/成交不合格，或同池强控未见相称提款净财富、税后实际现金与风险增量，本定义削弱或关闭；真实Base与科学资格另判。',
            formula=FORMULAS[key]+'; exact executable policy_v3.py and frozen plan-v3.md',
            formula_key='bank_fire_cashflow:fire65:'+key+':'+('v3' if key=='underwater_age' else 'v1'),
            sources=('SHA-verified current vendor vintage annual reports with publication cutoff',
                     'native settled cash and share corporate actions with ex-date and payment date',
                     'stock raw/adjusted formation closes and native government-bond execution',
                     'deployed daily FIRE Base'),
            timing='Formation-day observed close at 23:59 Asia/Shanghai; execution next session 09:30; reports available by formation, prior fiscal before; paid cash pay_date<formation. Current vendor revision is not first-publication PIT.',
            universe='Liquid admitted mainboard paid-cash source; nonfinancial paired annual reports for net liquidity; 511010/511260 fixed 35/15',
            comparison='2022-01-04 through 2025-12-31, 969 sessions, CNY1m empty start; candidate/control/parent/extra/reverse and true Base, normal/double-cost/T+2/withdrawal/double-cost withdrawal',
            historical_delta=CLASS[key]+'; exact parent and matched controls in frozen plan; exposed descriptive cohort only',
            holding_sessions=60, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.))
    return result

def adapter():
    a = FIRERound6(Context(SNAPSHOTS, initial_cash=1e6))
    events = policy.actions(a.market)
    frame = policy.source_frame(a,events)
    adjusted, sampled_days = policy.adjusted_prices(a)
    pool_cache = {}; target_cache = {}; states = {}
    def targets(key,direction):
        token = (key,direction)
        if token not in target_cache:
            t,d,s = policy.targets(a,key,direction,frame,adjusted,sampled_days,events,pool_cache)
            target_cache[token] = (t,d)
            states[f'{key}:{direction}'] = s
        return target_cache[token]
    a.targets = targets
    a.keys = list(policy.KEYS)
    a.specs = designs()
    a.account_jobs = JOBS
    a.target_directions = {'candidate':1,'control':0,'parent':2,'extra':3,'reverse':-1}
    a.source_frame = frame
    a.state_receipts = states
    a.research_policy = {'study_ref':reference(Path(__file__)),
                         'policy_ref':reference(POLICY_PATH),
                         'plan_ref':reference(PLAN),
                         'models':{k:(TITLES[k],CLASS[k]) for k in policy.KEYS},
                         'scope':'FIRE65 frozen CNY1m formation60 exposed descriptive cohort'}
    return a

def freeze():
    audit = read_json(SOURCE_AUDIT)
    assert audit['schema']=='fire65_executable_source_audit_v5'
    assert not audit['returns_observed'] and not audit['targets_generated']
    assert audit['policy_ref']['sha256']==hashlib.sha256(POLICY_PATH.read_bytes()).hexdigest()
    assert audit['formations']==17 and all(v['min_industry_capacity']>=10 for v in audit['by_key'].values())
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==65 and task['round_scope']
    assert task['reference_inheritance']['status']=='inherited'
    assert PLAN.exists()
    RunStore(OUT).freeze('designs-v3.json',{'experiments':[e.to_dict() for e in designs()],
        'study_ref':reference(Path(__file__)),'policy_ref':reference(POLICY_PATH),
        'plan_ref':reference(PLAN),'source_audit_ref':reference(SOURCE_AUDIT),
        'returns_observed':False,'v3_targets_generated':False,
        'prior_v1_target_ref':reference(OUT/'target-preflight.json'),
        'prior_v2_target_ref':reference(OUT/'target-preflight-v2.json'),
        'target_diagnostic_ref':reference(OUT/'target-only-diagnostics-v1.json'),
        'redesign_trigger':'FIRE65-04 v1 candidate-depth target difference 0/17; v2 candidate selected 150/150 active age-tied names. No candidate account return before v3.'})
    print('FIRE65 source, formulas and controls frozen before target selection or account returns',flush=True)

def prepare():
    assert (OUT/'designs-v3.json').exists()
    l=ledger();a=adapter();mandate=l.mandate(l.status()['state']);proof={}
    for e,key in zip(a.specs,a.keys):
        pairs={role:a.targets(key,direction) for role,direction in a.target_directions.items()}
        checks={role:a.preflight(*v) for role,v in pairs.items()}
        impl={role:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for role,v in pairs.items()}
        wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
              for role,(t,_) in pairs.items()}
        diff={role:int(wide['candidate'].sub(wide[role],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
              for role in ('control','parent','extra','reverse')}
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,
            'formation_states':{role:a.state_receipts[f'{key}:{direction}']
                                for role,direction in a.target_directions.items()},
            'returns_observed':False}
        print(e.item_id,'target checks',diff,flush=True)
    RunStore(OUT).freeze('target-preflight-v3.json',proof)
    cards={e.item_id:{'classification':CLASS[key],'parent_mechanism':TITLES[key],
        'history_refs':[reference(PLAN)],'source_status':'available',
        'coverage':'969 sessions / 17 formations; exact source-common pools in audit',
        'publication_frequency':'annual reports / settled cash / 5-session price grid where applicable',
        'effective_events':proof[e.item_id]['target_interventions']['control'],
        'effective_event_unit':'formation target difference vs matched control, not source event/fill/power',
        'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
        'reason':'frozen before account returns; historical window exposed',
        'next_step':'native comparison and immediate first-candidate economic review'}
        for e,key in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility-v3.json',cards)
    print('FIRE65 five-role target and implementation preflight complete; no account returns',flush=True)

def representative():
    l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31')
    t,d=a.base_targets();refroot=PRIOR/'study-representative-v3/reference'
    mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative-v3',
            reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},
            cost=1.,delay=1,store=l.store,
            bindings={'source_identities':a.sources,'scope':'FIRE65 million Base January2019 representative',
                      'reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative-v3.json',rec)
    print('FIRE65 representative validation passed',flush=True)

def execute(limit):
    assert (OUT/'target-preflight-v3.json').exists() and (OUT/'feasibility-v3.json').exists()
    l=ledger();a=adapter()
    with session_scope(l):
        result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility-v3.json'),limit=limit)
    print('FIRE65 completed comparisons',len(result),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['freeze','prepare','representative','execute'])
    parser.add_argument('--limit',type=int)
    args=parser.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()

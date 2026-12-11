"""FIRE51: five frozen cash-flow and balance-sheet questions on native FIRE books."""
from pathlib import Path
import argparse

import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, session_scope, record_validation, load_session
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks
from quant_research.runner import run_campaign

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-7144178bc9e640c881c0cd5beac48f7d'
OUT = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
SNAPSHOTS = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR = Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
BONDS = {'511010.SH': .35, '511260.SH': .15}
EQUITY = .50
MODELS = {
    'paid_gap': ('历史现金支付的最长无款间隔', '历史改进',
                 'negative maximum days between positive cash pay dates, including endpoints of three complete rolling annual windows; same-pool FIRE50-03 quarter coverage control'),
    'liability_amount': ('负债金额变化与资产扩张分解', '历史改进',
                         'negative change of implied total liabilities (assets * debt_to_assets / 100) divided by prior assets; same-pool FIRE50-05 leverage-ratio decline control'),
    'cash_accrual_gap': ('经营现金与经常利润的实现差', '独立探索',
                         '(operating cashflow - positive attributable recurring profit) / assets; same-pool cashflow/assets control'),
    'working_capital_change': ('跨年经营营运资本净占用变化', '独立探索',
                               '-change(receivables + inventories - trade payables) / prior assets; same-pool current net working-capital/assets control'),
    'free_cash_persistence': ('再投资后现金余量的跨年下限', '灵活',
                              'min((CFO-capex)/assets for two consecutive disclosed fiscal years); same-pool current residual cash/assets control'),
}
FACTOR_ROLES = {
    'paid_gap': {1: ('paid_gap', 1), 0: ('quarter_control', 1), -1: ('paid_gap', -1), 2: ('paid_gap', 0)},
    'liability_amount': {1: ('liability_amount', 1), 0: ('ratio_decline_control', 1), -1: ('liability_amount', -1), 2: ('liability_amount', 0)},
    'cash_accrual_gap': {1: ('cash_accrual_gap', 1), 0: ('cash_asset_control', 1), -1: ('cash_accrual_gap', -1), 2: ('cash_accrual_gap', 0)},
    'working_capital_change': {1: ('working_capital_change', 1), 0: ('wc_level_control', 1), -1: ('working_capital_change', -1), 2: ('working_capital_change', 0)},
    'free_cash_persistence': {1: ('free_cash_persistence', 1), 0: ('free_cash_current_control', 1), -1: ('free_cash_persistence', -1), 2: ('free_cash_persistence', 0)},
}
JOBS = [('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),
        ('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),
        ('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False),
        ('candidate_withdrawal','candidate',1.,1,True),('control_withdrawal','control',1.,1,True),
        ('candidate_withdrawal_cost','candidate',2.,1,True),('control_withdrawal_cost','control',2.,1,True),
        ('parent','parent',1.,1,False),('parent_cost','parent',2.,1,False),('parent_delay','parent',1.,2,False),
        ('parent_withdrawal','parent',1.,1,True),('parent_withdrawal_cost','parent',2.,1,True)]


def ledger():
    return MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)


def designs():
    return [Experiment(item_id=f'FIRE51-{i:02}', lane='bank_fire_cashflow', round_number=51,
        mechanism=v[0], hypothesis=v[0] + '能否在同资金/保守配置下改善真实净财富、净到账和提款压力。',
        falsifier='相对同池直接经济控制及真实Base的收益风险和提款财富/强卖若未共同改善，关闭当前实现；旧窗不晋级。',
        formula=v[2] + '; 50% equity, 35% 511010, 15% 511260; formation60.',
        formula_key='bank_fire_cashflow:fire51:' + key + ':v1',
        sources=('native financial annual same-fiscal report and previous fiscal annual report',
                 'past actual positive cash payments for paid-gap question',
                 'native raw quote, actions and capacity for accounts'),
        timing='annual report max announcement after next session; latest current age<=550 days; prior annual separately visible; pay_date<formation; T+1/T+2',
        universe='admitted PIT mainboard, historical payout participation, source-valid; only 511010/511260 government ETFs',
        comparison='969 sessions, 1m empty start; native11 + matched-peer5 + deployed daily Base5; normal,double-cost,T+2,withdrawal,double-cost withdrawal',
        historical_delta=v[1] + '; precise FIRE50/49/F40 evidence, direct control and limitations in frozen plan; exposed 2022-2025',
        holding_sessions=60, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
        for i,(key,v) in enumerate(MODELS.items(),1)]


def _previous(snapshot, table, fields, prefix):
    q = stocks.annual_source(snapshot, table, fields).copy()
    q[prefix + '_fiscal_end'] = q.end_date
    q.end_date = q.end_date + pd.DateOffset(years=1)
    return q.rename(columns={table + '_visible': prefix + '_visible',
                              **{field: prefix + '_' + field for field in fields}})


def _payment_features(frame, actions):
    pay = pd.DataFrame(actions)
    pay.pay_date = pd.to_datetime(pay.pay_date)
    pay = pay[pay.cash_per_share.gt(0)].drop_duplicates('event_id')
    result = pd.DataFrame(index=frame.index, data={'paid_gap': np.nan, 'quarter_control': np.nan})
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= '2022-01-04') & (days <= '2025-12-31')][::12]
    for day in days:
        start = day - pd.DateOffset(years=3)
        past = pay[pay.pay_date.ge(start) & pay.pay_date.lt(day)]
        by_code = past.groupby('ts_code').pay_date
        gap = by_code.apply(lambda x: max(np.diff(np.array([start.value, *sorted(x.astype('int64')), day.value])) / 86400000000000))
        quarters = by_code.apply(lambda x: x.dt.quarter.nunique() / 4)
        selected = frame.formation_date.eq(day)
        result.loc[selected,'paid_gap'] = -frame.loc[selected,'ts_code'].map(gap).to_numpy()
        result.loc[selected,'quarter_control'] = frame.loc[selected,'ts_code'].map(quarters).to_numpy()
    # Three complete rolling annual intervals end exactly at the decision date.
    # No cash event in one interval is an observed zero only when the source
    # window exists; no events in all three means missing evidence, not zero.
    return result


def features(a):
    f = a.feature_frame().copy()
    snap = a.context.snapshot('stocks')
    prior_specs = [('balance_detail', ['total_assets','accounts_receiv','inventories','acct_payable','accounts_pay'], 'prior_balance'),
                   ('cashflow', ['n_cashflow_act','c_pay_acq_const_fiolta'], 'prior_cash'),
                   ('indicator', ['debt_to_assets'], 'prior_indicator')]
    for table, fields, prefix in prior_specs:
        f = f.merge(_previous(snap,table,fields,prefix),on=['ts_code','end_date'],how='left',validate='many_to_one')
    valid = (f.formation_date-f.end_date).dt.days.between(0,550) & f.available_at.le(f.formation_date)
    old_balance = f.prior_balance_visible.le(f.formation_date)
    old_cash = f.prior_cash_visible.le(f.formation_date)
    old_indicator = f.prior_indicator_visible.le(f.formation_date)
    assets = f.total_assets.where(f.total_assets.gt(0))
    prior_assets = f.prior_balance_total_assets.where(f.prior_balance_total_assets.gt(0))
    paid = _payment_features(f,a.market.actions)
    f[['paid_gap','quarter_control']] = paid[['paid_gap','quarter_control']].where(valid)
    liability_current = assets*f.debt_to_assets/100
    liability_prior = prior_assets*f.prior_indicator_debt_to_assets/100
    liability_pool = valid & old_balance & old_indicator & f.debt_to_assets.gt(0) & f.prior_indicator_debt_to_assets.gt(0)
    f['liability_amount'] = (-(liability_current-liability_prior)/prior_assets).where(liability_pool)
    f['ratio_decline_control'] = (f.prior_indicator_debt_to_assets-f.debt_to_assets).where(f.liability_amount.notna())
    earnings = f.profit_dedt.where(f.profit_dedt.gt(1e6))
    f['cash_accrual_gap'] = ((f.n_cashflow_act-earnings)/assets).where(valid)
    f['cash_asset_control'] = (f.n_cashflow_act/assets).where(f.cash_accrual_gap.notna())
    payable = f.acct_payable.combine_first(f.accounts_pay)
    old_payable = f.prior_balance_acct_payable.combine_first(f.prior_balance_accounts_pay)
    wc = f.accounts_receiv+f.inventories-payable
    old_wc = f.prior_balance_accounts_receiv+f.prior_balance_inventories-old_payable
    f['working_capital_change'] = (-(wc-old_wc)/prior_assets).where(valid & old_balance)
    f['wc_level_control'] = (-wc/assets).where(f.working_capital_change.notna())
    fcf = (f.n_cashflow_act-f.c_pay_acq_const_fiolta.where(f.c_pay_acq_const_fiolta.ge(0)))/assets
    old_fcf = (f.prior_cash_n_cashflow_act-f.prior_cash_c_pay_acq_const_fiolta.where(f.prior_cash_c_pay_acq_const_fiolta.ge(0)))/prior_assets
    f['free_cash_persistence'] = pd.concat([fcf,old_fcf],axis=1).min(axis=1,skipna=False).where(valid & old_cash & old_balance)
    f['free_cash_current_control'] = fcf.where(f.free_cash_persistence.notna())
    factor_cols=[z for v in FACTOR_ROLES.values() for z,_ in v.values()]
    for key in set(factor_cols):
        f[key]=f[key].replace([np.inf,-np.inf],np.nan)
        assert f.loc[~valid,key].isna().all(), key
    return f


def adapter():
    a=FIRERound6(Context(SNAPSHOTS, initial_cash=1e6))
    f=features(a); cache={}
    def targets(key,direction):
        code=(key,direction)
        if code in cache: return cache[code]
        factor,side=FACTOR_ROLES[key][direction]
        t,receipt=stocks.targets(f,a.lane,factor,direction=side,end=a.end)
        t=t.copy()
        t.loc[~t.ts_code.isin(BONDS),'target_weight']=EQUITY/10
        for bond,weight in BONDS.items(): t.loc[t.ts_code.eq(bond),'target_weight']=weight
        t=t.sort_values(['formation_date','ts_code']).reset_index(drop=True)
        receipt=receipt.copy();receipt['economic_policy']='formation60'
        details={'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60',
                 'implementation':{'version':2,'signal_start':'2022-01-04','required_instruments':list(BONDS),
                                   'participation':{k:'holding' for k in BONDS}}}
        cache[code]=(t,details)
        return cache[code]
    a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS
    a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    a.source_frame=f
    a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
        'models':MODELS,'scope':'million/formation60/50% equity; peer parent is matched positive basket, not historical parent; exposed window'}
    return a


def freeze():
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==51
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in designs()],
        'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
        'source_probe':reference(OUT/'source-probe.json'),'returns_observed':False})
    print('FIRE51 five formulas, code and plan frozen before account returns',flush=True)


def prepare():
    l=ledger();a=adapter();mandate=read_json(OUT/'mandate.json');proof={};f=a.source_frame
    for e,k in zip(a.specs,a.keys):
        pairs={role:a.targets(k,d) for role,d in a.target_directions.items()}
        checks={role:a.preflight(*v) for role,v in pairs.items()}
        impl={role:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for role,v in pairs.items()}
        wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for role,(t,_) in pairs.items()}
        difference={role:int(wide['candidate'].sub(wide[role],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
                    for role in ['control','parent','reverse']}
        assert difference['control']>0 and difference['parent']>0, (e.item_id,difference)
        ages={}
        for role,(t,_) in pairs.items():
            chosen=t[~t.ts_code.isin(BONDS)][['formation_date','ts_code']].merge(f[['formation_date','ts_code','end_date','available_at',
                'prior_balance_visible','prior_cash_visible','prior_indicator_visible']],on=['formation_date','ts_code'],validate='one_to_one')
            age=(chosen.formation_date-chosen.end_date).dt.days
            assert len(chosen)==170 and age.between(0,550).all() and chosen.available_at.le(chosen.formation_date).all()
            if k in ('liability_amount','working_capital_change','free_cash_persistence'):
                assert chosen.prior_balance_visible.le(chosen.formation_date).all()
            if k=='liability_amount': assert chosen.prior_indicator_visible.le(chosen.formation_date).all()
            if k=='free_cash_persistence': assert chosen.prior_cash_visible.le(chosen.formation_date).all()
            ages[role]={'stock_targets':len(chosen),'max_age_days':int(age.max()),'stale_or_missing':0,'future':0}
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':difference,
                          'target_source_age':ages,'returns_observed':False}
        print(e.item_id,'target/source/implementation',difference,flush=True)
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    ff=f[f.formation_date.isin(days)]
    counts={k:int(ff[k].notna().sum()) for k in set(z for v in FACTOR_ROLES.values() for z,_ in v.values())}
    refs=[reference(REPORT/'plan.md'),reference(ROOT/'reports/research-810cc2b08fa9420cae4ecaa419e3599f/candidates/FIRE50-03/review-role-corrected.md'),
          reference(ROOT/'reports/research-810cc2b08fa9420cae4ecaa419e3599f/candidates/FIRE50-05/review-role-corrected.md'),
          reference(ROOT/'reports/research-0d4f356739444377a9715bd929d3f4c9/candidates/FIRE49-04/review.md')]
    cards={e.item_id:{'classification':'variant' if i in (1,2,5) else 'new','parent_mechanism':MODELS[k][0],
         'history_refs':refs,'source_status':'available','coverage':'969 sessions/17 formation decisions; source feature coverage in availability; current-vintage PIT unresolved',
         'publication_frequency':'annual fiscal statement after visible next session; paid action before formation; formation60 decision',
         'effective_events':proof[e.item_id]['target_interventions']['control'],
         'effective_event_unit':'target allocation difference versus registered same-pool control; not actual fills or independent power',
         'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
         'reason':'source/formula/control frozen before account returns; all reference windows exposed',
         'next_step':'complete native comparison and immediate first economic review'}
        for i,(e,k) in enumerate(zip(a.specs,a.keys),1)}
    RunStore(OUT).freeze('availability.json',{'valid_feature_counts':counts,'formation_rows':len(ff),
        'source_probe_ref':reference(OUT/'source-probe.json'),'returns_observed':False})
    RunStore(OUT).freeze('target-preflight.json',proof)
    RunStore(OUT).freeze('feasibility.json',cards)
    print('All five source/target/feasibility checks frozen; no account returns read',flush=True)


def representative():
    l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31')
    t,d=a.base_targets();refroot=PRIOR/'study-representative-v3/reference'
    mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',
            reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},
            cost=1.,delay=1,store=l.store,
            bindings={'source_identities':a.sources,'scope':'million Base January2019 representative only',
                      'reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative.json',rec)
    print('FIRE51 seven-step representative delivery passed',flush=True)


def execute(limit):
    l=ledger();a=adapter()
    with session_scope(l): result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('FIRE51 completed comparisons',len(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','representative','execute']);p.add_argument('--limit',type=int)
    args=p.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()

"""FIRE62 source audit and five native policy comparisons.

Draft until the linked final plan and this file are frozen before target generation.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, Snapshot, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, session_scope, record_validation, load_session
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks
from quant_research.runner import run_campaign

ROOT=Path(__file__).resolve().parents[3]
RUN='research-217e30aeefc8448e86965e2e3792bc03'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
SNAPSHOTS=Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
F55=ROOT/'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
BONDS=('511010.SH','511260.SH')
KEYS=('operating_bridge','other_cost_delta','customer_credit_sales','bond_comovement','annual_paid_earnings')
TITLES={
    'operating_bridge':'营业利润的非成本净正支持',
    'other_cost_delta':'新增销售中的非营业成本负担',
    'customer_credit_sales':'销售增量的客户信用占用',
    'bond_comovement':'已付股与国债的历史协动选股',
    'annual_paid_earnings':'对应年度股东已付与归母利润桥',
}
CLASS={'operating_bridge':'variant','other_cost_delta':'variant',
       'customer_credit_sales':'variant','bond_comovement':'new','annual_paid_earnings':'new'}

def _module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

f55=_module('fire55_source_dependency',F55)

def ledger():
    return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)

def designs():
    result=[]
    for i,key in enumerate(KEYS,1):
        result.append(Experiment(
            item_id=f'FIRE62-{i:02}',lane='bank_fire_cashflow',round_number=62,
            mechanism=TITLES[key],
            hypothesis=TITLES[key]+'能否在同源强控制之上改善净财富、风险或真实提款现金。',
            falsifier='来源或实际形成目标不足，或同池必要控制及真实Base的净财富、风险、实付收入和提款未见相称改善，即关闭本实现；旧窗不作独立确认。',
            formula='Frozen exact executable specification in the FIRE62 final plan: '+key,
            formula_key='bank_fire_cashflow:fire62:'+key+':v1',
            sources=('current-vintage annual income/balance with publication cutoff',
                     'adjudicated native cash actions and stock adjusted-close grid where used',
                     'native bond price and economic ex-date distribution where used',
                     'deployed daily FIRE Base'),
            timing='Required annual statements visible at next trading session after max announcement/revision; settled cash pay_date<formation; historical prices strictly through formation; current vendor vintage is not first-publication PIT',
            universe='Admitted/liquid mainboard paid-cash pool plus 511010/511260; eligibility in frozen plan',
            comparison='2022-01-04 through 2025-12-31, 969 sessions, CNY1m empty start; candidate/control/parent/reverse/true Base, normal/double-cost/T+2/withdrawal/double-cost withdrawal',
            historical_delta=CLASS[key]+'; explicit parent, same-pool controls and source limitations in final plan; exposed descriptive cohort only',
            holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.))
    return result

def _actions(market):
    raw=pd.DataFrame(market.actions)
    duplicates=raw[raw.event_id.duplicated(keep=False)]
    if not duplicates.empty:
        assert duplicates.groupby('event_id',sort=False).nunique(dropna=False).max(axis=1).eq(1).all(), 'conflicting native event id'
    acts=raw.drop_duplicates('event_id').copy()
    assert acts.event_id.is_unique
    for c in ('record_date','ex_date','pay_date','share_available_date'):
        acts[c]=pd.to_datetime(acts[c],errors='coerce')
    acts['fiscal_end']=pd.to_datetime(acts.event_id.astype(str).str.split(':').str[1],format='%Y%m%d',errors='coerce')
    return acts

def _correct_paid(frame, actions):
    """Native settled per-share cash, converted on economic ex dates to formation shares."""
    f=frame.copy()
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    by_code={code:g for code,g in actions.groupby('ts_code',sort=False)}
    for day in days:
        g=f[f.formation_date.eq(day)]
        values={}
        recent=day-pd.Timedelta(days=365)
        for code in g.ts_code:
            c=by_code.get(code)
            if c is None: continue
            paid=c[c.cash_per_share.gt(0)&c.pay_date.ge(recent)&c.pay_date.lt(day)]
            if paid.empty: continue
            share=c[c.share_ratio.ne(0)&c.ex_date.lt(day)]
            if paid.record_date.isna().any() or paid.ex_date.isna().any() or share.ex_date.isna().any() or share.share_ratio.le(-1).any():
                continue
            cash=0.
            for e in paid.itertuples():
                after=share[share.ex_date.gt(e.record_date)]
                divisor=float((1.+after.share_ratio).prod())
                assert np.isfinite(divisor) and divisor>0,(day,code,e.event_id)
                cash+=float(e.cash_per_share)/divisor
            values[code]=cash
        idx=g.index
        cash=g.ts_code.map(values).astype(float)
        valid=(g.formation_date-g.end_date).dt.days.between(0,550)&g.available_at.le(day)
        paid_yield=(cash/g.close_price.where(g.close_price.gt(0))).where(valid)
        f.loc[idx,'paid_cash_1y']=cash.to_numpy()
        f.loc[idx,'paid_yield_1y']=paid_yield.to_numpy()
        f.loc[idx,'paid_price_common']=paid_yield.where(g.momentum.notna()).to_numpy()
        f.loc[idx,'momentum_price_common']=g.momentum.where(paid_yield.gt(0)).to_numpy()
    return f

def _feature_frame(a,actions):
    f=f55.features(a)
    snap=a.context.snapshot('stocks')
    for table,fields,prefix in (
        ('income_detail',['total_cogs','oper_cost'],'prior_cost'),
        ('balance_detail',['accounts_receiv'],'prior_receiv')):
        f=f.merge(f55._previous(snap,table,fields,prefix),on=['ts_code','end_date'],how='left',validate='many_to_one')
    return _correct_paid(f,actions)

def _common_pool(f,day):
    g=f[f.formation_date.eq(day)]
    ok=(g.paid_price_common.notna()&g.momentum_price_common.notna()
        &g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)
        &g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)
        &(g.formation_date-g.end_date).dt.days.between(0,550)&g.available_at.le(day))
    pool=g[ok].copy()
    pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
    assert len(pool)>=40,(day,len(pool))
    return pool

def _growth_pool(pool,day,*,receiv=False):
    rev=pool.revenue.combine_first(pool.total_revenue)
    prior=pool.prior_income_revenue.combine_first(pool.prior_income_total_revenue)
    assets=pool.prior_balance_total_assets
    valid=(rev.notna()&prior.gt(0)&rev.ge(1.05*prior)&assets.gt(0)
           &pool.prior_income_visible.le(day)&pool.prior_balance_visible.le(day))
    if receiv:
        valid &= (pool[['accounts_receiv','prior_receiv_accounts_receiv']].notna().all(axis=1)
                  &pool.prior_receiv_visible.le(day))
    else:
        valid &= (pool[['total_cogs','oper_cost','operate_profit','prior_cost_total_cogs',
                       'prior_cost_oper_cost','prior_income_operate_profit']].notna().all(axis=1)
                  &pool.prior_cost_visible.le(day))
    return pool[valid].copy(),rev[valid],prior[valid],assets[valid]

def _bond_log_grid(market, actions, dates):
    result=[]
    for code in BONDS:
        calendar=market.calendar[(market.calendar>=dates[0])&(market.calendar<=dates[-1])]
        assert len(calendar)>=121,(code,len(calendar))
        price=np.array([market.quote(t,code)['close'] for t in calendar],dtype=float)
        assert np.isfinite(price).all() and (price>0).all(),code
        entitlement=actions[(actions.ts_code.eq(code))&actions.ex_date.isin(calendar[1:])
                            &actions.cash_per_share.gt(0)&actions.record_date.notna()]
        cash=np.zeros(len(calendar)-1)
        for e in entitlement.itertuples():
            j=int(np.searchsorted(calendar.values,np.datetime64(e.ex_date)))-1
            if j>=0:cash[j]+=float(e.cash_per_share)
        daily=np.log((price[1:]+cash)/price[:-1])
        assert np.isfinite(daily).all(),code
        index={t:i for i,t in enumerate(calendar)}
        result.append(np.array([daily[index[dates[i-1]]:index[dates[i]]].sum()
                                for i in range(1,len(dates))]))
    return .7*result[0]+.3*result[1]

def _priced_pool(pool,day,adjusted,formation_days,market,actions):
    dates=formation_days[formation_days<=day][-25:]
    assert len(dates)==25,(day,len(dates))
    prices=adjusted.loc[dates,pool.ts_code]
    keep=(prices.notna()&prices.gt(0)).all(axis=0)
    p=pool[pool.ts_code.isin(prices.columns[keep])].copy()
    assert len(p)>=40,(day,len(p))
    bond=_bond_log_grid(market,actions,dates)
    assert len(bond)==24 and np.std(bond,ddof=1)>0
    pmat=prices.loc[:,p.ts_code].to_numpy(dtype=float)
    returns=np.diff(np.log(pmat),axis=0)
    assert returns.shape==(24,len(p)) and np.isfinite(returns).all()
    center=returns-returns.mean(axis=0)
    bcenter=bond-bond.mean()
    sd=np.std(returns,axis=0,ddof=1)
    corr=np.sum(center*bcenter[:,None],axis=0)/((len(bond)-1)*sd*np.std(bond,ddof=1))
    finite=np.isfinite(corr)&np.isfinite(sd)&(sd>0)
    p=p.iloc[np.flatnonzero(finite)].copy()
    p['candidate_raw']=-corr[finite]
    p['control_raw']=-sd[finite]
    p['parent_raw']=p.paid_yield_1y
    assert len(p)>=40,(day,len(p))
    return p

def _annual_paid_pool(pool,day,actions):
    p=pool[(pool.n_income_attr_p.gt(0)&pool.total_mv.gt(0)&pool.close_price.gt(0))].copy()
    paid=actions[(actions.cash_per_share.gt(0))&(actions.pay_date.lt(day))
                 &(actions.record_date.notna())&(actions.record_date.lt(day))
                 &(actions.ex_date.notna())&(actions.ex_date.lt(day))
                 &(actions.fiscal_end.notna())]
    shares=actions[(actions.share_ratio.ne(0))&(actions.ex_date.notna())&(actions.ex_date.lt(day))]
    by_pair={(code,end):g for (code,end),g in paid.groupby(['ts_code','fiscal_end'])}
    by_share={code:g for code,g in shares.groupby('ts_code')}
    cash=[]
    for r in p.itertuples():
        ev=by_pair.get((r.ts_code,r.end_date))
        if ev is None:
            cash.append(np.nan);continue
        s=by_share.get(r.ts_code)
        amount=0.
        for e in ev.itertuples():
            issued=(s[s.ex_date.gt(e.record_date)] if s is not None else None)
            if issued is not None and issued.share_ratio.le(-1).any():
                raise ValueError((day,r.ts_code,e.event_id,'invalid share ratio'))
            divisor=float((1.+issued.share_ratio).prod()) if issued is not None else 1.
            assert np.isfinite(divisor) and divisor>0
            amount+=float(e.cash_per_share)/divisor
        cash.append(amount)
    p['fiscal_paid_per_current_share']=cash
    p['candidate_raw']=np.log((p.fiscal_paid_per_current_share/p.close_price)/
                              (p.n_income_attr_p/(p.total_mv*10000)))
    p['control_raw']=p.fiscal_paid_per_current_share/p.close_price
    p['parent_raw']=p.n_income_attr_p/(p.total_mv*10000)
    p=p.replace([np.inf,-np.inf],np.nan)
    p=p[p[['candidate_raw','control_raw','parent_raw']].notna().all(axis=1)].copy()
    assert len(p)>=40,(day,len(p))
    return p

def _policy_pool(key,f,day,adjusted,formation_days,market,actions):
    p=_common_pool(f,day)
    if key=='operating_bridge':
        rev=p.total_revenue
        old_rev=p.revenue.combine_first(p.total_revenue)
        valid=(rev.gt(0)&old_rev.gt(0)&p[['total_cogs','operate_profit','profit_dedt']].notna().all(axis=1))
        p=p[valid].copy();rev=rev[valid];old_rev=old_rev[valid]
        bridge=p.operate_profit-(rev-p.total_cogs)
        p['candidate_raw']=-bridge.clip(lower=0)/rev
        p['control_raw']=p.operate_profit/rev
        # Same-pool reconstruction of the old 49-02 formula, with its own
        # revenue-priority denominator. The 50% portfolio budget differs.
        p['parent_raw']=p[['operate_profit','profit_dedt']].min(axis=1)/old_rev
    elif key=='other_cost_delta':
        p,rev,prior,assets=_growth_pool(p,day)
        other=p.total_cogs-p.oper_cost
        prior_other=p.prior_cost_total_cogs-p.prior_cost_oper_cost
        p['candidate_raw']=-(other-prior_other)/assets
        p['control_raw']=((rev-p.oper_cost)-(prior-p.prior_cost_oper_cost))/assets
        p['parent_raw']=(p.operate_profit-p.prior_income_operate_profit)/assets
    elif key=='customer_credit_sales':
        p,rev,prior,assets=_growth_pool(p,day,receiv=True)
        sales=rev-prior
        receiv=p.accounts_receiv-p.prior_receiv_accounts_receiv
        p['candidate_raw']=(sales-receiv)/assets
        p['control_raw']=sales/assets
        p['parent_raw']=-receiv/assets
    elif key=='bond_comovement':
        if day>=pd.Timestamp('2022-07-06'):
            p=_priced_pool(p,day,adjusted,formation_days,market,actions)
        else:
            p['candidate_raw']=p.paid_yield_1y
            p['control_raw']=p.paid_yield_1y
            p['parent_raw']=p.paid_yield_1y
    elif key=='annual_paid_earnings':
        p=_annual_paid_pool(p,day,actions)
    else:
        raise KeyError(key)
    p=p.replace([np.inf,-np.inf],np.nan)
    p=p[p[['candidate_raw','control_raw','parent_raw']].notna().all(axis=1)].copy()
    assert len(p)>=40,(key,day,len(p))
    for role in ('candidate','control','parent'):
        # The low-volatility control must retain its own observed volatility.
        # Regressing that signal on vol120 would erase the simple comparator.
        p[role+'_score']=(p[role+'_raw'] if key=='bond_comovement'
                           else stocks.residual_score(p,p[role+'_raw']))
    return p

def _choose(pool,score,reverse=False):
    result=[];industries={}
    for r in pool.sort_values([score,'ts_code'],ascending=[bool(reverse),True]).itertuples():
        if industries.get(r.industry,0)>=2:continue
        result.append(r.ts_code)
        industries[r.industry]=industries.get(r.industry,0)+1
        if len(result)==10:break
    assert len(result)==10,(score,len(result))
    return result

def _stock_rows(pool,day,names,template,source_col):
    rows=[]
    for code in names:
        r=pool.loc[pool.ts_code.eq(code)].iloc[0]
        rows.append({'formation_date':day,'ts_code':code,'target_weight':.05,
                     'available_at':r.available_at,'industry':r.industry,'feature':float(r[source_col]),
                     'beta120':r.beta120,'circ_mv':r.circ_mv,'adv20':r.adv20})
    bonds=template[template.ts_code.isin(BONDS)].copy()
    for code,w in zip(BONDS,(.35,.15)):
        bonds.loc[bonds.ts_code.eq(code),'target_weight']=w
    return pd.concat([pd.DataFrame(rows),bonds],ignore_index=True)

def adapter():
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6))
    actions=_actions(a.market)
    f=_feature_frame(a,actions)
    raw=a.context.snapshot('stocks').table('formation_features')
    raw=raw[['ts_code','formation_date','adjusted_close']].copy()
    raw.formation_date=pd.to_datetime(raw.formation_date)
    adjusted=raw.pivot(index='formation_date',columns='ts_code',values='adjusted_close')
    formation_days=pd.DatetimeIndex(sorted(adjusted.index))
    pool_cache={};target_cache={};receipts={}
    def targets(key,direction):
        token=(key,direction)
        if token in target_cache:return target_cache[token]
        role={1:'candidate',0:'control',2:'parent',-1:'reverse'}[direction]
        base,receipt=stocks.targets(f,a.lane,'paid_price_common',direction=1,end=a.end)
        pieces=[];records=[]
        for day,group in base.groupby('formation_date',sort=True):
            day=pd.Timestamp(day)
            if (key,day) not in pool_cache:
                pool_cache[key,day]=_policy_pool(key,f,day,adjusted,formation_days,a.market,actions)
            pool=pool_cache[key,day]
            warmup=key=='bond_comovement' and day<pd.Timestamp('2022-07-06')
            signal_role=('parent' if warmup else 'candidate' if role=='reverse' else role)
            col=signal_role+'_score'
            names=_choose(pool,col,reverse=role=='reverse' and not warmup)
            pieces.append(_stock_rows(pool,day,names,group,signal_role+'_raw'))
            records.append({'formation':str(day.date()),'role':role,'source_pool':len(pool),
                            'selected':names,'warmup':warmup})
        t=pd.concat(pieces,ignore_index=True).sort_values(['formation_date','ts_code']).reset_index(drop=True)
        signal_start='2022-07-06' if key=='bond_comovement' else str(pd.Timestamp(receipt.formation_date.min()).date())
        details={'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60',
                 'implementation':{'version':2,'signal_start':signal_start,
                                   'required_instruments':list(BONDS),
                                   'participation':{code:'holding' for code in BONDS}}}
        receipts[f'{key}:{role}']=records
        target_cache[token]=(t,details)
        return t,details
    a.targets=targets;a.keys=list(KEYS);a.specs=designs();a.account_jobs=f55.JOBS
    a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    a.source_frame=f;a.state_receipts=receipts
    a.research_policy={'study_ref':reference(Path(__file__)),
                       'plan_ref':reference(REPORT/'plan.md'),
                       'models':{key:(TITLES[key],CLASS[key]) for key in KEYS},
                       'scope':'FIRE62 frozen CNY1m formation60 exposed descriptive cohort'}
    return a

def audit_sources():
    # Source coverage only. No scores, targets, NAV, orders or candidate return.
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6))
    actions=_actions(a.market)
    f=_feature_frame(a,actions)
    raw=a.context.snapshot('stocks').table('formation_features')
    raw=raw[['ts_code','formation_date','adjusted_close']].copy()
    raw.formation_date=pd.to_datetime(raw.formation_date)
    adjusted=raw.pivot(index='formation_date',columns='ts_code',values='adjusted_close')
    formation_days=pd.DatetimeIndex(sorted(adjusted.index))
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    records=[]
    for day in days:
        pool=_common_pool(f,day)
        rec={'formation':str(day.date()),'common_pool':len(pool),'financial_future_rows':int(pool.available_at.gt(day).sum())}
        rec['operating_bridge']=int((pool.total_revenue.gt(0)&pool.revenue.combine_first(pool.total_revenue).gt(0)
                                     &pool[['total_cogs','operate_profit','profit_dedt']].notna().all(axis=1)).sum())
        rec['other_cost_delta']=len(_growth_pool(pool,day)[0])
        rec['customer_credit_sales']=len(_growth_pool(pool,day,receiv=True)[0])
        dates=formation_days[formation_days<=day][-25:]
        rec['grid_prices']=len(dates)
        if len(dates)==25:
            prices=adjusted.loc[dates,pool.ts_code]
            rec['bond_comovement']=int((prices.notna()&prices.gt(0)).all(axis=0).sum())
        else:rec['bond_comovement']=0
        paid=actions[actions.cash_per_share.gt(0)&actions.pay_date.lt(day)&actions.ex_date.lt(day)
                     &actions.record_date.notna()&actions.fiscal_end.notna()]
        pair=pool[['ts_code','end_date','n_income_attr_p','total_mv','close_price']].merge(
            paid,left_on=['ts_code','end_date'],right_on=['ts_code','fiscal_end'],how='inner')
        pair=pair[pair.n_income_attr_p.gt(0)&pair.total_mv.gt(0)&pair.close_price.gt(0)]
        rec['annual_paid_earnings']=int(pair.ts_code.nunique())
        records.append(rec)
    result={'source_snapshot':reference(SNAPSHOTS/'stocks/manifest.json'),
            'study_draft':reference(Path(__file__)),'source_vintage':'current revised vendor, first PIT unverified',
            'unit_rules':'financial CNY; total_mv 10000 CNY; native cash CNY per record share adjusted by economic ex to formation share',
            'rows':records,'returns_observed':False,'targets_generated':False}
    path=OUT/'source-audit-final-draft.json'
    write_json(path,result)
    print(json.dumps({'formations':len(records),'common_min':min(r['common_pool'] for r in records),
                      'min_per_key':{key:min(r[key] for r in records[2:] if key=='bond_comovement') if key=='bond_comovement'
                                     else min(r[key] for r in records) for key in KEYS}},ensure_ascii=False),flush=True)

def freeze():
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==62 and task['round_scope']
    assert task['reference_inheritance']['status']=='inherited'
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in designs()],
        'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
        'source_audit_ref':reference(OUT/'source-audit-final-draft.json'),
        'returns_observed':False,'targets_generated':False})
    print('FIRE62 code, formulas, controls and sources frozen before targets and returns',flush=True)

def prepare():
    l=ledger();a=adapter();mandate=l.mandate(l.status()['state']);proof={}
    for e,key in zip(a.specs,a.keys):
        pairs={role:a.targets(key,direction) for role,direction in a.target_directions.items()}
        checks={role:a.preflight(*v) for role,v in pairs.items()}
        impl={role:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for role,v in pairs.items()}
        wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0)
              for role,(t,_) in pairs.items()}
        diff={role:int(wide['candidate'].sub(wide[role],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
              for role in ('control','parent','reverse')}
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,
            'formation_states':{role:a.state_receipts[f'{key}:{role}'] for role in pairs},'returns_observed':False}
        print(e.item_id,'target checks',diff,flush=True)
    RunStore(OUT).freeze('target-preflight.json',proof)
    cards={e.item_id:{'classification':CLASS[key],'parent_mechanism':TITLES[key],
        'history_refs':[reference(REPORT/'plan.md')],'source_status':'available',
        'coverage':'969 sessions/17 formations; native current-vintage source and actual per-formation pools in source audit',
        'publication_frequency':'annual statement / settled cash / formation60 price where applicable',
        'effective_events':proof[e.item_id]['target_interventions']['control'],
        'effective_event_unit':'formation target difference vs same-pool control, not source event/fill/power',
        'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
        'reason':'frozen before account returns; historical window exposed',
        'next_step':'native comparison with first candidate immediate economic review'}
        for e,key in zip(a.specs,a.keys)}
    RunStore(OUT).freeze('feasibility.json',cards)
    print('FIRE62 target and implementation preflight complete, no account returns',flush=True)

def representative():
    l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31')
    t,d=a.base_targets();refroot=PRIOR/'study-representative-v3/reference'
    mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',
            reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},
            cost=1.,delay=1,store=l.store,
            bindings={'source_identities':a.sources,'scope':'FIRE62 million Base January2019 representative',
                      'reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative.json',rec)
    print('FIRE62 seven-step representative passed',flush=True)

def execute(limit):
    l=ledger();a=adapter()
    with session_scope(l):
        result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('FIRE62 completed comparisons',len(result),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['audit_sources','freeze','prepare','representative','execute'])
    parser.add_argument('--limit',type=int)
    args=parser.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()

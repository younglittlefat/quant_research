"""FIRE63 source audit and five native policy comparisons."""
from pathlib import Path
import argparse
import importlib.util
import hashlib
import json
import calendar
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
RUN='research-dd28aba637c04ff3916e44ec7d44b92c'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
SNAPSHOTS=Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
F55=ROOT/'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
FRAME_SHA='f2738af0849024f74beb32b43e9ecbe945d530983bcedd3bb1f8728cdfb16a93'
FRAME=Path(r'\\FNOS\backtesting_archive\quant_research\objects\sha256\f2\73\f2738af0849024f74beb32b43e9ecbe945d530983bcedd3bb1f8728cdfb16a93')
BONDS=('511010.SH','511260.SH')
KEYS=('conditional_joint_loss','customer_cash_accrual','payment_season','construction_cowave','listed_repayment_gap')
TITLES={
    'conditional_joint_loss':'债负段中的股票实际下行损失',
    'customer_cash_accrual':'客户现金到账相对同年应计销售',
    'payment_season':'三完整年度付款的未来90日历史季节',
    'construction_cowave':'固定资产增加与在建工程减少的共同幅度',
    'listed_repayment_gap':'购建后现金扣已列偿债借款差额',
}
CLASS={'conditional_joint_loss':'variant','customer_cash_accrual':'variant',
       'payment_season':'new','construction_cowave':'new','listed_repayment_gap':'variant'}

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
            item_id=f'FIRE63-{i:02}',lane='bank_fire_cashflow',round_number=63,
            mechanism=TITLES[key],
            hypothesis=TITLES[key]+'能否在同源强控制之上改善净财富、风险或真实提款现金。',
            falsifier='来源或实际形成目标不足，或同池必要控制未见相称的净财富、风险、实付收入及提款改善，即削弱或关闭本机制；真实Base经济比较与原生科学资格另行判定。',
            formula='Frozen exact executable specification in the FIRE63 final plan: '+key,
            formula_key='bank_fire_cashflow:fire63:'+key+':v1',
            sources=('SHA-verified current-vintage annual income/balance/cashflow with publication cutoff',
                     'adjudicated native cash actions and stock adjusted-close grid where used',
                     'native bond price and economic ex-date distribution where used',
                     'deployed daily FIRE Base'),
            timing='Required annual statements visible at next trading session after max announcement/revision; past native cash pay_date<formation; historical prices through formation; three complete calendar payment years for 03; current vendor vintage is not first-publication PIT',
            universe='Admitted/liquid mainboard paid-cash pool plus 511010/511260; eligibility in frozen plan',
            comparison='2022-01-04 through 2025-12-31, 969 sessions, CNY1m empty start; candidate/control/parent/reverse/true Base, normal/double-cost/T+2/withdrawal/double-cost withdrawal',
            historical_delta=CLASS[key]+'; explicit same-pool controls and source limitations in final plan; exposed descriptive cohort only',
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
    assert FRAME.exists(), FRAME
    assert hashlib.sha256(FRAME.read_bytes()).hexdigest()==FRAME_SHA
    f=pd.read_parquet(FRAME)
    snap=a.context.snapshot('stocks')
    f=f.merge(f55._previous(snap,'balance_detail',
                              ['cip','fix_assets','total_assets'],'prior63_balance'),
              on=['ts_code','end_date'],how='left',validate='many_to_one')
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

def _nonfinancial(pool):
    return pool[pool.f57_source_nonfinancial &
                ~pool.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')].copy()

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
    sd=np.std(returns,axis=0,ddof=1)
    negative=bond<0
    assert int(negative.sum())>=1
    conditional=np.maximum(-returns[negative],0).mean(axis=0)
    unconditional=np.maximum(-returns,0).mean(axis=0)
    finite=np.isfinite(conditional)&np.isfinite(unconditional)&np.isfinite(sd)&(sd>0)
    p=p.iloc[np.flatnonzero(finite)].copy()
    p['candidate_raw']=-conditional[finite]
    p['control_raw']=-sd[finite]
    p['parent_raw']=-unconditional[finite]
    assert len(p)>=40,(day,len(p))
    return p

def _next_anniversary(payment_date,day):
    """Map one fully historical calendar-year event to the next known season."""
    def in_year(year):
        return pd.Timestamp(year=year,month=payment_date.month,
                            day=min(payment_date.day,calendar.monthrange(year,payment_date.month)[1]))
    same=in_year(day.year)
    return same if same>day else in_year(day.year+1)

def _payment_season_pool(pool,day,actions):
    p=pool[pool.close_price.gt(0)].copy()
    years={day.year-1,day.year-2,day.year-3}
    paid=actions[(actions.cash_per_share.gt(0))&(actions.pay_date.lt(day))
                 &(actions.pay_date.dt.year.isin(years))
                 &actions.record_date.notna()&actions.record_date.lt(day)
                 &actions.ex_date.notna()&actions.ex_date.lt(day)]
    shares=actions[actions.share_ratio.ne(0)&actions.ex_date.notna()&actions.ex_date.lt(day)]
    by_code={code:g for code,g in paid.groupby('ts_code',sort=False)}
    by_share={code:g for code,g in shares.groupby('ts_code',sort=False)}
    seasonal=[];annual=[];valid=[]
    for r in p.itertuples():
        events=by_code.get(r.ts_code)
        if events is None or set(events.pay_date.dt.year)!=years:
            seasonal.append(np.nan);annual.append(np.nan);valid.append(False);continue
        share=by_share.get(r.ts_code)
        amounts={year:0. for year in years};season=0.
        for e in events.itertuples():
            subsequent=share[share.ex_date.gt(e.record_date)] if share is not None else None
            if subsequent is not None and subsequent.share_ratio.le(-1).any():
                raise ValueError((day,r.ts_code,e.event_id,'invalid share ratio'))
            divisor=float((1.+subsequent.share_ratio).prod()) if subsequent is not None else 1.
            assert np.isfinite(divisor) and divisor>0
            cash=float(e.cash_per_share)/divisor
            amounts[e.pay_date.year]+=cash
            anniversary=_next_anniversary(e.pay_date,day)
            if anniversary<=day+pd.Timedelta(days=90): season+=cash
        seasonal.append(season/(3.*float(r.close_price)))
        annual.append(sum(amounts.values())/(3.*float(r.close_price)))
        valid.append(True)
    p['candidate_raw']=seasonal;p['control_raw']=annual;p['parent_raw']=p.paid_yield_1y
    p=p[np.array(valid)].copy()
    assert len(p)>=40,(day,len(p))
    return p

def _policy_pool(key,f,day,adjusted,formation_days,market,actions):
    p=_common_pool(f,day)
    if key=='conditional_joint_loss':
        if day>=pd.Timestamp('2022-07-06'):
            p=_priced_pool(p,day,adjusted,formation_days,market,actions)
        else:
            p['candidate_raw']=p.paid_yield_1y
            p['control_raw']=p.paid_yield_1y
            p['parent_raw']=p.paid_yield_1y
    elif key=='customer_cash_accrual':
        p=_nonfinancial(p)
        valid=(p[['fin_c_fr_sale_sg','revenue','prior_balance_total_assets']].notna().all(axis=1)
               &p.fin_available.le(day)&p.available_at.le(day)&p.prior_balance_visible.lt(day)
               &p.fin_c_fr_sale_sg.gt(0)&p.revenue.gt(0)&p.prior_balance_total_assets.gt(0))
        p=p[valid].copy();assets=p.prior_balance_total_assets
        p['candidate_raw']=(p.fin_c_fr_sale_sg-p.revenue)/assets
        p['control_raw']=p.fin_c_fr_sale_sg/assets
        p['parent_raw']=-p.revenue/assets
    elif key=='payment_season':
        p=_payment_season_pool(p,day,actions)
    elif key=='construction_cowave':
        p=_nonfinancial(p)
        valid=(p[['cip','prior63_balance_cip','fix_assets','prior63_balance_fix_assets',
                  'prior63_balance_total_assets']].notna().all(axis=1)
               &p.prior63_balance_visible.lt(day)&p.available_at.le(day)
               &p.prior63_balance_total_assets.gt(0))
        p=p[valid].copy();assets=p.prior63_balance_total_assets
        fixed_change=p.fix_assets-p.prior63_balance_fix_assets
        cip_decline=p.prior63_balance_cip-p.cip
        p['candidate_raw']=np.minimum(fixed_change.clip(lower=0),cip_decline.clip(lower=0))/assets
        p['control_raw']=fixed_change/assets
        p['parent_raw']=cip_decline/assets
    elif key=='listed_repayment_gap':
        p=_nonfinancial(p)
        valid=(p[['fin_n_cashflow_act','fin_c_pay_acq_const_fiolta',
                  'fin_c_prepay_amt_borr','fin_c_recp_borrow','prior_balance_total_assets']].notna().all(axis=1)
               &p.fin_available.le(day)&p.prior_balance_visible.lt(day)
               &p.prior_balance_total_assets.gt(0)
               &p.fin_c_pay_acq_const_fiolta.ge(0)&p.fin_c_prepay_amt_borr.ge(0)
               &p.fin_c_recp_borrow.ge(0))
        p=p[valid].copy();assets=p.prior_balance_total_assets
        gap=(p.fin_c_prepay_amt_borr-p.fin_c_recp_borrow).clip(lower=0)
        fcf=p.fin_n_cashflow_act-p.fin_c_pay_acq_const_fiolta
        p['candidate_raw']=(fcf-gap)/assets
        p['control_raw']=fcf/assets
        p['parent_raw']=-gap/assets
    else:
        raise KeyError(key)
    p=p.replace([np.inf,-np.inf],np.nan)
    p=p[p[['candidate_raw','control_raw','parent_raw']].notna().all(axis=1)].copy()
    assert len(p)>=40,(key,day,len(p))
    for role in ('candidate','control','parent'):
        # Raw downside, low-volatility and paid-yield scores must retain their
        # intended scale and zero-season ties. Financials use the lane's
        # established cross-sectional volatility residual score.
        p[role+'_score']=(p[role+'_raw'] if key in ('conditional_joint_loss','payment_season')
                           else stocks.residual_score(p,p[role+'_raw']))
    return p

def _choose(pool,score,reverse=False,tie_score=None):
    result=[];industries={}
    sort_cols=[score]+([tie_score] if tie_score else [])+['ts_code']
    ascending=[bool(reverse)]+([False] if tie_score else [])+[True]
    for r in pool.sort_values(sort_cols,ascending=ascending).itertuples():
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
            warmup=key=='conditional_joint_loss' and day<pd.Timestamp('2022-07-06')
            signal_role=('parent' if warmup else 'candidate' if role=='reverse' else role)
            col=signal_role+'_score'
            seasonal_tie=('control_raw' if key=='payment_season' and role in ('candidate','reverse') else None)
            names=_choose(pool,col,reverse=role=='reverse' and not warmup,tie_score=seasonal_tie)
            pieces.append(_stock_rows(pool,day,names,group,signal_role+'_raw'))
            records.append({'formation':str(day.date()),'role':role,'source_pool':len(pool),
                            'selected':names,'warmup':warmup})
        t=pd.concat(pieces,ignore_index=True).sort_values(['formation_date','ts_code']).reset_index(drop=True)
        signal_start='2022-07-06' if key=='conditional_joint_loss' else str(pd.Timestamp(receipt.formation_date.min()).date())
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
                       'scope':'FIRE63 frozen CNY1m formation60 exposed descriptive cohort'}
    return a

def audit_sources():
    # The two executable source-only audits are run separately before this
    # aggregation. This does not rank stocks or inspect account outcomes.
    source=read_json(OUT/'source-audit-draft.json')
    finance=read_json(OUT/'source-audit-finance-draft.json')
    implementation=read_json(OUT/'source-audit-implementation.json')
    assert len(source['formations'])==17 and len(finance['formations'])==17
    assert len(implementation['formations'])==17
    assert source['no_targets_or_returns_observed'] and finance['no_targets_or_returns_observed']
    assert not implementation['returns_observed'] and not implementation['targets_generated']
    assert finance['source_sha256']==FRAME_SHA==implementation['source_frame_sha256']
    assert implementation['minimums']['payment_season']>=40
    assert implementation['minimums']['construction_cowave']>=40
    assert implementation['minimums']['customer_cash_accrual']>=40
    assert implementation['minimums']['listed_repayment_gap']>=40
    assert implementation['active_minimums']['conditional_joint_loss']>=40
    assert implementation['active_minimums']['bond_negative_segments']>=1
    result={'source_audit_ref':reference(OUT/'source-audit-draft.json'),
            'finance_audit_ref':reference(OUT/'source-audit-finance-draft.json'),
            'implementation_audit_ref':reference(OUT/'source-audit-implementation.json'),
            'source_frame_sha256':FRAME_SHA,'returns_observed':False,'targets_generated':False}
    write_json(OUT/'source-audit-final-draft.json',result)
    print(json.dumps({'final_input_minimums':implementation['minimums'],
                      'active_minimums':implementation['active_minimums']},ensure_ascii=False),flush=True)

def freeze():
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==63 and task['round_scope']
    assert task['reference_inheritance']['status']=='inherited'
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in designs()],
        'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
        'source_audit_ref':reference(OUT/'source-audit-final-draft.json'),
        'returns_observed':False,'targets_generated':False})
    print('FIRE63 code, formulas, controls and sources frozen before targets and returns',flush=True)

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
    print('FIRE63 target and implementation preflight complete, no account returns',flush=True)

def representative():
    l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31')
    t,d=a.base_targets();refroot=PRIOR/'study-representative-v3/reference'
    mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
    with session_scope(l):
        rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',
            reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},
            cost=1.,delay=1,store=l.store,
            bindings={'source_identities':a.sources,'scope':'FIRE63 million Base January2019 representative',
                      'reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
        record_validation(l,rec)
    write_json(REPORT/'receipts/representative.json',rec)
    print('FIRE63 seven-step representative passed',flush=True)

def execute(limit):
    l=ledger();a=adapter()
    with session_scope(l):
        result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('FIRE63 completed comparisons',len(result),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['audit_sources','freeze','prepare','representative','execute'])
    parser.add_argument('--limit',type=int)
    args=parser.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()

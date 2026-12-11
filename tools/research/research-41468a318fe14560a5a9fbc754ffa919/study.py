"""FIRE53: five source-checked cash, funding and operating mechanisms."""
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
RUN = 'research-41468a318fe14560a5a9fbc754ffa919'
OUT = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
SNAPSHOTS = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR = Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
BONDS = ('511010.SH', '511260.SH')
MODELS = {
    'cash_source_balance': ('历史实付现金来源均衡配置', 'FIRE52现金差选股及FIRE50资本权重的实质配置改进',
        'same cash-gap and paid-yield eligible top10; 50% stock sleeve weights inverse sqrt of past365 settled cash/current raw price, floor2.5% ceiling9% then normalize; equal-weight same names control, unrestricted cash-gap parent'),
    'payable_structure': ('供应商应付调整的负债扩张压力', 'FIRE52-05负债总扩张代理的结构改进',
        '(CFO-max(change total liabilities - max(change coalesced accounts payable,0),0))/assets; same-pool FIRE52 total-liability penalty parent and CFO/assets control; remainder is NOT interest debt'),
    'growth_conversion': ('营收增长同时兑现经营利润与现金', '独立经营增长机制',
        'positive adjacent-fiscal revenue growth >=5% prior revenue and both operating profit and CFO increments strictly positive; min percentile(delta operating profit/prior assets, delta CFO/prior assets) within common eligible pool; same-pool delta revenue/assets control and profit-only parent'),
    'payment_month_complement': ('最近一次实付月份跨公司互补代理', '独立组合现金时点机制',
        'within top60 cash-gap eligible names, greedy ten subject industry cap2 maximizing residual-score rank plus 0.25 bonus for an uncovered month of latest prior365 actually paid cash; same-pool pure cash-gap top10 control; high historical paid yield parent; reverse is anti-cash-gap diagnostic, not reverse month complement'),
    'capex_realization': ('上年资本投入后的资产与现金兑现', '灵活独立投资兑现机制',
        'prior annual capex>=1% prior assets; both current-minus-prior fixed assets and CFO strictly positive; min percentile(delta fixed assets/prior capex, delta CFO/prior capex), clipped [-3,3], common pool; current CFO-capex/assets control and fixed-asset-only parent'),
}
JOBS = [('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),
        ('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),
        ('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False),
        ('candidate_withdrawal','candidate',1.,1,True),('control_withdrawal','control',1.,1,True),
        ('candidate_withdrawal_cost','candidate',2.,1,True),('control_withdrawal_cost','control',2.,1,True),
        ('parent','parent',1.,1,False),('parent_cost','parent',2.,1,False),('parent_delay','parent',1.,2,False),
        ('parent_withdrawal','parent',1.,1,True),('parent_withdrawal_cost','parent',2.,1,True)]
FACTORS = {
    'cash_source_balance': {'candidate':('cash_gap_paid_pool',1), 'control':('cash_gap_paid_pool',1),
                            'parent':('cash_gap',1), 'reverse':('cash_gap_paid_pool',1)},
    'payable_structure': {'candidate':('payable_margin',1), 'control':('cash_assets_structure_pool',1),
                          'parent':('funding_margin_structure_pool',1), 'reverse':('payable_margin',-1)},
    'growth_conversion': {'candidate':('growth_conversion',1), 'control':('sales_growth_common',1),
                          'parent':('profit_growth_common',1), 'reverse':('growth_conversion',-1)},
    'payment_month_complement': {'candidate':('cash_gap_month_pool',1), 'control':('cash_gap_month_pool',1),
                            'parent':('paid_yield_month_pool',1), 'reverse':('cash_gap_month_pool',-1)},
    'capex_realization': {'candidate':('capex_realization',1), 'control':('fcf_capex_pool',1),
                         'parent':('asset_realization_pool',1), 'reverse':('capex_realization',-1)},
}


def ledger():
    return MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)


def designs():
    return [Experiment(item_id=f'FIRE53-{i:02}', lane='bank_fire_cashflow', round_number=53,
        mechanism=v[0], hypothesis=v[0]+'能否改善原提款约束下的净财富、分配到账或坏阶段风险。',
        falsifier='同池必要控制及真实Base的风险收益/提款财富/强卖若不改善，关闭当前实现；已暴露窗口不能晋级。',
        formula=v[2]+'; formation60, one-million CNY, real raw-price execution and unchanged withdrawal rules.',
        formula_key='bank_fire_cashflow:fire53:'+key+':v1',
        sources=('frozen annual same-fiscal financial statement', 'actually paid historical corporate actions including zero-cash share events',
                 'formation raw and adjusted price histories; native government ETF quotes and actions'),
        timing='annual report max announcement after next session, fiscal age<=550d; pay_date and share_available_date<formation; historical price through formation close; T+1/T+2',
        universe='admitted PIT mainboard, actual historical payout participation; only 511010/511260 government ETFs',
        comparison='969 sessions, 1m empty start; native candidate/control/reverse + five-role comparator + deployed daily Base five-role; normal,double-cost,T+2,withdrawal,double-cost withdrawal',
        historical_delta=v[1]+'; exact preceding evidence and distinct economic action in frozen plan; 2022-2025 exposed',
        holding_sessions=60, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.)
        for i,(key,v) in enumerate(MODELS.items(),1)]


def _previous(snapshot, table, fields, prefix):
    q = stocks.annual_source(snapshot, table, fields).copy()
    q[prefix+'_fiscal_end'] = q.end_date
    q.end_date = q.end_date + pd.DateOffset(years=1)
    return q.rename(columns={table+'_visible':prefix+'_visible',
                              **{field:prefix+'_'+field for field in fields}})


def _payment_features(frame, actions):
    """Use only past payments, translating each old share into current shares."""
    acts = pd.DataFrame(actions).drop_duplicates('event_id').copy()
    for c in ('record_date','pay_date','share_available_date'):
        acts[c] = pd.to_datetime(acts[c],errors='coerce')
    out = pd.DataFrame(index=frame.index, data={c:np.nan for c in
        ('paid_cash_3y','paid_yield_3y','paid_yield_1y','paid_growth')})
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    for day in days:
        g = frame[frame.formation_date.eq(day)]
        # Cash entitlement and the share denominator have separate clocks. A
        # future payment does not erase an already available share issuance.
        paid = acts[acts.cash_per_share.gt(0)&acts.pay_date.lt(day)].copy()
        issued = acts[acts.share_ratio.ne(0)&acts.share_available_date.lt(day)].copy()
        start3 = day-pd.DateOffset(years=3)
        recent = day-pd.Timedelta(days=365)
        earlier = day-pd.Timedelta(days=730)
        values = {}
        for code, cash_all in paid.groupby('ts_code',sort=False):
            cash = cash_all[cash_all.pay_date.ge(start3)]
            if cash.empty: continue
            share = issued[issued.ts_code.eq(code)]
            if (share.share_available_date.isna().any() or share.share_ratio.isna().any() or
                    share.share_ratio.le(-1).any() or cash.record_date.isna().any()):
                continue
            amounts=[]
            for e in cash.itertuples():
                # Cash is quoted on record-date shares. Include the same event's
                # share issuance if available after the record date, plus every
                # later zero-cash or cash-attached share issuance before formation.
                later = share[share.share_available_date.gt(e.record_date)]
                divisor = float((1+later.share_ratio).prod())
                if not np.isfinite(divisor) or divisor<=0: amounts=[]; break
                amounts.append((e.pay_date,float(e.cash_per_share)/divisor))
            if not amounts: continue
            total3=sum(x for _,x in amounts)
            one=sum(x for dt,x in amounts if dt>=recent)
            previous=sum(x for dt,x in amounts if earlier<=dt<recent)
            values[code]=(total3,one,previous)
        vals=g.ts_code.map(values)
        total=vals.map(lambda x:x[0] if isinstance(x,tuple) else np.nan).to_numpy()
        one=vals.map(lambda x:x[1] if isinstance(x,tuple) else np.nan).to_numpy()
        prev=vals.map(lambda x:x[2] if isinstance(x,tuple) else np.nan).to_numpy()
        price=g.close_price.to_numpy(dtype=float)
        good=np.isfinite(price)&(price>0)
        out.loc[g.index,'paid_cash_3y']=total
        out.loc[g.index,'paid_yield_3y']=np.where(good&(one>0),total/(3*price),np.nan)
        out.loc[g.index,'paid_yield_1y']=np.where(good&(one>0),one/price,np.nan)
        growth=np.full(len(g),np.nan)
        both=(one>0)&(prev>0)
        growth[both]=np.log(one[both]/prev[both])
        out.loc[g.index,'paid_growth']=growth
    return out.replace([np.inf,-np.inf],np.nan)


def features(a):
    f=a.feature_frame().copy()
    snap=a.context.snapshot('stocks')
    for table,fields,prefix in [
        ('balance_detail',['total_assets','acct_payable','accounts_pay','fix_assets'],'prior_balance'),
        ('indicator',['debt_to_assets'],'prior_indicator'),
        ('income_detail',['revenue','total_revenue','operate_profit'],'prior_income'),
        ('cashflow',['n_cashflow_act','c_pay_acq_const_fiolta'],'prior_cash')]:
        f=f.merge(_previous(snap,table,fields,prefix),on=['ts_code','end_date'],how='left',validate='many_to_one')
    valid=(f.formation_date-f.end_date).dt.days.between(0,550)&f.available_at.le(f.formation_date)
    assets=f.total_assets.where(f.total_assets.gt(0))
    prev_assets=f.prior_balance_total_assets.where(f.prior_balance_total_assets.gt(0))
    previous_seen=f[['prior_balance_visible','prior_indicator_visible','prior_income_visible','prior_cash_visible']].le(f.formation_date,axis=0)
    earnings=f.profit_dedt.where(f.profit_dedt.gt(1e6))
    f['cash_gap']=((f.n_cashflow_act-earnings)/assets).where(valid)
    pay=_payment_features(f,a.market.actions)
    for c in pay: f[c]=pay[c].where(valid)
    f['cash_gap_paid_pool']=f.cash_gap.where(f.paid_yield_1y.between(.005,.20))
    acts=pd.DataFrame(a.market.actions).drop_duplicates('event_id').copy()
    acts.pay_date=pd.to_datetime(acts.pay_date,errors='coerce')
    f['last_paid_month']=np.nan
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    for day in days:
        settled=acts[acts.cash_per_share.gt(0)&acts.pay_date.ge(day-pd.Timedelta(days=365))&acts.pay_date.lt(day)]
        latest=settled.sort_values('pay_date').drop_duplicates('ts_code',keep='last').set_index('ts_code').pay_date.dt.month
        mask=f.formation_date.eq(day)
        f.loc[mask,'last_paid_month']=f.loc[mask,'ts_code'].map(latest).to_numpy()
    f['cash_gap_month_pool']=f.cash_gap.where(f.last_paid_month.notna())
    f['paid_yield_month_pool']=f.paid_yield_1y.where(f.cash_gap_month_pool.notna())
    curr_liab=assets*f.debt_to_assets/100
    prev_liab=prev_assets*f.prior_indicator_debt_to_assets/100
    prior_ap=f.prior_balance_acct_payable.combine_first(f.prior_balance_accounts_pay)
    curr_ap=f.acct_payable.combine_first(f.accounts_pay)
    liability_change=curr_liab-prev_liab
    ap_change=curr_ap-prior_ap
    funding=valid&previous_seen[['prior_balance_visible','prior_indicator_visible']].all(axis=1)&f.n_cashflow_act.notna()
    funding&=f.debt_to_assets.gt(0)&f.prior_indicator_debt_to_assets.gt(0)&curr_ap.notna()&prior_ap.notna()
    f['payable_margin']=((f.n_cashflow_act-(liability_change-ap_change.clip(lower=0)).clip(lower=0))/assets).where(funding)
    f['funding_margin_structure_pool']=((f.n_cashflow_act-liability_change.clip(lower=0))/assets).where(funding)
    f['cash_assets_structure_pool']=(f.n_cashflow_act/assets).where(funding)
    prev_rev=f.prior_income_revenue.combine_first(f.prior_income_total_revenue)
    rev=f.revenue.combine_first(f.total_revenue)
    growth=valid&previous_seen[['prior_balance_visible','prior_income_visible','prior_cash_visible']].all(axis=1)
    growth&=prev_rev.gt(1e6)&rev.sub(prev_rev).ge(.05*prev_rev)
    growth&=f.operate_profit.notna()&f.prior_income_operate_profit.notna()&f.n_cashflow_act.notna()&f.prior_cash_n_cashflow_act.notna()
    sales=((rev-prev_rev)/prev_assets).where(growth)
    profit=((f.operate_profit-f.prior_income_operate_profit)/prev_assets).where(growth)
    cash=((f.n_cashflow_act-f.prior_cash_n_cashflow_act)/prev_assets).where(growth)
    growth&=profit.gt(0)&cash.gt(0)
    pair=pd.DataFrame({'profit':profit.where(growth),'cash':cash.where(growth)})
    ranks=pair.groupby(f.formation_date).rank(pct=True)
    f['growth_conversion']=ranks.min(axis=1).where(pair.notna().all(axis=1))
    f['sales_growth_common']=sales.where(f.growth_conversion.notna())
    f['profit_growth_common']=profit.where(f.growth_conversion.notna())
    prior_capex=f.prior_cash_c_pay_acq_const_fiolta
    capital=valid&previous_seen[['prior_balance_visible','prior_cash_visible']].all(axis=1)
    capital&=prev_assets.gt(0)&prior_capex.ge(.01*prev_assets)&f.fix_assets.gt(0)&f.prior_balance_fix_assets.gt(0)
    capital&=f.n_cashflow_act.notna()&f.prior_cash_n_cashflow_act.notna()&f.c_pay_acq_const_fiolta.notna()
    asset_real=((f.fix_assets-f.prior_balance_fix_assets)/prior_capex).clip(-3,3).where(capital)
    cash_real=((f.n_cashflow_act-f.prior_cash_n_cashflow_act)/prior_capex).clip(-3,3).where(capital)
    capital&=asset_real.gt(0)&cash_real.gt(0)
    capital_pair=pd.DataFrame({'asset':asset_real.where(capital),'cash':cash_real.where(capital)})
    capital_rank=capital_pair.groupby(f.formation_date).rank(pct=True)
    f['capex_realization']=capital_rank.min(axis=1).where(capital_pair.notna().all(axis=1))
    f['fcf_capex_pool']=((f.n_cashflow_act-f.c_pay_acq_const_fiolta)/assets).where(f.capex_realization.notna())
    f['asset_realization_pool']=asset_real.where(f.capex_realization.notna())
    for c in ('cash_gap','cash_gap_paid_pool','cash_gap_month_pool','paid_yield_month_pool','payable_margin',
              'funding_margin_structure_pool','cash_assets_structure_pool','growth_conversion','sales_growth_common',
              'profit_growth_common','capex_realization','fcf_capex_pool','asset_realization_pool'):
        f[c]=f[c].replace([np.inf,-np.inf],np.nan)
        assert f.loc[~valid,c].isna().all(),c
    return f


def bounded_cash_weights(yields):
    x=1/np.sqrt(np.asarray(yields,dtype=float))
    assert len(x)==10 and np.isfinite(x).all() and (x>0).all()
    lo,hi=0.,.5/min(x)
    for _ in range(80):
        mid=(lo+hi)/2
        if np.clip(mid*x,.025,.09).sum()>.5:hi=mid
        else:lo=mid
    w=np.clip(((lo+hi)/2)*x,.025,.09)
    assert abs(w.sum()-.5)<1e-9
    return w


def _month_complement_targets(f,day,template):
    g=f[f.formation_date.eq(day)]
    eligible=g.cash_gap_month_pool.notna()&g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)
    eligible&=g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)
    pool=g[eligible].copy()
    pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
    assert len(pool)>=40,(day,len(pool))
    pool['score']=stocks.residual_score(pool,pool.cash_gap_month_pool)
    pool=pool.sort_values(['score','ts_code'],ascending=[False,True]).head(60).copy()
    pool['rank_value']=1-np.arange(len(pool))/len(pool)
    selected=[];months=set();industries={}
    for _ in range(10):
        possible=pool[~pool.ts_code.isin(selected)&pool.industry.map(lambda z:industries.get(z,0)<2)]
        possible=possible.assign(objective=possible.rank_value+.25*(~possible.last_paid_month.isin(months)).astype(float))
        pick=possible.sort_values(['objective','ts_code'],ascending=[False,True]).iloc[0]
        selected.append(pick.ts_code);months.add(int(pick.last_paid_month));industries[pick.industry]=industries.get(pick.industry,0)+1
    stocks_rows=template[~template.ts_code.isin(BONDS)].iloc[:0].copy()
    rows=[]
    for code in selected:
        r=pool.loc[pool.ts_code.eq(code)].iloc[0]
        rows.append({'formation_date':day,'ts_code':code,'target_weight':.05,'available_at':r.available_at,
                     'industry':r.industry,'feature':r.cash_gap_month_pool,'beta120':r.beta120,
                     'circ_mv':r.circ_mv,'adv20':r.adv20})
    stocks_rows=pd.DataFrame(rows)
    bonds=template[template.ts_code.isin(BONDS)].copy()
    return pd.concat([stocks_rows,bonds],ignore_index=True),{'months':sorted(months),'top_pool':len(pool)}


def adapter():
    a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6))
    f=features(a)
    cache={};states={}
    def targets(key,direction):
        token=(key,direction)
        if token in cache:return cache[token]
        role={1:'candidate',0:'control',-1:'reverse',2:'parent'}[direction]
        factor,side=FACTORS[key][role]
        t,receipt=stocks.targets(f,a.lane,factor,direction=side,end=a.end)
        t=t.copy();records=[]
        for day,g in t.groupby('formation_date'):
            day=pd.Timestamp(day);mask=t.formation_date.eq(day);stockmask=mask&~t.ts_code.isin(BONDS)
            if key=='cash_source_balance' and role in ('candidate','reverse'):
                ff=f[f.formation_date.eq(day)].set_index('ts_code')
                cash=ff.loc[g.loc[~g.ts_code.isin(BONDS),'ts_code'],'paid_yield_1y'].to_numpy(dtype=float)
                w=bounded_cash_weights(cash)
                if role=='reverse':
                    # Reverse concentrates equity toward high historical cash yield.
                    w=bounded_cash_weights(1/cash)
                t.loc[stockmask,'target_weight']=w
                records.append({'date':str(day.date()),'weights':w.tolist(),'past_yield':cash.tolist()})
            elif key=='payment_month_complement' and role=='candidate':
                replacement,rec=_month_complement_targets(f,day,g)
                t=t.loc[~mask].copy()
                t=pd.concat([t,replacement],ignore_index=True)
                records.append({'date':str(day.date()),**rec})
            else:records.append({'date':str(day.date())})
            if key!='payment_month_complement' or role!='candidate':
                if not (key=='cash_source_balance' and role in ('candidate','reverse')):
                    t.loc[t.formation_date.eq(day)&~t.ts_code.isin(BONDS),'target_weight']=t.loc[t.formation_date.eq(day)&~t.ts_code.isin(BONDS),'target_weight']*.5/.75
                t.loc[t.formation_date.eq(day)&t.ts_code.eq(BONDS[0]),'target_weight']=.35
                t.loc[t.formation_date.eq(day)&t.ts_code.eq(BONDS[1]),'target_weight']=.15
            else:
                t.loc[t.formation_date.eq(day)&t.ts_code.eq(BONDS[0]),'target_weight']=.35
                t.loc[t.formation_date.eq(day)&t.ts_code.eq(BONDS[1]),'target_weight']=.15
        t=t.sort_values(['formation_date','ts_code']).reset_index(drop=True)
        receipt=receipt.copy();receipt['economic_policy']='formation60'
        details={'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60',
                 'implementation':{'version':2,'signal_start':str(pd.Timestamp(receipt.formation_date.min()).date()),
                 'required_instruments':list(BONDS),'participation':{c:'holding' for c in BONDS}}}
        states[f'{key}:{role}']=records;cache[token]=(t,details)
        return cache[token]
    a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS
    a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
    a.source_frame=f;a.state_receipts=states
    a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
        'models':MODELS,'scope':'million/formation60; 50% stocks/35% 511010/15% 511260; exposed window'}
    return a


def freeze():
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==53 and task['round_scope']
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in designs()],
        'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
        'source_probe':reference(OUT/'source-probe.json'),'returns_observed':False})
    print('FIRE53 formulas, code and source inventory frozen before targets/accounts',flush=True)


def prepare():
    l=ledger();a=adapter();mandate=read_json(OUT/'mandate.json');proof={};f=a.source_frame
    stock_rows=f[['formation_date','ts_code','end_date','available_at','prior_balance_visible','prior_indicator_visible','prior_income_visible','prior_cash_visible']]
    for e,k in zip(a.specs,a.keys):
        pairs={role:a.targets(k,d) for role,d in a.target_directions.items()}
        checks={role:a.preflight(*v) for role,v in pairs.items()}
        impl={role:prepare_check(a,*v,a.evaluation_sessions,mandate['constraints']) for role,v in pairs.items()}
        wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for role,(t,_) in pairs.items()}
        diff={role:int(wide['candidate'].sub(wide[role],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
              for role in ('control','parent','reverse')}
        assert diff['control']>0 and diff['parent']>0,(e.item_id,diff)
        source={}
        for role,(t,_) in pairs.items():
            chosen=t[~t.ts_code.isin(BONDS)][['formation_date','ts_code']].merge(stock_rows,on=['formation_date','ts_code'],validate='one_to_one')
            age=(chosen.formation_date-chosen.end_date).dt.days
            assert len(chosen)==170 and age.between(0,550).all() and chosen.available_at.le(chosen.formation_date).all()
            if k in ('payable_structure','growth_conversion','capex_realization') and role!='parent' or k=='payable_structure':
                assert chosen.prior_balance_visible.le(chosen.formation_date).all()
            source[role]={'stock_targets':len(chosen),'max_age_days':int(age.max()),'stale_or_future':0}
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,
            'target_source_age':source,'formation_states':{role:a.state_receipts[f'{k}:{role}'] for role in pairs},'returns_observed':False}
        print(e.item_id,'source/target/implementation',diff,flush=True)
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    ff=f[f.formation_date.isin(days)]
    counts={c:int(ff[c].notna().sum()) for c in ('cash_gap_paid_pool','payable_margin','growth_conversion','cash_gap_month_pool','capex_realization')}
    cards={e.item_id:{'classification':'variant' if i<2 else 'new','parent_mechanism':MODELS[k][0],
        'history_refs':[reference(REPORT/'plan.md'),reference(ROOT/'reports/research-18e5eaa2bab84e6891066c45788a132e/README.md')],
        'source_status':'available','coverage':'969 sessions/17 formation decisions; source coverage in availability; current-vintage PIT unresolved',
        'publication_frequency':'annual fiscal statements and actual settled cash; formation60',
        'effective_events':proof[e.item_id]['target_interventions']['control'],
        'effective_event_unit':'formation target difference from registered same-cohort control, not fills/releases/power',
        'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
        'reason':'source/formula/control frozen before account returns; window exposed','next_step':'native comparison and immediate first review'}
        for i,(e,k) in enumerate(zip(a.specs,a.keys))}
    RunStore(OUT).freeze('availability.json',{'feature_counts':counts,'formation_rows':len(ff),
        'source_probe_ref':reference(OUT/'source-probe.json'),'returns_observed':False})
    RunStore(OUT).freeze('target-preflight.json',proof)
    RunStore(OUT).freeze('feasibility.json',cards)
    print('Five target and feasibility checks frozen without account returns',flush=True)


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
    print('FIRE53 seven-step representative delivery passed',flush=True)


def execute(limit):
    l=ledger();a=adapter()
    with session_scope(l):result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('FIRE53 completed comparisons',len(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','representative','execute']);p.add_argument('--limit',type=int)
    args=p.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()




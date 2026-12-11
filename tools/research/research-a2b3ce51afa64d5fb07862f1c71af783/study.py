"""FIRE55: five frozen, native portfolio actions on the one-million-CNY cohort."""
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
RUN = 'research-a2b3ce51afa64d5fb07862f1c71af783'
OUT = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
SNAPSHOTS = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR = Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
BONDS = ('511010.SH', '511260.SH')
MODELS = {
    'income_price_sleeves': ('现金收入与价格收益分工的双袖组合',
        'FIRE54-05把每只股票的现金率和价格动量同时设为底线，输单独动量4.751pp；本次让两组股票各承担一项任务，不再要求同一股票同时胜两项。',
        'common positive past365 paid-cash and formation 120-to-20-session momentum pool; select five paid-yield names then five distinct momentum names, industry cap2 and 5% each; joint minrank control and pure momentum parent'),
    'liability_risk_budget': ('已知支出缺口驱动股票风险预算',
        'FIRE54-02额外现金目标在真实债券整手路径中产生22日储备不足；静态目标不能保证未来现金。本次用已知三个月账单与历史已付现金代理决定承担多少股票价格风险，把未覆盖比例对应的股票预算转给合法国债，而非声称留现保证。',
        'same FIRE53-05 ten-stock list; historical same-month paid-cash proxy / known next-three-month due clipped [0,1] sets equity budget 20%+30%*coverage, remainder to 511260; fixed35% equity same-list control, FIRE54-02 dynamic-extra-cash parent'),
    'cashflow_shock_screen': ('历史已付现金发行人的经营现金骤降筛除',
        'FIRE54-04的覆盖比在166/170顶部入选处饱和且实际到账少；本次检验发行人年度现金流急降这个离散坏状态是否该排除，不把覆盖比截断当连续梯度。',
        'nonfinancial paid-cash positive pool with current/prior visible CFO and current capex, both CFO positive; candidate excludes current CFO below 70% prior CFO then ranks paid yield; identical broad pool paid-yield control and FCF/assets parent'),
    'market_breadth_budget': ('已知市场广度驱动股票风险预算',
        'FIRE52-02共同亏损预算和FIRE52-04债券回撤触发未取得充分增量；本次用形成日可见的全池价格动量广度控制股票投入，直接检验价格风险状态而非重复债券回撤。',
        'same FIRE53-05 stock list; among legal PIT/liquid mainboard pool fraction with positive 120-to-20-session momentum b; equity weight 25%+50%*b, remainder to 511260; fixed50% same-list control and fixed25% same-list parent'),
    'bond_variance_budget': ('国债双载体的已知波动风险分担',
        'FIRE52-04债券回撤状态仅一次翻转，不能证明防守腿择时；本次以形成日前60会话两只合法国债已知日收益波动反比分担50%国债预算，关注可实现提款资产的价格风险。',
        'same FIRE53-05 stock list at fixed50%; 61 formation-and-prior trading-session raw closes yield 60 log price returns, their sample standard deviations set inverse-vol bond weights with 5% floor each; fixed35/15 control and fixed45/5 parent; price-only proxy, not total-return risk'),
}
JOBS = [('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),
        ('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),
        ('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False),
        ('candidate_withdrawal','candidate',1.,1,True),('control_withdrawal','control',1.,1,True),
        ('candidate_withdrawal_cost','candidate',2.,1,True),('control_withdrawal_cost','control',2.,1,True),
        ('parent','parent',1.,1,False),('parent_cost','parent',2.,1,False),('parent_delay','parent',1.,2,False),
        ('parent_withdrawal','parent',1.,1,True),('parent_withdrawal_cost','parent',2.,1,True)]
FACTORS = {
    'income_price_sleeves': {'candidate':('paid_price_common',1), 'control':('cash_price_minrank',1),
                             'parent':('momentum_price_common',1), 'reverse':('paid_price_common',-1)},
    'liability_risk_budget': {'candidate':('capex_realization',1), 'control':('capex_realization',1),
                              'parent':('capex_realization',1), 'reverse':('capex_realization',1)},
    'cashflow_shock_screen': {'candidate':('cashflow_shock_paid',1), 'control':('cashflow_shock_control',1),
                              'parent':('cashflow_shock_fcf',1), 'reverse':('cashflow_shock_paid',-1)},
    'market_breadth_budget': {'candidate':('capex_realization',1), 'control':('capex_realization',1),
                              'parent':('capex_realization',1), 'reverse':('capex_realization',1)},
    'bond_variance_budget': {'candidate':('capex_realization',1), 'control':('capex_realization',1),
                             'parent':('capex_realization',1), 'reverse':('capex_realization',1)},
}


def ledger():
    return MySQLResearchLedger('bank_fire_cashflow', workspace=ROOT)


def designs():
    return [Experiment(item_id=f'FIRE55-{i:02}', lane='bank_fire_cashflow', round_number=55,
        mechanism=v[0], hypothesis=v[0]+'能否改善原提款约束下的净财富、分配到账或坏阶段风险。',
        falsifier='同池必要控制及真实Base的风险收益/提款财富/强卖若不改善，关闭当前实现；已暴露窗口不能晋级。',
        formula=v[2]+'; formation60, one-million CNY, real raw-price execution and unchanged withdrawal rules.',
        formula_key='bank_fire_cashflow:fire55:'+key+':v1',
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
        ('paid_cash_3y','paid_cash_1y','paid_cash_prior_1y','paid_yield_3y','paid_yield_1y','paid_growth')})
    profiles={}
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
            price=g.loc[g.ts_code.eq(code),'close_price']
            if len(price)==1 and np.isfinite(price.iloc[0]) and price.iloc[0]>0:
                profile=np.zeros(12,dtype=float)
                for dt,amount in amounts:
                    if dt>=recent: profile[dt.month-1]+=amount/float(price.iloc[0])
                profiles[(pd.Timestamp(day),code)]=profile
        vals=g.ts_code.map(values)
        total=vals.map(lambda x:x[0] if isinstance(x,tuple) else np.nan).to_numpy()
        one=vals.map(lambda x:x[1] if isinstance(x,tuple) else np.nan).to_numpy()
        prev=vals.map(lambda x:x[2] if isinstance(x,tuple) else np.nan).to_numpy()
        price=g.close_price.to_numpy(dtype=float)
        good=np.isfinite(price)&(price>0)
        out.loc[g.index,'paid_cash_3y']=total
        out.loc[g.index,'paid_cash_1y']=one
        out.loc[g.index,'paid_cash_prior_1y']=prev
        out.loc[g.index,'paid_yield_3y']=np.where(good&(one>0),total/(3*price),np.nan)
        out.loc[g.index,'paid_yield_1y']=np.where(good&(one>0),one/price,np.nan)
        growth=np.full(len(g),np.nan)
        both=(one>0)&(prev>0)
        growth[both]=np.log(one[both]/prev[both])
        out.loc[g.index,'paid_growth']=growth
    return out.replace([np.inf,-np.inf],np.nan),profiles


def features(a):
    f=a.feature_frame().copy()
    snap=a.context.snapshot('stocks')
    extra=snap.table('formation_features')[['ts_code','formation_date','total_mv','momentum']].copy()
    extra.formation_date=pd.to_datetime(extra.formation_date)
    f=f.merge(extra,on=['ts_code','formation_date'],how='left',validate='one_to_one')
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
    pay,profiles=_payment_features(f,a.market.actions)
    a.cash_profiles=profiles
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
    f['cash_gap_amount_pool']=f.cash_gap_month_pool.where(f.paid_yield_1y.notna())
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
    both=f.paid_cash_1y.gt(0)&f.paid_cash_prior_1y.gt(0)&f.close_price.gt(0)&valid
    f['paid_floor_common']=(f[['paid_cash_1y','paid_cash_prior_1y']].min(axis=1)/f.close_price).where(both)
    f['paid_recent_common']=f.paid_yield_1y.where(both)
    f['paid_mean_common']=((f.paid_cash_1y+f.paid_cash_prior_1y)/(2*f.close_price)).where(both)
    # total_mv is in 10,000 CNY; dividing market value by raw price gives
    # current implied total shares. Past cash is already share-adjusted.
    implied_shares=f.total_mv*10000/f.close_price.where(f.close_price.gt(0))
    issuer_paid=implied_shares*f.paid_cash_1y
    fcf=f.n_cashflow_act-f.c_pay_acq_const_fiolta
    funded=valid&f.cashflow_visible.le(f.formation_date)&f.total_mv.gt(0)&issuer_paid.gt(0)
    funded&=f.n_cashflow_act.notna()&f.c_pay_acq_const_fiolta.notna()&assets.notna()
    funded&=~f.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')
    f['funding_coverage']=(fcf/issuer_paid).clip(-5,5).where(funded)
    f['paid_funding_common']=f.paid_yield_1y.where(funded)
    f['fcf_funding_common']=(fcf/assets).where(funded)
    shock_pool=(valid & f.paid_yield_1y.gt(0) & f.cashflow_visible.le(f.formation_date)
                & f.prior_cash_visible.le(f.formation_date)
                & f.n_cashflow_act.gt(0) & f.prior_cash_n_cashflow_act.gt(0)
                & f.c_pay_acq_const_fiolta.notna() & assets.notna()
                & ~f.industry_name.fillna('').str.contains('银行|证券|保险|多元金融'))
    cfo_ratio=f.n_cashflow_act/f.prior_cash_n_cashflow_act.where(f.prior_cash_n_cashflow_act.gt(0))
    f['cashflow_shock_paid']=f.paid_yield_1y.where(shock_pool & cfo_ratio.ge(.7))
    f['cashflow_shock_control']=f.paid_yield_1y.where(shock_pool)
    f['cashflow_shock_fcf']=(fcf/assets).where(shock_pool)
    price_pool=valid&f.paid_yield_1y.gt(0)&f.momentum.notna()
    pair=pd.DataFrame({'paid':f.paid_yield_1y.where(price_pool),'momentum':f.momentum.where(price_pool)})
    ranks=pair.groupby(f.formation_date).rank(pct=True)
    f['cash_price_minrank']=ranks.min(axis=1).where(pair.notna().all(axis=1))
    f['paid_price_common']=f.paid_yield_1y.where(price_pool)
    f['momentum_price_common']=f.momentum.where(price_pool)
    for c in ('cash_gap','cash_gap_paid_pool','cash_gap_month_pool','cash_gap_amount_pool','paid_yield_month_pool','payable_margin',
              'funding_margin_structure_pool','cash_assets_structure_pool','growth_conversion','sales_growth_common',
              'profit_growth_common','capex_realization','fcf_capex_pool','asset_realization_pool',
              'paid_floor_common','paid_recent_common','paid_mean_common','funding_coverage','paid_funding_common',
              'fcf_funding_common','cash_price_minrank','paid_price_common','momentum_price_common',
              'cashflow_shock_paid','cashflow_shock_control','cashflow_shock_fcf'):
        f[c]=f[c].replace([np.inf,-np.inf],np.nan)
        assert f.loc[~valid,c].isna().all(),c
    return f


def _month_complement_targets(f,day,template):
    g=f[f.formation_date.eq(day)]
    eligible=g.cash_gap_amount_pool.notna()&g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)
    eligible&=g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)
    pool=g[eligible].copy()
    pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
    assert len(pool)>=40,(day,len(pool))
    pool['score']=stocks.residual_score(pool,pool.cash_gap_amount_pool)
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
                     'industry':r.industry,'feature':r.cash_gap_amount_pool,'beta120':r.beta120,
                     'circ_mv':r.circ_mv,'adv20':r.adv20})
    stocks_rows=pd.DataFrame(rows)
    bonds=template[template.ts_code.isin(BONDS)].copy()
    return pd.concat([stocks_rows,bonds],ignore_index=True),{'months':sorted(months),'top_pool':len(pool)}


def _monthly_dispersion(profile):
    """Concave amount-aware score; 1% account yield is fixed scale, not forecast."""
    return float(.02*np.sqrt(np.maximum(profile,0)/.01).sum())


def _month_cash_targets(f,profiles,day,template,with_dispersion):
    g=f[f.formation_date.eq(day)]
    eligible=g.cash_gap_amount_pool.notna()&g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)
    eligible&=g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)
    pool=g[eligible].copy()
    pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
    assert len(pool)>=40,(day,len(pool))
    pool['score']=stocks.residual_score(pool,pool.cash_gap_amount_pool)
    pool=pool.sort_values(['score','ts_code'],ascending=[False,True]).head(60).copy()
    pool['rank_value']=1-np.arange(len(pool))/len(pool)
    selected=[];industries={};monthly=np.zeros(12,dtype=float);marginals=[]
    for _ in range(10):
        possible=pool[~pool.ts_code.isin(selected)&pool.industry.map(lambda z:industries.get(z,0)<2)]
        scores=[]
        for r in possible.itertuples():
            projected=monthly+.05*profiles[(day,r.ts_code)]
            dispersion=_monthly_dispersion(projected) if with_dispersion else 0.
            scores.append((float(r.rank_value+10*(dispersion+.25*projected.sum())),r.ts_code))
        _,code=sorted(scores,key=lambda x:(-x[0],x[1]))[0]
        pick=possible.loc[possible.ts_code.eq(code)].iloc[0]
        selected.append(code);industries[pick.industry]=industries.get(pick.industry,0)+1
        prior_dispersion=_monthly_dispersion(monthly)
        monthly+=.05*profiles[(day,code)]
        marginals.append({'code':code,'dispersion_gain':float(_monthly_dispersion(monthly)-prior_dispersion),
                          'annual_yield_gain':float(.05*profiles[(day,code)].sum())})
    rows=[]
    for code in selected:
        r=pool.loc[pool.ts_code.eq(code)].iloc[0]
        rows.append({'formation_date':day,'ts_code':code,'target_weight':.05,'available_at':r.available_at,
                     'industry':r.industry,'feature':r.cash_gap_amount_pool,'beta120':r.beta120,
                     'circ_mv':r.circ_mv,'adv20':r.adv20})
    bonds=template[template.ts_code.isin(BONDS)].copy()
    return pd.concat([pd.DataFrame(rows),bonds],ignore_index=True),{
        'historical_monthly_dispersion_score':_monthly_dispersion(monthly),
        'positive_historical_payment_months':int(np.count_nonzero(monthly>0)),
        'historical_annual_yield_on_total_capital':float(monthly.sum()),'top_pool':len(pool),
        'dispersion_term_enabled':with_dispersion,'greedy_marginals':marginals}


def _runway_holdback(profiles,day,stock_codes):
    horizon=[pd.Timestamp(day)+pd.DateOffset(months=i) for i in (1,2,3)]
    due=sum(1e6*.04*(1.02**max(0,m.year-2022))/12 for m in horizon)
    missing=[code for code in stock_codes if (day,code) not in profiles]
    forecast=1e6*.05*sum(float(profiles.get((day,code),np.zeros(12))[m.month-1])
                         for code in stock_codes for m in horizon)
    # The native account already subtracts its 80,000 CNY reserve before
    # multiplying target weights. Only the prospective *extra* is held back.
    holdback=max(0.,due-min(forecast,due))/(1e6-80000)
    assert 0.<=holdback<.02
    return float(holdback),{'next_three_months':[str(m.date()) for m in horizon],
                            'known_due_cny':float(due),'historical_same_month_stock_cash_proxy_cny':float(forecast),
                            'missing_usable_payment_profile_count':len(missing),
                            'missing_usable_payment_profile_codes':missing}


def _income_price_sleeves(frame,day,template,reverse=False):
    """Give cash income and price appreciation separate five-name assignments."""
    g=frame[frame.formation_date.eq(day)]
    eligible=(g.paid_price_common.notna() & g.momentum_price_common.notna()
              & g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)
              & g.circ_mv.gt(0) & g.adv20.gt(1e7) & g.payout.gt(0))
    pool=g[eligible].copy()
    pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
    assert len(pool)>=40,(day,len(pool))
    pool['income_score']=stocks.residual_score(pool,pool.paid_price_common)
    pool['price_score']=stocks.residual_score(pool,pool.momentum_price_common)
    selected=[];industries={};assignments=[]
    for sleeve,score in [('income','income_score'),('price','price_score')]:
        eligible_pool=pool.sort_values([score,'ts_code'],ascending=[bool(reverse),True])
        for r in eligible_pool.itertuples():
            if r.ts_code in selected or industries.get(r.industry,0)>=2:continue
            selected.append(r.ts_code);industries[r.industry]=industries.get(r.industry,0)+1
            assignments.append({'code':r.ts_code,'sleeve':sleeve,
                                'income_score':float(r.income_score),'price_score':float(r.price_score)})
            if sum(x['sleeve']==sleeve for x in assignments)==5:break
    assert len(selected)==10,(day,len(selected))
    rows=[]
    for code in selected:
        r=pool.loc[pool.ts_code.eq(code)].iloc[0]
        rows.append({'formation_date':day,'ts_code':code,'target_weight':.05,
                     'available_at':r.available_at,'industry':r.industry,'feature':r.paid_price_common,
                     'beta120':r.beta120,'circ_mv':r.circ_mv,'adv20':r.adv20})
    bonds=template[template.ts_code.isin(BONDS)].copy()
    return pd.concat([pd.DataFrame(rows),bonds],ignore_index=True),{
        'source_qualified':len(pool),'assignments':assignments}


def _bond_variance_weights(market,day):
    dates=market.calendar[market.calendar<=day]
    dates=dates[-61:]
    assert len(dates)==61,(day,len(dates))
    vols={}
    for code in BONDS:
        price=np.array([market.quote(d,code)['close'] for d in dates],dtype=float)
        assert np.isfinite(price).all() and (price>0).all(),(day,code)
        returns=np.diff(np.log(price))
        vols[code]=float(np.std(returns,ddof=1))
    inv={c:1/max(vols[c],1e-4) for c in BONDS}
    weight1=float(np.clip(.5*inv[BONDS[0]]/sum(inv.values()),.05,.45))
    return weight1,.5-weight1,{'lookback_sessions':60,'realized_daily_logreturn_vol':vols}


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
        for day,g in list(t.groupby('formation_date')):
            day=pd.Timestamp(day);mask=t.formation_date.eq(day)
            state={'date':str(day.date()),'role':role}
            if key=='income_price_sleeves' and role in ('candidate','reverse'):
                replacement,detail=_income_price_sleeves(f,day,g,reverse=role=='reverse')
                t=pd.concat([t.loc[~mask],replacement],ignore_index=True)
                state.update(detail)
            else:
                t.loc[mask&~t.ts_code.isin(BONDS),'target_weight']*=.5/.75
            if key=='liability_risk_budget':
                codes=g.loc[~g.ts_code.isin(BONDS),'ts_code'].tolist()
                _,detail=_runway_holdback(a.cash_profiles,day,codes)
                due=detail['known_due_cny'];forecast=detail['historical_same_month_stock_cash_proxy_cny']
                coverage=float(np.clip(forecast/due,0,1)) if due>0 else 1.
                if role=='candidate':equity=.2+.3*coverage
                elif role=='control':equity=.35
                elif role=='reverse':equity=.5-.3*coverage
                else:equity=.5
                holdback=max(0.,due-min(forecast,due))/920000 if role=='parent' else 0.
                state.update(detail);state.update({'historical_cash_coverage_proxy':coverage,
                                                     'equity_budget':equity,'parent_cash_holdback':holdback})
                t.loc[t.formation_date.eq(day)&~t.ts_code.isin(BONDS),'target_weight']=equity/10
                bond1=.35;bond2=1-equity-bond1-holdback
            elif key=='market_breadth_budget':
                pool=f[f.formation_date.eq(day)]
                valid=(pool.momentum.notna() & pool[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)
                       & pool.circ_mv.gt(0) & pool.adv20.gt(1e7) & pool.payout.gt(0))
                broad=pool[valid]
                assert len(broad)>=40
                breadth=float(broad.momentum.gt(0).mean())
                equity={"candidate":.25+.35*breadth,"control":.5,
                        "parent":.25,"reverse":.6-.35*breadth}[role]
                state.update({'breadth_positive_fraction':breadth,'breadth_pool_count':len(broad),
                              'equity_budget':equity})
                t.loc[t.formation_date.eq(day)&~t.ts_code.isin(BONDS),'target_weight']=equity/10
                bond1=.35;bond2=1-equity-bond1
            elif key=='bond_variance_budget':
                v1,v2,detail=_bond_variance_weights(a.market,day)
                bond1,bond2=({'candidate':(v1,v2),'control':(.35,.15),
                              'parent':(.45,.05),'reverse':(v2,v1)}[role])
                state.update(detail);state.update({'bond1_weight':bond1,'bond2_weight':bond2})
            else:bond1,bond2=.35,.15
            mask=t.formation_date.eq(day)
            t.loc[mask&t.ts_code.eq(BONDS[0]),'target_weight']=bond1
            t.loc[mask&t.ts_code.eq(BONDS[1]),'target_weight']=bond2
            records.append(state)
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
        'models':MODELS,'scope':'million/formation60; candidate-specific stock/bond risk budgets stated in frozen plan; exposed window'}
    return a


def freeze():
    l=ledger();l._preflight(l.status()['state']);task,_,_=load_session(l)
    assert task['run_id']==RUN and task['round_number']==55 and task['round_scope']
    assert task['previous_completed_run_id']=='research-72edbcb2e5f447c7aa50f53de44eb71e'
    assert task['reference_inheritance']['status']=='inherited'
    RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in designs()],
        'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),
        'source_probe':reference(OUT/'source-probe.json'),
        'bond_source_probe':reference(OUT/'bond-source-probe.json'),'returns_observed':False})
    print('FIRE55 formulas, code and source inventory frozen before targets/accounts',flush=True)


def prepare():
    l=ledger();a=adapter();mandate=read_json(OUT/'mandate.json');proof={};f=a.source_frame
    stock_rows=f[['formation_date','ts_code','end_date','available_at','cashflow_visible',
                  'prior_balance_visible','prior_cash_visible','industry_name']]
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
            if k=='cashflow_shock_screen':
                assert chosen.cashflow_visible.le(chosen.formation_date).all()
                assert chosen.prior_cash_visible.le(chosen.formation_date).all()
                assert not chosen.industry_name.fillna('').str.contains('银行|证券|保险|多元金融').any()
            source[role]={'stock_targets':len(chosen),'max_age_days':int(age.max()),'stale_or_future':0}
        proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':diff,
            'target_source_age':source,'formation_states':{role:a.state_receipts[f'{k}:{role}'] for role in pairs},'returns_observed':False}
        print(e.item_id,'source/target/implementation',diff,flush=True)
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    ff=f[f.formation_date.isin(days)]
    counts={c:int(ff[c].notna().sum()) for c in ('capex_realization','paid_price_common','momentum_price_common',
            'cash_price_minrank','cashflow_shock_paid','cashflow_shock_control','cashflow_shock_fcf')}
    cards={e.item_id:{'classification':'variant' if i in (0,1,2) else 'new','parent_mechanism':MODELS[k][0],
        'history_refs':[reference(REPORT/'plan.md'),reference(ROOT/'reports/research-72edbcb2e5f447c7aa50f53de44eb71e/README.md'),
                        reference(ROOT/'reports/research-41468a318fe14560a5a9fbc754ffa919/README.md')],
        'source_status':'available','coverage':'969 sessions/17 formation decisions; source coverage in availability; current-vintage PIT unresolved',
        'publication_frequency':'annual fiscal statements and actual settled cash/formation price; formation60',
        'effective_events':proof[e.item_id]['target_interventions']['control'],
        'effective_event_unit':'formation target difference from registered same-cohort control, not fills/releases/power',
        'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical',
        'reason':'source/formula/control frozen before account returns; window exposed','next_step':'native comparison and immediate first review'}
        for i,(e,k) in enumerate(zip(a.specs,a.keys))}
    RunStore(OUT).freeze('availability.json',{'feature_counts':counts,'formation_rows':len(ff),
        'source_probe_ref':reference(OUT/'source-probe.json'),
        'bond_source_probe_ref':reference(OUT/'bond-source-probe.json'),'returns_observed':False})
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
    print('FIRE55 seven-step representative delivery passed',flush=True)


def execute(limit):
    l=ledger();a=adapter()
    with session_scope(l):result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
    print('FIRE55 completed comparisons',len(result),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','representative','execute']);p.add_argument('--limit',type=int)
    args=p.parse_args()
    execute(args.limit) if args.action=='execute' else globals()[args.action]()




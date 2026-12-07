from __future__ import annotations
import numpy as np
import pandas as pd
from quant_research.core.experiment import EvidenceError
from quant_research.core.admission import DecisionClock
from quant_research.adapters.storage import Snapshot


def annual_source(snapshot, name, fields):
    f=snapshot.table(name).copy()
    for c in ['ann_date','f_ann_date','end_date']:
        if c in f: f[c]=pd.to_datetime(f[c],errors='coerce')
    f=f[f.end_date.dt.month.eq(12)&f.end_date.dt.day.eq(31)]
    if 'report_type' in f: f=f[f.report_type.astype(str).eq('1')]
    f['visible']=f[['ann_date']+(['f_ann_date'] if 'f_ann_date' in f else [])].max(axis=1)
    # Current-vintage revisions remain a declared limitation. Never silently pick
    # a stale row when the same fiscal report has a later announced revision.
    f=f.dropna(subset=['visible']).sort_values(['ts_code','end_date','visible','update_flag'] if 'update_flag' in f else ['ts_code','end_date','visible'])
    f=f.drop_duplicates(['ts_code','end_date'],keep='last')
    return f[['ts_code','end_date','visible']+fields].rename(columns={'visible':name+'_visible'})


def build(snapshot:Snapshot, calendar):
    specs={
        'balance_detail':['total_assets','accounts_receiv','inventories','contract_liab','adv_receipts','notes_payable','acct_payable','accounts_pay','fix_assets','cip','intan_assets'],
        'income_detail':['revenue','total_revenue','operate_profit','n_income_attr_p','oper_cost','total_cogs','rd_exp'],
        'income':['n_income'],
        'cashflow':['n_cashflow_act','c_pay_acq_const_fiolta'],
        'indicator':['debt_to_assets'],
        'eps_supplement':['profit_dedt'],
    }
    # Annual, same-fiscal-period joins prevent mixing an old balance with a new
    # income statement. Each mechanism keeps its own null mask after the join.
    reports=None
    for name,fields in specs.items():
        table=annual_source(snapshot,name,fields)
        reports=table if reports is None else reports.merge(table,on=['ts_code','end_date'],how='outer',validate='one_to_one')
    visible_cols=[c for c in reports if c.endswith('_visible')]
    reports['source_ann_date']=reports[visible_cols].max(axis=1)
    reports['available_at']=DecisionClock().next_available_session(reports.source_ann_date, calendar)
    reports=reports.dropna(subset=['available_at'])
    # On a release day use the newest fiscal year now visible, never a late
    # correction to an older annual statement as the latest economic state.
    reports=reports.sort_values(['ts_code','available_at','end_date'])
    reports=reports[reports.groupby('ts_code').end_date.cummax().eq(reports.end_date)]
    f=snapshot.table('formation_features').copy()
    f.formation_date=pd.to_datetime(f.formation_date)
    keep=['ts_code','formation_date','industry','industry_name','circ_mv','adv20','beta120','vol120','turnover_rate','pit_name','listed_date','payout','close_price']
    keep += [c for c in ('industry_known_at','industry_vintage','factor_known_at') if c in f]
    f=f.loc[visible_features(f), keep]
    # Backward asof takes the last same-day row. Keep the newest fiscal period
    # last explicitly; sorting only availability can scramble these ties.
    reports=reports.sort_values(['available_at','ts_code','end_date'],kind='stable')
    joined=pd.merge_asof(f.sort_values('formation_date'),reports,by='ts_code',left_on='formation_date',right_on='available_at',direction='backward')
    if (joined.available_at>joined.formation_date).any(): raise EvidenceError('timing','financial report from future')
    # A missing fiscal year expires after 550 calendar days; missing inputs remain missing.
    valid=(joined.formation_date-joined.end_date).dt.days.le(550)
    a=joined.total_assets.where(joined.total_assets>0)
    revenue=joined.revenue.combine_first(joined.total_revenue).where(lambda x:x>0)
    # Schema rename across accounting standards: coalesce, never add duplicates.
    payable=joined.acct_payable.combine_first(joined.accounts_pay)
    customer=joined.contract_liab.combine_first(joined.adv_receipts)
    features={
        'receivables_quality':-joined.accounts_receiv/a,
        'supplier_credit':payable/a,
        'customer_funding':customer/a,
        'research_productivity':joined.operate_profit/revenue*joined.rd_exp/revenue,
        'pricing_power':(revenue-joined.oper_cost)/revenue,
        'overhead_discipline':-(joined.total_cogs-joined.oper_cost)/revenue,
        'minority_leakage':joined.n_income_attr_p/joined.n_income.where(joined.n_income>1e6),
        'recurring_earnings':joined.profit_dedt/joined.n_income_attr_p.abs().where(joined.n_income_attr_p.abs()>1e6),
        'balance_resilience':-joined.debt_to_assets,
        'construction_execution':-joined.cip/(joined.fix_assets+joined.cip).where(lambda x:x>0),
        'asset_productivity':revenue/a,
        'intangible_fragility':-joined.intan_assets/a,
        'self_funded_capex':(joined.n_cashflow_act-joined.c_pay_acq_const_fiolta)/a,
        'cash_distribution':joined.n_cashflow_act/(joined.circ_mv*10000),
        'inventory_commitment':-joined.inventories/a,
    }
    for key,value in features.items(): joined[key]=value.where(valid).replace([np.inf,-np.inf],np.nan)
    return joined.sort_values(['formation_date','ts_code']).reset_index(drop=True)


def residual_score(g, value):
    # Rank-transform avoids one extreme accounting denominator setting every
    # portfolio. Industry demeaning plus observed risk controls is cross-sectional.
    y=value.rank(pct=True)-.5
    y=y-y.groupby(g.industry).transform('mean')
    x=pd.DataFrame({'size':np.log(g.circ_mv),'liquidity':np.log(g.adv20),'beta':g.beta120,'vol':g.vol120})
    x=x.apply(lambda c:(c-c.mean())/max(c.std(),1e-9))
    x=x-x.groupby(g.industry).transform('mean')
    coefficients=np.linalg.lstsq(x.to_numpy(),y.to_numpy(),rcond=None)[0]
    return y-pd.Series(x.to_numpy()@coefficients,index=g.index)


def visible_features(frame):
    """Apply the information cutoff before any cross-sectional rank or fit."""
    valid = pd.Series(True, index=frame.index)
    for field in ('listed_date', 'available_at', 'factor_known_at', 'industry_known_at'):
        if field in frame:
            raw = frame[field]
            dates = pd.to_datetime(raw.astype('string') if pd.api.types.is_numeric_dtype(raw) else raw, format='mixed')
            cutoff = frame.formation_date
            if dates.dt.tz is not None:
                cutoff = cutoff.dt.tz_localize('Asia/Shanghai')
            valid &= dates.le(cutoff)
    return valid


def targets(frame,lane,key,*,direction=1, end='2026-09-08'):
    days=pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days=days[(days>='2022-01-04')&(days<=end)]
    fire=lane=='bank_fire_cashflow'
    # Existing source formation grid is every five sessions, so 12/4 rows = 60/20 sessions.
    decisions=days[::12 if fire else 4]
    rows=[];receipts=[]
    for day,g in frame[frame.formation_date.isin(decisions)].groupby('formation_date',sort=True):
        valid=g[key].notna()&g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)
        if fire:
            # Existing payout feature is a PIT trailing cash-yield proxy, not a forecast.
            valid &= g.payout.notna()&g.payout.gt(0)
        pool=g[valid & visible_features(g)].copy()
        pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
        if len(pool)<40: raise EvidenceError('source','insufficient financial source cohort',day=str(day),mechanism=key,count=len(pool))
        residual=residual_score(pool,pool[key])
        pool['selection']=(direction or 1)*residual
        pool=pool.sort_values(['selection','ts_code'],ascending=[False,True])
        chosen=[];industries={}
        for r in pool.itertuples():
            if industries.get(r.industry,0)>=2: continue
            chosen.append(r)
            industries[r.industry]=industries.get(r.industry,0)+1
            if len(chosen)==10: break
        if len(chosen)<10: raise EvidenceError('signal','cannot satisfy industry cap',day=str(day),mechanism=key)
        if direction==0:
            # Match each candidate to a different same-industry security on
            # observable size, beta and liquidity. The match never reads the
            # candidate feature or future returns. This preserves industry weights.
            x=pd.DataFrame({'size':np.log(pool.circ_mv),'liquidity':np.log(pool.adv20),'beta':pool.beta120},index=pool.index)
            x=(x-x.mean())/x.std().clip(lower=1e-9)
            used={r.ts_code for r in chosen}; matches=[]
            for r in chosen:
                available=pool[pool.industry.eq(r.industry)&~pool.ts_code.isin(used)]
                if available.empty: raise EvidenceError('signal','no independent industry matched control',day=str(day),instrument=r.ts_code)
                distance=(x.loc[available.index]-x.loc[r.Index]).pow(2).sum(axis=1)
                chosen_index=distance.sort_values(kind='stable').index[0]
                match=next(pool.loc[[chosen_index]].itertuples())
                matches.append(match);used.add(match.ts_code)
            chosen=matches
        for r in chosen:
            rows.append({'formation_date':day,'ts_code':r.ts_code,'target_weight':.075 if fire else .1,'available_at':r.available_at,'industry':r.industry,'feature':getattr(r,key),'beta120':r.beta120,'circ_mv':r.circ_mv,'adv20':r.adv20})
        if fire:
            rows.extend([{'formation_date':day,'ts_code':c,'target_weight':w,'available_at':day,'industry':'government_fund'} for c,w in [('511010.SH',.175),('511260.SH',.075)]])
        receipts.append({'formation_date':day,'source_qualified':len(pool),'selected':len(chosen),'residual_std':float(residual.std()),'source_ann_max':pool.source_ann_date.max(),'formation_gross':1.})
    receipt = pd.DataFrame(receipts)
    if 'industry_known_at' not in frame or 'industry_vintage' not in frame or frame.industry_vintage.isna().any():
        receipt.attrs['limitations'] = [{'status': 'industry_taxonomy_unprovenanced',
                                         'reason': 'formation_features lacks dated industry provenance'}]
    return pd.DataFrame(rows),receipt

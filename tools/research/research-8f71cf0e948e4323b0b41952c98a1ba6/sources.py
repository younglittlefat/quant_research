"""Source-only FIRE77 common masks, unranked until parent review."""
from common import *
import numpy as np,pandas as pd
from quant_research.lanes import stocks
BONDS=('511010.SH','511260.SH')
KEYS=('ordinal_joint_tail','investment_cash_book_gap','fairvalue_adjustment_discontinuity','cash_tax_discontinuity','portfolio_annual_cash_floor')
FIELD_SETS={KEYS[1]:['c_recp_return_invest','invest_loss','n_cashflow_act'],KEYS[2]:['loss_fv_chg','invest_loss','n_cashflow_act']}
old75=module('source75_for77',ROOT/'tools/research/research-4f336a16ee924bf885421c11ba8b3b7d/sources.py')
def load(a):
    f=pd.read_parquet(OUT/'source-frame-v4.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
    q=a.context.snapshot('stocks').table('quotes').copy();q.trade_date=pd.to_datetime(q.trade_date)
    def mat(c):return q.pivot(index='trade_date',columns='ts_code',values=c).reindex(index=a.market.calendar,columns=a.market.codes).to_numpy(float)
    A=mat('amount')*1000.;C=mat('close');same=np.isclose(C,a.market.arrays['close'],rtol=1e-6,atol=1e-6)&np.isclose(mat('volume'),a.market.arrays['volume'],rtol=1e-6,atol=1e-5)
    assert not np.any(np.isfinite(A)&(A>0)&~same)
    return f,ev,A,same,C
def eligible(f,day,ev,a,A,same,C,key):
    p=old.prior._base_pool(f,day,ev).copy();p=p[p.close_price*100<=38000.].copy()
    if key==KEYS[0]:
        if day<pd.Timestamp('2022-07-06'):return p,{}, {'warmup':True,'reason':'no complete120sessions allroles commonpaidyield'}
        p,z,st=old75.prices(p,day,a,ev,A,same,C,old75.KEYS[3])
        for step in range(20):
            b=old.prior._leave_one_out_median(np.where(z['valid'],z['return'],np.nan));count=z['valid'].sum(1)[:,None]-z['valid'];v=z['valid']&np.isfinite(b)&(count>=20)
            y=np.where(v,z['return'],np.nan);bb=np.where(v,b,np.nan);vy=np.nanvar(y,0);vb=np.nanvar(bb,0)
            keep=(v.sum(0)>=90)&(vy>0)&(vb>0)
            if keep.all():z.update({'valid':v,'broad':b,'vy':vy,'vb':vb,'peer_counts':count});st['commonpool_rebuilds']=step;break
            p=p.iloc[np.flatnonzero(keep)].copy();z={n:x[:,keep] for n,x in z.items()}
        else:raise RuntimeError('source peer fixedpoint failed')
        return p,z,st
    if key==KEYS[4]:
        p=old.f65._annual_cash(p,day,ev)
        years=(day.year-3,day.year-2,day.year-1);paid=ev[ev.cash_per_share.gt(0)&ev.pay_date.lt(day)&ev.pay_date.dt.year.isin(years)&ev.record_date.notna()&ev.record_date.le(ev.ex_date)&ev.ex_date.le(ev.pay_date)]
        actions={c:g for c,g in ev[ev.share_ratio.ne(0)&ev.ex_date.lt(day)].groupby('ts_code')};records=[]
        for r in p.itertuples():
            amounts={y:0. for y in years}
            for e in paid[paid.ts_code.eq(r.ts_code)].itertuples():
                sh=actions.get(r.ts_code);later=sh[sh.ex_date.gt(e.record_date)] if sh is not None else None
                divisor=float((1+later.share_ratio).prod()) if later is not None else 1.
                assert divisor>0 and np.isfinite(divisor)
                amounts[e.pay_date.year]+=float(e.cash_per_share)/divisor/float(r.close_price)
            records.append({'ts_code':r.ts_code,**{f'annual{i}':amounts[y] for i,y in enumerate(years)}})
        p=p.merge(pd.DataFrame(records),on='ts_code',validate='one_to_one');return p,{}, {'warmup':False,'years':years,'annualunit':'paidCNYpercurrentformationunit/shareprice;completepositivepaymentyears;notfuturecash'}
    previous=p.end_date-pd.DateOffset(years=1)
    common=(~p.industry_name.fillna('').str.contains('银行|证券|保险|非银金融|多元金融|信托')&p.prior64_balance_total_assets.gt(0)&p.prior64_balance_visible.lt(day)&p.prior64_balance_fiscal_end.eq(previous)&p.available_at.le(day)&(day-p.end_date).dt.days.between(0,550))
    if key in FIELD_SETS:
        cols=['cash76_'+c for c in FIELD_SETS[key]]
        v=common&p[cols].notna().all(axis=1)&p.cash76_comp_type.astype(str).eq('1')&p.cash76_available.le(day)&p.cash76_visible.lt(day)
        if key==KEYS[1]:v&=p.cash76_c_recp_return_invest.ge(0)
        else:v&=p.prior77_cash76_loss_fv_chg.notna()&p.prior77_cash76_comp_type.astype(str).eq('1')&p.prior77_cash76_visible.lt(day)&p.prior77_cash76_available.le(day)&p.prior77_fiscal_end.eq(previous)&(p.cash76_loss_fv_chg.ne(0)|p.prior77_cash76_loss_fv_chg.ne(0))
    else:
        cols=['p_cash_c_paid_for_taxes','prior_p_cash_c_paid_for_taxes','p_cash_n_cashflow_act','prior_p_cash_n_cashflow_act']
        v=common&p[cols].notna().all(axis=1)&p[['p_cash_c_paid_for_taxes','prior_p_cash_c_paid_for_taxes']].ge(0).all(axis=1)&p.p_cash_visible.lt(day)&p.prior_p_cash_visible.lt(day)&p.p_cash_available.le(day)&p.prior_p_cash_available.le(day)&p.prior_p_cash_fiscal_end.eq(previous)
    p=p[v].copy();return p,{}, {'warmup':False,'fields':cols,'poolrule':'eachformationactualnonfinancialindustry;ownvisible/available exactcurrentyear andpreviousassets;550daymaxage;currentvendoruncertifiedfirstPIT'}

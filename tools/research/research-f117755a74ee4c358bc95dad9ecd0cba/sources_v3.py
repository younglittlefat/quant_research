"""FIRE71 source admission only. No ranking or target formation."""
from common import *
import numpy as np
import pandas as pd
from quant_research.lanes import stocks
from quant_research.adapters.storage import write_json
BONDS=old.BONDS
def available(frame,visible,cal):
    ix=cal.searchsorted(frame[visible].to_numpy(),side='right')
    return pd.to_datetime([cal[i] if i<len(cal) else pd.NaT for i in ix])
def extended(a):
    f=pd.read_parquet(OUT/'source-frame-v1.parquet')
    snap=a.context.snapshot('stocks')
    for table,fields,prefix in [('balance_detail',['notes_receiv','receiv_financing'],'credit71'),('income_detail',['rd_exp','operate_profit'],'rd71')]:
        now=stocks.annual_source(snap,table,fields).rename(columns={table+'_visible':prefix+'_visible',**{c:prefix+'_'+c for c in fields}})
        now[prefix+'_available']=available(now,prefix+'_visible',a.market.calendar)
        prev=now.copy();prev[prefix+'_fiscal_end']=prev.end_date;prev.end_date=prev.end_date+pd.DateOffset(years=1)
        prev=prev.rename(columns={c:'prior_'+c for c in prev if c not in ('ts_code','end_date')})
        f=f.merge(now,on=['ts_code','end_date'],how='left',validate='many_to_one').merge(prev,on=['ts_code','end_date'],how='left',validate='many_to_one')
    return f
def amount(a):
    q=a.context.snapshot('stocks').table('quotes').copy();q.trade_date=pd.to_datetime(q.trade_date)
    def mat(c):return q.pivot(index='trade_date',columns='ts_code',values=c).reindex(index=a.market.calendar,columns=a.market.codes).to_numpy(float)
    cash=mat('amount')*1000.
    same=np.isclose(mat('close'),a.market.arrays['close'],rtol=1e-6,atol=1e-6)&np.isclose(mat('volume'),a.market.arrays['volume'],rtol=1e-6,atol=1e-5)
    assert not np.any(np.isfinite(cash)&(cash>0)&~same)
    return cash,same
def base(f,day,ev):
    p=old.prior._base_pool(f,day,ev)
    return p[p.close_price*100<=36800.].copy()
def prices(p,day,a,ev,cash,same,downside=False):
    idx,js,v,gap,intra,r=old.prior._history(a.market,p,day,120,old.prior._exclusions(ev))
    A=cash[np.ix_(idx,js)];v&=np.isfinite(A)&(A>0)&same[np.ix_(idx,js)]
    pairs=v[1:]&v[:-1];keep=(v.sum(axis=0)>=90)&(pairs.sum(axis=0)>=60)
    # Nonzero variability is required for both sides of actual correlations.
    for arr in (np.log(np.where(v,A,np.nan)),r):
        keep&=np.nanstd(arr,axis=0)>0
    la=np.log(np.where(v,A,np.nan));loss=np.maximum(-r,0.)
    arrays=[np.where(pairs,la[:-1],np.nan),np.where(pairs,la[1:],np.nan)]
    if downside:arrays.extend([np.where(pairs,loss[:-1],np.nan),np.where(pairs,loss[1:],np.nan)])
    for arr in arrays:
        keep&=np.nanstd(arr,axis=0)>0
    return p[keep].copy(),idx,v[:,keep],r[:,keep],A[:,keep],pairs[:,keep]

def float_pool(p,day,f,a):
    lag=a.market.calendar[a.market.day_index[day]-120]
    prev=f[f.formation_date.eq(lag)][['ts_code','circ_mv','total_mv','close_price']].rename(columns={c:'float_lag_'+c for c in ('circ_mv','total_mv','close_price')})
    z=p.merge(prev,on='ts_code',how='inner',validate='one_to_one')
    cols=['circ_mv','total_mv','close_price','float_lag_circ_mv','float_lag_total_mv','float_lag_close_price']
    z=z[z[cols].notna().all(axis=1)&z[cols].gt(0).all(axis=1)].copy()
    js=np.array([a.market.code_index[c] for c in z.ts_code])
    current=a.market.arrays['close'][a.market.day_index[day],js];past=a.market.arrays['close'][a.market.day_index[lag],js]
    assert np.allclose(z.close_price,current,rtol=1e-6,atol=1e-6)
    assert np.allclose(z.float_lag_close_price,past,rtol=1e-6,atol=1e-6)
    z['float_current']=z.circ_mv/z.total_mv;z['float_prior']=z.float_lag_circ_mv/z.float_lag_total_mv
    z=z[z.float_current.le(1)&z.float_prior.le(1)].copy()
    z['float_total_share_growth']=(z.total_mv/z.close_price)/(z.float_lag_total_mv/z.float_lag_close_price)-1
    z['float_lag_date']=lag
    return z
def credit(p,day):
    prev=p.end_date-pd.DateOffset(years=1)
    fields=['accounts_receiv','prior64_balance_accounts_receiv','credit71_notes_receiv','credit71_receiv_financing','prior_credit71_notes_receiv','prior_credit71_receiv_financing','fin_c_fr_sale_sg','prior_fin_c_fr_sale_sg','prior64_balance_total_assets']
    v=(p.f57_source_nonfinancial&~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')&p[fields].notna().all(axis=1)&p[fields[:6]].ge(0).all(axis=1)&p.prior64_balance_total_assets.gt(0)&p.fin_c_fr_sale_sg.gt(0)&p.prior_fin_c_fr_sale_sg.gt(0)&p.fin_available.le(day)&p.prior_fin_available.lt(day)&p.prior_fin_fiscal_end.eq(prev)&p.balance_detail_visible.le(day)&p.prior64_balance_visible.lt(day)&p.prior64_balance_fiscal_end.eq(prev)&p.credit71_available.le(day)&p.prior_credit71_available.lt(day)&p.prior_credit71_fiscal_end.eq(prev)&p.available_at.le(day)&(day-p.end_date).dt.days.between(0,550))
    return p[v].copy()
def rd(p,day):
    prev=p.end_date-pd.DateOffset(years=1)
    fields=['rd71_rd_exp','prior_rd71_rd_exp','rd71_operate_profit','prior_rd71_operate_profit','prior64_balance_total_assets','revenue','total_revenue']
    rev=p.revenue.combine_first(p.total_revenue)
    v=(p.f57_source_nonfinancial&~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')&p[fields[:5]].notna().all(axis=1)&p.rd71_rd_exp.ge(0)&p.prior_rd71_rd_exp.gt(0)&p.prior64_balance_total_assets.gt(0)&rev.gt(0)&p.rd71_available.le(day)&p.prior_rd71_available.lt(day)&p.prior_rd71_fiscal_end.eq(prev)&p.prior64_balance_visible.lt(day)&p.prior64_balance_fiscal_end.eq(prev)&p.balance_detail_visible.le(day)&p.available_at.le(day)&(day-p.end_date).dt.days.between(0,550))
    return p[v].copy()
def quarterly(a):
    q=a.context.snapshot('stocks').table('cashflow').copy()
    for c in ('ann_date','f_ann_date','end_date'):q[c]=pd.to_datetime(q[c],errors='coerce')
    q=q[q.report_type.astype(str).eq('1')].copy();q['visible']=q[['ann_date','f_ann_date']].max(axis=1)
    q=q.dropna(subset=['visible']).sort_values(['ts_code','end_date','visible','update_flag']).drop_duplicates(['ts_code','end_date'],keep='last')
    q=q[q.end_date.dt.is_quarter_end].copy();q['available']=available(q,'visible',a.market.calendar)
    prev=q[['ts_code','end_date','n_cashflow_act','available','visible']].copy();prev.end_date=prev.end_date+pd.offsets.QuarterEnd(1)
    prev=prev.rename(columns={c:'previous_'+c for c in ('n_cashflow_act','available','visible')})
    q=q.merge(prev,on=['ts_code','end_date'],how='left',validate='one_to_one');first=q.end_date.dt.month.eq(3)
    q['quarter_cfo']=q.n_cashflow_act.where(first,q.n_cashflow_act-q.previous_n_cashflow_act)
    q['quarter_available']=q.available.where(first,q[['available','previous_available']].max(axis=1,skipna=False))
    return q
def quarter(p,day,q):
    latest=q[q.available.le(day)].sort_values(['ts_code','end_date']).drop_duplicates('ts_code',keep='last').set_index('ts_code')
    lookup=q.set_index(['ts_code','end_date']);rows=[]
    for code in p.ts_code:
        if code not in latest.index:continue
        end=latest.loc[code,'end_date'];prev=end-pd.DateOffset(years=1)
        if not 0<=(day-end).days<=200 or (code,prev) not in lookup.index:continue
        cur=lookup.loc[(code,end)];prior=lookup.loc[(code,prev)]
        if not (pd.notna(cur.quarter_cfo) and pd.notna(prior.quarter_cfo) and cur.quarter_available<=day and prior.quarter_available<=day):continue
        rows.append({'ts_code':code,'quarter_end':end,'quarter_current':cur.quarter_cfo,'quarter_prior':prior.quarter_cfo,'quarter_current_available':cur.quarter_available,'quarter_prior_available':prior.quarter_available})
    z=p.merge(pd.DataFrame(rows),on='ts_code',how='inner',validate='one_to_one')
    prev=z.end_date-pd.DateOffset(years=1)
    return z[z.f57_source_nonfinancial&z[['fin_n_cashflow_act','prior_fin_n_cashflow_act','prior64_balance_total_assets']].notna().all(axis=1)&z.prior64_balance_total_assets.gt(0)&z.fin_available.le(day)&z.prior_fin_available.lt(day)&z.prior_fin_fiscal_end.eq(prev)&z.prior64_balance_visible.lt(day)&z.prior64_balance_fiscal_end.eq(prev)].copy()

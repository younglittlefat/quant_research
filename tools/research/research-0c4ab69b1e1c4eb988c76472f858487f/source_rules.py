"""FIRE70 source filters only; rankings/targets are in frozen policy."""
from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[3]
RUN='research-0c4ab69b1e1c4eb988c76472f858487f';OUT=ROOT/'artifacts/research-sessions'/RUN
def module(name,p):
    spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
old=module('fire68_source70',ROOT/'tools/research/research-c5ede6d6e26342ce89d883fe4368189f/policy.py')
financial_pool=module('fire69_financial70',ROOT/'tools/research/research-6a8af21c271b45098b41b302273f4b2f/source_audit.py').financial_pool
BONDS=old.BONDS
def load(a):
    f=pd.read_parquet(OUT/'source-frame-v1.parquet');events=pd.read_parquet(OUT/'source-actions-v1.parquet')
    q=a.context.snapshot('stocks').table('quotes').copy();q.trade_date=pd.to_datetime(q.trade_date)
    def mat(c):return q.pivot(index='trade_date',columns='ts_code',values=c).reindex(index=a.market.calendar,columns=a.market.codes).to_numpy(float)
    amount=mat('amount')*1000.;same=np.isclose(mat('close'),a.market.arrays['close'],rtol=1e-6,atol=1e-6)&np.isclose(mat('volume'),a.market.arrays['volume'],rtol=1e-6,atol=1e-5)
    assert not np.any(np.isfinite(amount)&(amount>0)&~same)
    return f,events,amount,same
def floor(p,day):
    p=financial_pool(p,day)
    p['floor_raw']=np.minimum((p.fin_n_cashflow_act-p.fin_c_pay_acq_const_fiolta)/p.total_assets,(p.prior_fin_n_cashflow_act-p.prior_fin_c_pay_acq_const_fiolta)/p.prior64_balance_total_assets)
    return p
def quarterly(a):
    q=a.context.snapshot('stocks').table('cashflow').copy()
    for c in ('ann_date','f_ann_date','end_date'):q[c]=pd.to_datetime(q[c],errors='coerce')
    q=q[q.report_type.astype(str).eq('1')].copy();q['visible']=q[['ann_date','f_ann_date']].max(axis=1)
    q=q.dropna(subset=['visible']).sort_values(['ts_code','end_date','visible','update_flag']).drop_duplicates(['ts_code','end_date'],keep='last')
    q=q[q.end_date.dt.month.isin([3,6,9,12])&q.end_date.dt.is_quarter_end].copy()
    ix=a.market.calendar.searchsorted(q.visible.to_numpy(),side='right');q['available']=pd.to_datetime([a.market.calendar[i] if i<len(a.market.calendar) else pd.NaT for i in ix])
    q=q[['ts_code','end_date','visible','available','n_cashflow_act','c_pay_acq_const_fiolta']].copy()
    prev=q.copy();prev['end_date']=prev.end_date+pd.offsets.QuarterEnd(1)
    prev=prev.rename(columns={c:'previous_'+c for c in ('visible','available','n_cashflow_act','c_pay_acq_const_fiolta')})
    q=q.merge(prev,on=['ts_code','end_date'],how='left',validate='one_to_one')
    first=q.end_date.dt.month.eq(3)
    q['quarter_cfo']=q.n_cashflow_act.where(first,q.n_cashflow_act-q.previous_n_cashflow_act)
    q['quarter_capex']=q.c_pay_acq_const_fiolta.where(first,q.c_pay_acq_const_fiolta-q.previous_c_pay_acq_const_fiolta)
    q['quarter_available']=q.available.where(first,q[['available','previous_available']].max(axis=1,skipna=False))
    q['quarter_fcf']=q.quarter_cfo-q.quarter_capex
    return q
def quarter_pool(p,day,q):
    p=floor(p,day);ready=q[q.available.le(day)].copy()
    latest=ready.sort_values(['ts_code','end_date']).drop_duplicates('ts_code',keep='last').set_index('ts_code')
    lookup=q.set_index(['ts_code','end_date']);rows=[]
    for code in p.ts_code:
        if code not in latest.index:continue
        end=latest.loc[code,'end_date']
        if not 0<=(day-end).days<=200:continue
        dates=pd.date_range(end=end,periods=4,freq='QE');tokens=[(code,d) for d in dates]
        if not all(t in lookup.index for t in tokens):continue
        z=lookup.loc[tokens]
        if not (z.quarter_available.le(day).all() and z.quarter_cfo.notna().all() and z.quarter_capex.ge(0).all()):continue
        values=z.quarter_fcf.to_numpy(float)
        rows.append({'ts_code':code,'quarter_latest':end,'quarter_negative_sum':float(np.minimum(values,0).sum()),'quarter_sum':float(values.sum()),'quarter_min':float(values.min()),'quarter_inputs':[{c:(str(v.date()) if isinstance(v,pd.Timestamp) else float(v)) for c,v in r.items()} for r in z.reset_index()[['end_date','visible','available','previous_visible','previous_available','quarter_available','quarter_cfo','quarter_capex','quarter_fcf']].iterrows() for r in [r[1].to_dict()] ]})
    return p.merge(pd.DataFrame(rows),on='ts_code',how='inner',validate='one_to_one')
def price_pool(p,day,a,events,amount,same,amount_needed=False):
    idx,js,valid,gap,intra,daily=old.prior._history(a.market,p,day,120,old.prior._exclusions(events))
    amo=amount[np.ix_(idx,js)]
    if amount_needed:valid=valid&np.isfinite(amo)&(amo>0)&same[np.ix_(idx,js)]
    pairs=valid[1:]&valid[:-1]
    keep=(valid.sum(axis=0)>=90)&(pairs.sum(axis=0)>=60)
    return p[keep].copy(),idx,valid[:,keep],daily[:,keep],amo[:,keep],pairs[:,keep]

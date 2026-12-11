"""FIRE72 actual-source eligibility, no ranking or target formation."""
from common import *
import numpy as np
import pandas as pd
from quant_research.lanes import stocks
BONDS=('511010.SH','511260.SH')
KEYS=('loss_next_activity','cash_without_disposal','margin_pressure_response','gap_intra_offset','loan_coupling')
def load(a):
    f=pd.read_parquet(OUT/'source-frame-v1.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
    quotes=a.context.snapshot('stocks').table('quotes').copy();quotes.trade_date=pd.to_datetime(quotes.trade_date)
    def mat(q,c):return q.pivot(index='trade_date',columns='ts_code',values=c).reindex(index=a.market.calendar,columns=a.market.codes).to_numpy(float)
    cash=mat(quotes,'amount')*1000.
    same=np.isclose(mat(quotes,'close'),a.market.arrays['close'],rtol=1e-6,atol=1e-6)&np.isclose(mat(quotes,'volume'),a.market.arrays['volume'],rtol=1e-6,atol=1e-5)
    assert not np.any(np.isfinite(cash)&(cash>0)&~same)
    margin=a.context.snapshot('stocks').table('margin').copy();margin.trade_date=pd.to_datetime(margin.trade_date)
    assert not margin.duplicated(['trade_date','ts_code']).any()
    balance={k:mat(margin,k) for k in ('rzye','rzmre','rzche')}
    return f,ev,cash,same,balance
def base(f,day,ev):
    return old.prior._base_pool(f,day,ev).copy()  # prior legal source membership/43000 CNY lot cap
def financial(p,day,key):
    previous=p.end_date-pd.DateOffset(years=1)
    cols=['fin_n_incr_cash_cash_equ','fin_n_recp_disp_fiolta','fin_n_recp_disp_sobu','fin_n_cashflow_act','fin_n_cashflow_inv_act','prior64_balance_total_assets'] if key==KEYS[1] else ['p_income_revenue','prior_p_income_revenue','p_cash_c_paid_to_for_empl','prior_p_cash_c_paid_to_for_empl','p_cash_c_paid_for_taxes','p_cash_c_fr_sale_sg','prior64_balance_total_assets']
    v=(p.f57_source_nonfinancial&~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')&p[cols].notna().all(axis=1)&p.prior64_balance_total_assets.gt(0)&p.available_at.le(day)&p.prior64_balance_visible.lt(day)&p.prior64_balance_fiscal_end.eq(previous)&(day-p.end_date).dt.days.between(0,550))
    if key==KEYS[1]:
        v&=p.fin_available.le(day)&p.fin_visible.le(day)&p.fin_n_recp_disp_fiolta.ge(0)&p.fin_n_recp_disp_sobu.ge(0)
    else:
        v&=p.p_income_available.le(day)&p.prior_p_income_available.lt(day)&p.prior_p_income_fiscal_end.eq(previous)&p.p_cash_available.le(day)&p.prior_p_cash_available.lt(day)&p.prior_p_cash_fiscal_end.eq(previous)&p.p_income_revenue.gt(0)&p.prior_p_income_revenue.gt(0)&p.p_cash_c_paid_to_for_empl.gt(0)&p.prior_p_cash_c_paid_to_for_empl.gt(0)&p.p_cash_c_paid_for_taxes.ge(0)&p.p_cash_c_fr_sale_sg.gt(0)
    return p[v].copy()
def history(p,day,a,ev,cash,same,balance,key):
    cutoff=a.market.calendar[a.market.day_index[day]-1] if key in (KEYS[2],KEYS[4]) else day
    idx,js,v,gap,intra,r=old.prior._history(a.market,p,cutoff,120,old.prior._exclusions(ev))
    A=cash[np.ix_(idx,js)];v&=np.isfinite(A)&(A>0)&same[np.ix_(idx,js)]
    pairs=v[1:]&v[:-1];keep=(v.sum(0)>=90)&(pairs.sum(0)>=60)
    fields={'amount':A,'gap':gap,'intra':intra,'return':r,'pairs':pairs}
    if key==KEYS[0]:
        loss=np.maximum(-r,0);la=np.log(np.where(v,A,np.nan))
        for x in (np.where(pairs,loss[:-1],np.nan),np.where(pairs,loss[1:],np.nan),np.where(pairs,la[:-1],np.nan),np.where(pairs,la[1:],np.nan)):keep&=np.nanstd(x,axis=0)>0
    if key==KEYS[2]:
        b=balance['rzye'][np.ix_(idx,js)];bp=balance['rzye'][np.ix_(idx-1,js)]
        mv=np.isfinite(b)&np.isfinite(bp)&(b>0)&(bp>0)
        v&=mv;delta=np.where(v,b/bp-1,np.nan);negative=v&(delta<0)
        pairs=v[1:]&v[:-1];keep&=(v.sum(0)>=90)&(pairs.sum(0)>=60)&(negative.sum(0)>=15);fields['pairs']=pairs
        fields.update({'margin_change':delta,'margin_negative':negative,'margin_balance':b})
    if key==KEYS[3]:keep&=(v&(gap<0)).sum(0)>=15
    if key==KEYS[4]:
        b=balance['rzye'][np.ix_(idx,js)];bp=balance['rzye'][np.ix_(idx-1,js)]
        new=balance['rzmre'][np.ix_(idx,js)];repay=balance['rzche'][np.ix_(idx,js)]
        v&=np.isfinite(b)&np.isfinite(bp)&(b>0)&(bp>0)&np.isfinite(new)&np.isfinite(repay)&(new>=0)&(repay>=0)
        pairs=v[1:]&v[:-1];keep&=(v.sum(0)>=90)&(pairs.sum(0)>=60);fields['pairs']=pairs
        br=np.where(v,new/bp,np.nan);rr=np.where(v,repay/bp,np.nan)
        for x in (br,rr,np.where(v,new,np.nan),np.where(v,repay,np.nan)):keep&=np.nanstd(x,axis=0)>0
        fields.update({'loan_borrow':new,'loan_repay':repay,'loan_borrow_rate':br,'loan_repay_rate':rr,'margin_change':np.where(v,b/bp-1,np.nan),'margin_balance':b,'margin_prior_balance':bp})
    fields={n:x[:,keep] for n,x in fields.items()}
    fields['valid']=v[:,keep]
    return p[keep].copy(),fields,{'warmup':False,'window_start':str(a.market.calendar[idx[0]].date()),'window_end':str(cutoff.date()),'window_sessions':120,'valid_min':int(v[:,keep].sum(0).min()) if keep.any() else 0,'pairs_min':int(pairs[:,keep].sum(0).min()) if keep.any() else 0,'margin_cutoff_prior_session':key in (KEYS[2],KEYS[4])}
def eligible(f,day,ev,a,cash,same,balance,key):
    p=base(f,day,ev)
    if key in (KEYS[0],KEYS[2],KEYS[3],KEYS[4]) and day<pd.Timestamp('2022-07-06'):
        return p,{}, {'warmup':True,'reason':'insufficient actual120session history; all roles shared paid_yield_1y'}
    if key==KEYS[1]:return financial(p,day,key),{}, {'warmup':False}
    return history(p,day,a,ev,cash,same,balance,key)

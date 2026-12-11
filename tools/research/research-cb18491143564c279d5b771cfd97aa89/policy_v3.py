"""FIRE72 five economic directions; targets uncalled until parent review."""
from sources_v3 import *
ROLES={1:'candidate',0:'control',2:'parent',3:'extra',-1:'reverse'}
def corr(x,y):
    x=x-np.nanmean(x,axis=0);y=y-np.nanmean(y,axis=0)
    d=np.nanstd(x,axis=0)*np.nanstd(y,axis=0)
    assert np.isfinite(d).all() and (d>0).all()
    return np.nanmean(x*y,axis=0)/d
def pool(key,f,day,ev,a,cash,same,balance):
    p,z,state=eligible(f,day,ev,a,cash,same,balance,key)
    if state['warmup']:
        for role in ('candidate','control','parent','extra'):p[role+'_raw']=p.paid_yield_1y
    elif key==KEYS[0]:
        A=np.where(z['valid'],z['amount'],np.nan);loss=np.maximum(-z['return'],0);la=np.log(A);pairs=z['pairs']
        ll=np.where(pairs,loss[:-1],np.nan);rl=np.where(pairs,loss[1:],np.nan);lx=np.where(pairs,la[:-1],np.nan);rx=np.where(pairs,la[1:],np.nan)
        p['candidate_raw']=corr(ll,rx);p['control_raw']=corr(rl,rx);p['parent_raw']=-corr(lx,rl);p['extra_raw']=np.nanmean(np.where(pairs,A[:-1],np.nan),axis=0)
    elif key==KEYS[1]:
        asset=p.prior64_balance_total_assets;disposal=p.fin_n_recp_disp_fiolta+p.fin_n_recp_disp_sobu
        p['candidate_raw']=(p.fin_n_incr_cash_cash_equ-disposal)/asset;p['control_raw']=p.fin_n_incr_cash_cash_equ/asset
        p['parent_raw']=(p.fin_n_cashflow_act+p.fin_n_cashflow_inv_act.clip(upper=0))/asset;p['extra_raw']=-disposal/asset
    elif key==KEYS[2]:
        v=z['valid'];r=np.where(v,z['return'],np.nan);negative=z['margin_negative'];delta=z['margin_change']
        p['candidate_raw']=np.nanmean(np.where(negative,r,np.nan),axis=0);p['control_raw']=np.nanmean(r,axis=0)
        p['parent_raw']=-np.nanmean(np.where(negative,-delta,np.nan),axis=0);p['extra_raw']=-np.nanvar(r,axis=0)
        state['negative_margin_sessions_min']=int(negative.sum(0).min())
    elif key==KEYS[3]:
        v=z['valid'];g=np.where(v,z['gap'],np.nan);h=np.where(v,z['intra'],np.nan)
        p['candidate_raw']=-np.nanmean((g-np.nanmean(g,axis=0))*(h-np.nanmean(h,axis=0)),axis=0)
        p['control_raw']=-np.nanvar(g,axis=0);p['parent_raw']=-np.nanvar(g+h,axis=0);p['extra_raw']=-np.nanvar(h,axis=0)
    elif key==KEYS[4]:
        v=z['valid'];br=np.where(v,z['loan_borrow_rate'],np.nan);rr=np.where(v,z['loan_repay_rate'],np.nan)
        new=np.where(v,z['loan_borrow'],np.nan);repay=np.where(v,z['loan_repay'],np.nan)
        p['candidate_raw']=-corr(br,rr);p['control_raw']=-corr(new,repay)
        p['parent_raw']=-np.nanmean(np.minimum(br,rr),axis=0);p['extra_raw']=-np.nanmean(np.abs(z['margin_change']),axis=0)
    else:raise KeyError(key)
    fields=[r+'_raw' for r in ('candidate','control','parent','extra')]
    assert len(p)>=40 and int(p.groupby('industry').size().clip(upper=2).sum())>=10
    assert np.isfinite(p[fields].to_numpy(float)).all()
    for col in fields:p[col.replace('_raw','_score')]=stocks.residual_score(p,p[col])
    return p,state
def targets(a,key,direction,f,ev,cash,same,balance,cache):
    role=ROLES[direction];template,receipt=stocks.targets(f,a.lane,'paid_price_common',direction=1,end=a.end)
    pieces=[];states=[]
    for day,t in template.groupby('formation_date',sort=True):
        day=pd.Timestamp(day)
        if (key,day) not in cache:cache[key,day]=pool(key,f,day,ev,a,cash,same,balance)
        p,state=cache[key,day];field='candidate_score' if role=='reverse' or state['warmup'] else role+'_score'
        names=old.f64._choose(p,field,reverse=role=='reverse' and not state['warmup'])
        chosen=p.set_index('ts_code').loc[names];rows=[];dates=[]
        for code,r in chosen.iterrows():
            available_at=day
            used={'ts_code':code,'annual_available':r.available_at,'formation_close_inputs_date':day}
            if key==KEYS[1]:
                used['financial_available']=r.fin_available
                ix=a.market.calendar.searchsorted(r.prior64_balance_visible,side='right');asset_available=a.market.calendar[ix]
                assert asset_available<=day
                used.update({'annual_fiscal_end':r.end_date,'fin_fiscal_end_exact':r.end_date,'prior_asset_fiscal_end':r.prior64_balance_fiscal_end,'prior_asset_visible':r.prior64_balance_visible,'prior_asset_available':asset_available,'financial_field_available':{c:r.fin_available for c in ('net_cashchange','disposal_longassets','disposal_business','CFO','invest_CF')}})
            elif not state['warmup']:available_at=max(available_at,day)
            assert available_at<=day;used['target_available_metadata']=available_at;dates.append(used)
            rows.append({'formation_date':day,'ts_code':code,'target_weight':.05,'available_at':available_at,'industry':r.industry,'feature':float(r[field]),'beta120':r.beta120,'circ_mv':r.circ_mv,'adv20':r.adv20})
        bonds=t[t.ts_code.isin(BONDS)].copy()
        for c,w in zip(BONDS,(.35,.15)):bonds.loc[bonds.ts_code.eq(c),'target_weight']=w
        pieces.append(pd.concat([pd.DataFrame(rows),bonds],ignore_index=True))
        states.append({'formation':str(day.date()),'role':role,'selected':names,'source_pool':len(p),'selected_source_dates':dates,'selected_source_values':chosen[[r+'_raw' for r in ('candidate','control','parent','extra')]].reset_index().to_dict('records'),**state})
    table=pd.concat(pieces).sort_values(['formation_date','ts_code']).reset_index(drop=True)
    first=next(s['formation'] for s in states if not s['warmup'])
    return table,{'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60','implementation':{'version':2,'signal_start':first,'required_instruments':list(BONDS),'participation':{c:'holding' for c in BONDS}}},states

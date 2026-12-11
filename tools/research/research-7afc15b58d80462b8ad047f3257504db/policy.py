"""FIRE74 source-backed definitions, target entry held until parent approval."""
from sources import *
ROLES={1:'candidate',0:'control',2:'parent',3:'extra',4:'risk',-1:'reverse'}
CONTROLS={k:(['control','parent','extra','risk'] if k in (KEYS[0],KEYS[4]) else ['control','parent']) for k in KEYS}
def max_run(negative,valid):
    out=np.zeros(negative.shape[1]);run=out.copy()
    for n,v in zip(negative,valid):run=np.where(n&v,run+1,0);out=np.maximum(out,run)
    return out
def beta(x,y,v):
    xx=np.where(v,x,np.nan);yy=np.where(v,y,np.nan)
    xm=xx-np.nanmean(xx,axis=0);ym=yy-np.nanmean(yy,axis=0)
    return np.nanmean(xm*ym,axis=0)/np.nanvar(xx,axis=0)
def pool(key,f,day,ev,a,A,same,m):
    p,z,state=eligible(f,day,ev,a,A,same,m,key);roles=['candidate',*CONTROLS[key]]
    if state['warmup']:
        for role in roles:p[role+'_raw']=p.paid_yield_1y
    elif key==KEYS[0]:
        valid=z['valid'];b=z['margin_logchange'];d=np.maximum(-b,0);n=((d>0)&valid).sum(0);s=np.nansum(d,axis=0)
        conditional=np.where(valid&(d>0),d,np.nan);mean=np.nanmean(conditional,axis=0);cv2=np.nanvar(conditional,axis=0)/mean**2
        p['candidate_raw']=-np.nansum(d*d,axis=0)/s**2;p['control_raw']=n.astype(float);p['parent_raw']=-max_run(b<0,valid);p['extra_raw']=-cv2;p['risk_raw']=-np.nanvar(np.where(valid,z['return'],np.nan),axis=0)
        p['credit_decline_count']=n;p['credit_valid_sessions']=valid.sum(0);p['credit_positive_decline_CV2']=cv2
        err=-p.candidate_raw.to_numpy()-(1+cv2)/n;assert np.max(np.abs(err))<1e-12
    elif key==KEYS[1]:
        asset=p.prior64_balance_total_assets;p['candidate_raw']=(p.cash74_n_cashflow_act-p.cash74_recp_tax_rends)/asset;p['control_raw']=p.cash74_n_cashflow_act/asset;p['parent_raw']=-p.cash74_recp_tax_rends/asset
    elif key==KEYS[2]:
        asset=p.prior64_balance_total_assets;p['candidate_raw']=(p.fin_c_cash_equ_end_period-p.p_balance_money_cap)/asset;p['control_raw']=p.fin_c_cash_equ_end_period/asset;p['parent_raw']=-p.p_balance_money_cap/asset
    elif key==KEYS[3]:
        asset=p.prior64_balance_total_assets;C=p.fin_n_cashflow_act/asset;K=-p.fin_c_recp_cap_contrib/asset
        p['candidate_raw']=np.minimum(C.rank(method='average',pct=True),K.rank(method='average',pct=True));p['control_raw']=C;p['parent_raw']=K
    elif key==KEYS[4]:
        v=z['valid'];x=z['peer'];y=z['return'];bp=beta(x,y,v&(x>0));bn=beta(x,y,v&(x<0));ba=beta(x,y,v)
        p['candidate_raw']=bp-bn;p['control_raw']=bp;p['parent_raw']=-bn;p['extra_raw']=-ba;p['risk_raw']=-np.nanvar(np.where(v,y,np.nan),axis=0)
        p['beta_positive']=bp;p['beta_negative']=bn;p['beta_all']=ba
    else:raise KeyError(key)
    for role in roles:p[role+'_score']=p[role+'_raw']
    assert len(p)>=40 and int(p.groupby('industry').size().clip(upper=2).sum())>=10
    assert np.isfinite(p[[r+'_raw' for r in roles]].to_numpy(float)).all()
    return p,state
def targets(a,key,direction,f,ev,A,same,m,cache):
    role=ROLES[direction];template,receipt=stocks.targets(f,a.lane,'paid_price_common',direction=1,end=a.end);pieces=[];states=[]
    for day,t in template.groupby('formation_date',sort=True):
        day=pd.Timestamp(day)
        if (key,day) not in cache:cache[key,day]=pool(key,f,day,ev,a,A,same,m)
        p,state=cache[key,day];field='candidate_score' if role=='reverse' or state['warmup'] else role+'_score'
        names=old.f64._choose(p,field,reverse=role=='reverse' and not state['warmup']);chosen=p.set_index('ts_code').loc[names]
        rows=old.f64._stock_rows(p,day,names,t,field);pieces.append(rows)
        fields=['ts_code','end_date','available_at','prior64_balance_fiscal_end','prior64_balance_total_assets','prior64_balance_visible']
        if key==KEYS[1]:fields+=['cash74_n_cashflow_act','cash74_recp_tax_rends','cash74_visible','cash74_available']
        if key==KEYS[2]:fields+=['fin_c_cash_equ_end_period','p_balance_money_cap','fin_visible','fin_available','p_balance_visible','p_balance_available']
        if key==KEYS[3]:fields+=['fin_n_cashflow_act','fin_c_recp_cap_contrib','fin_visible','fin_available']
        if key==KEYS[0] and not state['warmup']:fields+=['credit_decline_count','credit_valid_sessions','credit_positive_decline_CV2']
        if key==KEYS[4] and not state['warmup']:fields+=['beta_positive','beta_negative','beta_all']
        states.append({'formation':str(day.date()),'role':role,'source_pool':len(p),'selected':names,'selected_source':chosen.reset_index()[fields].to_dict('records'),'selected_main_scores':chosen[field].to_dict(),**state})
    table=pd.concat(pieces).sort_values(['formation_date','ts_code']).reset_index(drop=True);start=next(s['formation'] for s in states if not s['warmup'])
    return table,{'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60','implementation':{'version':2,'signal_start':start,'required_instruments':list(BONDS),'participation':{c:'holding' for c in BONDS}}},states

"""FIRE73 pre-return policy definitions. Targets remain uncalled until approval."""
from sources_v2 import *
ROLES={1:'candidate',0:'control',2:'parent',3:'extra',4:'risk',-1:'reverse'}
def cov(x,y):
    return np.nanmean((x-np.nanmean(x,axis=0))*(y-np.nanmean(y,axis=0)),axis=0)
def difference(x,condition,valid):
    return np.nanmean(np.where(valid&condition,x,np.nan),axis=0)-np.nanmean(np.where(valid&~condition,x,np.nan),axis=0)
def max_run(negative,valid):
    out=np.zeros(negative.shape[1]);run=out.copy()
    for n,v in zip(negative,valid):run=np.where(n&v,run+1,0);out=np.maximum(out,run)
    return out
def pool(key,f,day,ev,a,amount,same,margin):
    p,z,state=eligible(f,day,ev,a,amount,same,margin,key)
    if state['warmup']:
        for role in ('candidate','control','parent','extra','risk'):p[role+'_raw']=p.paid_yield_1y;p[role+'_score']=p.paid_yield_1y
    elif key==KEYS[0]:
        v=z['pairs'];delta=z['margin_change'];rn=z['return'][1:];r=z['return'][:-1]
        p['candidate_raw']=difference(rn,delta[:-1]<0,v);p['control_raw']=np.nanmean(np.where(v,rn,np.nan),axis=0)
        p['parent_raw']=np.nanmean(np.where(v&(delta[:-1]<0),r,np.nan),axis=0);p['extra_raw']=-np.nanvar(np.where(v,rn,np.nan),axis=0)
        for role in ('candidate','control','parent'):p[role+'_score']=stocks.residual_score(p,p[role+'_raw'])
        p['extra_score']=p.extra_raw;p['risk_raw']=-np.nanmean(np.where(v&(delta[:-1]>=0),rn,np.nan),axis=0);p['risk_score']=stocks.residual_score(p,p.risk_raw)
    elif key==KEYS[1]:
        v=z['pairs'];h=np.where(v,z['intra'][:-1],np.nan);gn=np.where(v,z['gap'][1:],np.nan);g=np.where(v,z['gap'][:-1],np.nan);r=np.where(v,z['return'][1:],np.nan)
        p['candidate_raw']=-cov(h,gn);p['control_raw']=-cov(g,h);p['parent_raw']=p.control_raw;p['extra_raw']=-np.nanvar(h+gn,axis=0);p['risk_raw']=-np.nanvar(r,axis=0)
        for role in ('candidate','control','extra','risk'):p[role+'_score']=p[role+'_raw']
        p['parent_score']=stocks.residual_score(p,p.parent_raw)
    elif key==KEYS[2]:
        v=z['pairs'];condition=z['peer'][:-1]<0;r=z['return'][:-1];rn=z['return'][1:]
        p['candidate_raw']=difference(rn,condition,v);p['control_raw']=np.nanmean(np.where(v,rn,np.nan),axis=0);p['parent_raw']=difference(r,condition,v);p['extra_raw']=-np.nanvar(np.where(v,rn,np.nan),axis=0);p['risk_raw']=difference(rn,r<0,v)
        for role in ('candidate','control','parent','extra','risk'):p[role+'_score']=p[role+'_raw']
    elif key==KEYS[3]:
        asset=p.prior64_balance_total_assets;p['candidate_raw']=(p.p_income_oper_cost-p.fin_c_paid_goods_s)/asset;p['control_raw']=-p.fin_c_paid_goods_s/asset;p['parent_raw']=p.p_income_oper_cost/asset;p['extra_raw']=p.supplier_payable/asset;p['risk_raw']=p.fin_n_cashflow_act/asset
        for role in ('candidate','control','parent','extra','risk'):p[role+'_score']=p[role+'_raw']
    elif key==KEYS[4]:
        v=z['valid'];delta=z['margin_change'];negative=delta<0
        p['candidate_raw']=-max_run(negative,v);p['control_raw']=np.nansum(np.where(v,np.log1p(delta),np.nan),axis=0)
        p['parent_raw']=-np.divide((negative&v).sum(0),v.sum(0));p['extra_raw']=-np.nanvar(np.where(v,z['return'],np.nan),axis=0);p['risk_raw']=-np.nanmean(np.where(v,np.abs(delta),np.nan),axis=0)
        for role in ('candidate','control','parent','extra','risk'):p[role+'_score']=p[role+'_raw']
    else:raise KeyError(key)
    fields=[r+'_raw' for r in ('candidate','control','parent','extra','risk')]
    assert len(p)>=40 and int(p.groupby('industry').size().clip(upper=2).sum())>=10
    assert np.isfinite(p[fields].to_numpy(float)).all()
    return p,state
def targets(a,key,direction,f,ev,amount,same,margin,cache):
    role=ROLES[direction];template,receipt=stocks.targets(f,a.lane,'paid_price_common',direction=1,end=a.end);pieces=[];states=[]
    for day,t in template.groupby('formation_date',sort=True):
        day=pd.Timestamp(day)
        if (key,day) not in cache:cache[key,day]=pool(key,f,day,ev,a,amount,same,margin)
        p,state=cache[key,day];field='candidate_score' if role=='reverse' or state['warmup'] else role+'_score'
        names=old.f64._choose(p,field,reverse=role=='reverse' and not state['warmup']);chosen=p.set_index('ts_code').loc[names]
        rows=[];dates=[]
        for code,r in chosen.iterrows():
            used={'ts_code':code,'annual_available':r.available_at,'formation_close':day,'feature_cutoff':state.get('window_end'),'target_available_metadata':day}
            if key==KEYS[3]:used.update({'current_fiscal_end':r.end_date,'income_visible':r.p_income_visible,'income_available':r.p_income_available,'cash_visible':r.fin_visible,'cash_available':r.fin_available,'balance_visible':r.balance_detail_visible,'previous_asset_fiscal_end':r.prior64_balance_fiscal_end,'previous_asset_visible':r.prior64_balance_visible})
            dates.append(used);rows.append({'formation_date':day,'ts_code':code,'target_weight':.03,'available_at':day,'industry':r.industry,'feature':float(r[field]),'beta120':r.beta120,'circ_mv':r.circ_mv,'adv20':r.adv20})
        bonds=t[t.ts_code.isin(BONDS)].copy()
        for c,w in zip(BONDS,(.49,.21)):bonds.loc[bonds.ts_code.eq(c),'target_weight']=w
        pieces.append(pd.concat([pd.DataFrame(rows),bonds],ignore_index=True));states.append({'formation':str(day.date()),'role':role,'selected':names,'source_pool':len(p),'selected_source_dates':dates,'selected_source_values':chosen[[r+'_raw' for r in ('candidate','control','parent','extra','risk')]].reset_index().to_dict('records'),**state})
    table=pd.concat(pieces).sort_values(['formation_date','ts_code']).reset_index(drop=True);first=next(s['formation'] for s in states if not s['warmup'])
    return table,{'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60','implementation':{'version':2,'signal_start':first,'required_instruments':list(BONDS),'participation':{c:'holding' for c in BONDS}}},states

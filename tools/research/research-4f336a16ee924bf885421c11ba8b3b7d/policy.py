"""FIRE75 five economically distinct source-backed provisional definitions."""
from sources import *
ROLES={1:'candidate',0:'control',2:'parent',3:'extra',4:'risk',-1:'reverse'}
CONTROLS={k:(['control','parent','extra','risk'] if k in (KEYS[0],KEYS[4]) else ['control','parent','extra']) for k in KEYS}
def moments(x,y,v):
    xx=np.where(v,x,np.nan);yy=np.where(v,y,np.nan);xc=xx-np.nanmean(xx,0);yc=yy-np.nanmean(yy,0)
    return np.nanmean(xc*yc,0),np.nanmean(xc**2,0)
def entropy(p):return -np.sum(p*np.log2(np.maximum(p,1e-300)),axis=0)
def pool(key,f,day,ev,a,A,same,C):
    p,z,state=eligible(f,day,ev,a,A,same,C,key);roles=['candidate',*CONTROLS[key]]
    if state['warmup']:
        for role in roles:p[role+'_raw']=p.paid_yield_1y
    elif key==KEYS[0]:
        r=z['return'];v=z['pairs'];x=np.sign(r[:-1]);y=np.sign(r[1:]);n=v.sum(0);tables=np.array([((x==s)&(y==t)&v).sum(0) for s in (-1,1) for t in (-1,1)]).reshape(2,2,len(p))
        predecessor=tables.sum(1);conditional=tables/predecessor[:,None,:]
        H=(entropy(conditional.transpose(1,0,2))*predecessor/n).sum(0);unconditional=entropy(tables.sum(0)/n)
        p['candidate_raw']=-H;p['control_raw']=-unconditional;p['parent_raw']=np.where(v,y,0).sum(0)/n;p['extra_raw']=((x==y)&v).sum(0)/n;p['risk_raw']=-np.nanvar(np.where(v,r[1:],np.nan),0)
        p['entropy_pair_count']=n;p['conditional_entropy']=H;p['unconditional_entropy']=unconditional;p['persistence_fraction']=p.extra_raw
        state.update({'zero_sign_policy':'zeros excludeboth endpoints but neverbridge acrosszero/missing sessions; binary signs notthirdstate','entropy_estimator':'pluginMLE bits no finitebiascorrection; lowentropy invariantunder wholesignflip andnotmean directionalprofit','entropy_previous_sign_min':int(predecessor.min())})
    elif key==KEYS[1]:
        asset=p.prior64_balance_total_assets;D=p[['cash75_'+c for c in CONSUMPTION]].sum(1)
        p['candidate_raw']=(p.cash75_n_cashflow_act-D)/asset;p['control_raw']=p.cash75_n_cashflow_act/asset;p['parent_raw']=(p.cash75_n_cashflow_act-p.fin_c_pay_acq_const_fiolta)/asset;p['extra_raw']=-D/asset
        p['specified_DA']=D
    elif key==KEYS[2]:
        v=z['valid'];y=z['return'];b=z['broad'];s=z['sector'];yb,vb=moments(b,y,v);ys,vs=moments(s,y,v);sb,_=moments(b,s,v)
        p['candidate_raw']=-(ys*vb-yb*sb)/(vs*vb-sb**2);p['control_raw']=-ys/vs;p['parent_raw']=-yb/vb;p['extra_raw']=-np.nanvar(np.where(v,y,np.nan),0)
        p['industry_partial_beta']=-p.candidate_raw;p['industry_univariate_beta']=-p.control_raw;p['broad_univariate_beta']=-p.parent_raw
        state['max_standardized_factor_condition']=float(z['standardized_condition_number'].max())
    elif key==KEYS[3]:
        v=z['valid'];r=z['return'];p['candidate_raw']=-((r==0)&v).sum(0)/v.sum(0);p['control_raw']=np.nanmean(np.where(v,z['amount'],np.nan),0);p['parent_raw']=np.nanmedian(np.where(v,z['close'],np.nan),0);p['extra_raw']=-np.nanvar(np.where(v,r,np.nan),0)
        p['zero_return_fraction']=-p.candidate_raw
    elif key==KEYS[4]:
        asset=p.prior64_balance_total_assets;D=p[['cash75_'+c for c in CONSUMPTION]].sum(1);Q=D+p.cash75_prov_depr_assets;gap=p.cash75_im_net_cashflow_oper_act-p.cash75_net_profit
        p['candidate_raw']=(gap-Q)/asset;p['control_raw']=gap/asset;p['parent_raw']=-Q/asset;p['extra_raw']=p.cash75_im_net_cashflow_oper_act/asset;p['risk_raw']=-p.cash75_net_profit/asset
        p['specified_adjustments']=Q;p['specified_partial_reconciliation']=gap-Q
    else:raise KeyError(key)
    for role in roles:p[role+'_score']=p[role+'_raw']
    assert len(p)>=40 and int(p.groupby('industry').size().clip(upper=2).sum())>=10
    assert np.isfinite(p[[r+'_raw' for r in roles]].to_numpy(float)).all()
    return p,state
def targets(a,key,direction,f,ev,A,same,C,cache):
    role=ROLES[direction];template,receipt=stocks.targets(f,a.lane,'paid_price_common',direction=1,end=a.end);pieces=[];states=[]
    for day,t in template.groupby('formation_date',sort=True):
        day=pd.Timestamp(day)
        if(key,day)not in cache:cache[key,day]=pool(key,f,day,ev,a,A,same,C)
        p,state=cache[key,day];field='candidate_score' if role=='reverse' or state['warmup'] else role+'_score';names=old.f64._choose(p,field,reverse=role=='reverse' and not state['warmup']);chosen=p.set_index('ts_code').loc[names]
        pieces.append(old.f64._stock_rows(p,day,names,t,field))
        fields=['ts_code','industry','industry_name','end_date','available_at']
        if key in(KEYS[1],KEYS[4]):fields+=['cash75_visible','cash75_available','prior64_balance_fiscal_end','prior64_balance_total_assets','prior64_balance_visible',*['cash75_'+c for c in CONSUMPTION]]
        if key==KEYS[1]:fields+=['cash75_n_cashflow_act','fin_c_pay_acq_const_fiolta']
        if key==KEYS[4]:fields+=['cash75_im_net_cashflow_oper_act','cash75_net_profit','cash75_prov_depr_assets']
        if key==KEYS[0]and not state['warmup']:fields+=['entropy_pair_count','conditional_entropy','unconditional_entropy','persistence_fraction']
        if key==KEYS[2]and not state['warmup']:fields+=['industry_partial_beta','industry_univariate_beta','broad_univariate_beta']
        if key==KEYS[3]and not state['warmup']:fields+=['zero_return_fraction']
        states.append({'formation':str(day.date()),'role':role,'source_pool':len(p),'selected':names,'selected_source':chosen.reset_index()[fields].to_dict('records'),'selected_main_scores':chosen[field].to_dict(),**state})
    table=pd.concat(pieces).sort_values(['formation_date','ts_code']).reset_index(drop=True);start=next(s['formation']for s in states if not s['warmup'])
    return table,{'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60','implementation':{'version':2,'signal_start':start,'required_instruments':list(BONDS),'participation':{c:'holding'for c in BONDS}}},states

"""FIRE70 declarative policy; target entry awaits parent direction review."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from source_rules import ROOT,RUN,OUT,old,BONDS,load,floor,quarter_pool,price_pool
from quant_research.lanes import stocks
KEYS=('fcf_downside_weights','quarter_cash_deficit','amount_dispersion','serial_transmission','amount_move_alignment')
ROLES={1:'candidate',0:'control',2:'parent',3:'extra',-1:'reverse'}
def ranked(p,fields):
    p=p.replace([np.inf,-np.inf],np.nan);p=p[p[fields].notna().all(axis=1)].copy()
    assert len(p)>=40 and int(p.groupby('industry').size().clip(upper=2).sum())>=10
    for c in fields:p[c.replace('_raw','_score')]=stocks.residual_score(p,p[c])
    return p
def pool(key,f,day,ev,a,amount,same,q):
    base=old.prior._base_pool(f,day,ev)
    if key==KEYS[0]:
        p=floor(base,day);p=p[p.close_price*100<=23000.].copy()
        p,*_=price_pool(p,day,a,ev,amount,same)
        return ranked(p,['floor_raw']),{'warmup':False}
    if key==KEYS[1]:
        p=quarter_pool(base,day,q)
        p['candidate_raw']=p.quarter_negative_sum/p.total_assets
        p['control_raw']=p.quarter_sum/p.total_assets
        p['parent_raw']=p.floor_raw
        p['extra_raw']=p.quarter_min/p.total_assets
        return ranked(p,[r+'_raw' for r in ('candidate','control','parent','extra')]),{'warmup':False}
    needed=key in (KEYS[2],KEYS[4])
    if needed and day<pd.Timestamp('2022-07-06'):
        for r in ('candidate','control','parent','extra'):base[r+'_raw']=base.paid_yield_1y
        return ranked(base,[r+'_raw' for r in ('candidate','control','parent','extra')]),{'warmup':True}
    p,idx,v,r,A,pairs=price_pool(base,day,a,ev,amount,same,amount_needed=needed)
    r=np.where(v,r,np.nan);A=np.where(v,A,np.nan)
    n=v.sum(axis=0);means=np.nanmean(A,axis=0) if needed else None
    if key==KEYS[2]:
        p['candidate_raw']=-(np.nanvar(A,axis=0)/means**2)
        p['control_raw']=means
        p['parent_raw']=-np.nanvar(A,axis=0)
        p['extra_raw']=-np.nanmax(A,axis=0)/means
    elif key==KEYS[3]:
        left=np.where(pairs,r[:-1],np.nan);right=np.where(pairs,r[1:],np.nan)
        x=left-np.nanmean(left,axis=0);y=right-np.nanmean(right,axis=0)
        p['candidate_raw']=-np.nanmean(x*y,axis=0)
        p['control_raw']=-.5*(np.nanvar(left,axis=0)+np.nanvar(right,axis=0))
        p['parent_raw']=np.nansum(right,axis=0)
        p['extra_raw']=-np.sum(np.isfinite(right)&(right<0),axis=0)/pairs.sum(axis=0)
    elif key==KEYS[4]:
        la=np.log(A);ab=np.abs(r);xx=la-np.nanmean(la,axis=0);yy=ab-np.nanmean(ab,axis=0)
        cov=np.nanmean(xx*yy,axis=0);sd=np.nanstd(la,axis=0)*np.nanstd(ab,axis=0)
        p['candidate_raw']=np.divide(cov,sd,out=np.full(len(p),np.nan),where=sd>0)
        p['control_raw']=means
        p['parent_raw']=-np.nanmean(ab,axis=0)
        p['extra_raw']=-np.nanmean(ab/A,axis=0)
    else:raise KeyError(key)
    return ranked(p,[s+'_raw' for s in ('candidate','control','parent','extra')]),{'warmup':False,'window_sessions':120,'window_start':str(a.market.calendar[idx[0]].date()),'valid_min':int(n.min()),'adjacent_pair_min':int(pairs.sum(axis=0).min())}
def solve(S,reverse=False):
    matrix=(S+S.T)/2+np.eye(10)*1e-10;sign=-1 if reverse else 1
    fit=minimize(lambda w:float(sign*1e4*w@matrix@w),np.full(10,.1),jac=lambda w:sign*2e4*matrix@w,method='SLSQP',bounds=[(.05,.15)]*10,constraints=[{'type':'eq','fun':lambda w:float(w.sum()-1),'jac':lambda w:np.ones(10)}],options={'ftol':1e-10,'maxiter':1000})
    assert fit.success and np.isfinite(fit.x).all() and abs(fit.x.sum()-1)<1e-7 and fit.x.min()>=.05-1e-7 and fit.x.max()<=.15+1e-7,(fit.message,fit.x)
    return fit.x
def risk_weights(p,names,day,a,ev,amount,same):
    chosen=p.set_index('ts_code').loc[names].reset_index()
    z,idx,v,r,_,_=price_pool(chosen,day,a,ev,amount,same)
    assert list(z.ts_code)==names
    common=v.all(axis=1);assert common.sum()>=60,(day,common.sum())
    rr=r[common];loss=np.minimum(rr,0.)
    S=loss.T@loss/len(rr);full=np.cov(rr,rowvar=False,ddof=0);diag=np.diag(np.diag(S))
    return {role:(np.full(10,.1) if role=='parent' else solve(full if role=='extra' else diag if role=='control' else S,reverse=role=='reverse')) for role in ('candidate','control','parent','extra','reverse')},{'common_sessions':int(common.sum()),'common_dates':[str(x.date()) for x in a.market.calendar[idx[common]]],'downside_matrix':S.tolist(),'full_covariance':full.tolist(),'uncentered_loss_second_moment':True,'solver':'SLSQP exact frozen bounds,1e-10 diagonal ridge,no economic fallback; signreverse stationary solution not global maximum certificate'}
def targets(a,key,direction,f,ev,amount,same,q,cache):
    role=ROLES[direction];base,receipt=stocks.targets(f,a.lane,'paid_price_common',direction=1,end=a.end)
    pieces=[];states=[]
    for day,template in base.groupby('formation_date',sort=True):
        day=pd.Timestamp(day)
        if (key,day) not in cache:cache[key,day]=pool(key,f,day,ev,a,amount,same,q)
        p,state=cache[key,day];state=dict(state);weights=None
        if key==KEYS[0]:
            names=old.f64._choose(p,'floor_score');field='floor_raw'
            token=('weights',day)
            if token not in cache:cache[token]=risk_weights(p,names,day,a,ev,amount,same)
            w,info=cache[token];weights=dict(zip(names,.5*w[role]));state.update(info)
        else:
            field='candidate_score' if role=='reverse' else role+'_score'
            if state['warmup']:field='candidate_score'
            names=old.f64._choose(p,field,reverse=role=='reverse' and not state['warmup'])
        rows=old.f64._stock_rows(p,day,names,template,field,weights=weights)
        details={'formation':str(day.date()),'role':role,'selected':names,'source_pool':len(p),'weights':{c:float(rows.loc[rows.ts_code.eq(c),'target_weight'].iloc[0]) for c in names},**state}
        if key==KEYS[1]:details['quarter_sources']=p.set_index('ts_code').loc[names,['quarter_latest','end_date','total_assets','available_at','balance_detail_visible','quarter_negative_sum','quarter_sum','quarter_min','quarter_inputs']].reset_index().to_dict('records')
        states.append(details);pieces.append(rows)
    table=pd.concat(pieces).sort_values(['formation_date','ts_code']).reset_index(drop=True)
    start=next(s['formation'] for s in states if not s['warmup'])
    return table,{'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60','implementation':{'version':2,'signal_start':start,'required_instruments':list(BONDS),'participation':{c:'holding' for c in BONDS}}},states

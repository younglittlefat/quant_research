"""AER246 retained-prefix rules. Draft code, frozen only after direction v2."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
import aer245_frozen as PARENT
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual
CN,MID,RED,TEN='159919.SZ','510500.SH','510880.SH','511260.SH'
SECTORS=PARENT.SECTORS
COMMODITIES=('159980.SZ','159981.SZ','159985.SZ')
KINDS=('sector_cost_acceptance','style_error_cost','commodity_rc_balance','sector_stress_loss','trend_single_jump')
SOURCE_CODES={KINDS[0]:(TEN,*SECTORS),KINDS[1]:(CN,MID,RED),KINDS[2]:COMMODITIES,KINDS[3]:(TEN,CN,*SECTORS),KINDS[4]:(CN,RED)}
REQUIRED={k:{role:{c:('holding' if c==TEN or role=='fixed' else 'new_trade') for c in SOURCE_CODES[k] if not (c==CN and k in (KINDS[1],KINDS[3]))} for role in ('information','matched','fixed')} for k in KINDS}
ZERO_TOL=1e-12

def project(values,lo,hi):
    """Euclidean projection of normalized desired weights onto bounded simplex."""
    v=np.asarray(values,float);v=v/v.sum();left=float(v.min()-hi);right=float(v.max()-lo)
    for _ in range(100):
        mid=(left+right)/2
        if np.clip(v-mid,lo,hi).sum()>1:left=mid
        else:right=mid
    w=np.clip(v-(left+right)/2,lo,hi)
    require(np.isfinite(w).all() and abs(w.sum()-1)<1e-10,'simplex projection failed')
    return w

def nominal_cost(delta,scale):
    n=50000.*float(scale)*np.asarray(delta,float)
    valid=n>50000.*ZERO_TOL
    return float(np.sum(np.maximum(5.,.0003*n[valid])+.0002*n[valid])/50000.)

def rc_balance(cov):
    cov=np.asarray(cov,float);eigen=np.linalg.eigvalsh(cov)
    if not np.isfinite(cov).all() or cov.diagonal().min()<=0 or eigen.min()<=1e-12*eigen.max():return None
    def objective(w):
        var=float(w@cov@w)
        if var<=1e-28:return 1e30
        return float(np.sum((w*(cov@w)/var-1./3.)**2))
    result=minimize(objective,np.repeat(1./3.,3),method='SLSQP',bounds=[(.1,.6)]*3,constraints=[{'type':'eq','fun':lambda w:float(w.sum()-1.)}],options={'ftol':1e-12,'maxiter':300})
    w=result.x
    if not result.success or not np.isfinite(w).all() or abs(w.sum()-1.)>1e-8 or w.min()<.1-1e-8 or w.max()>.6+1e-8:return None
    require(np.isfinite(objective(w)),'invalid rc residual')
    return w,objective(w)

def quote_panels(quote):
    q=quote.copy();q.trade_date=pd.to_datetime(q.trade_date)
    return {key:q.pivot(index='trade_date',columns='ts_code',values=col).sort_index() for key,col in [('eligible','eligible'),('close','raw_close')]}

def generate(base,returns,observed,kind,role='information',panels=None):
    require(kind in KINDS and role in REQUIRED[kind],'unregistered kind/role')
    if role=='matched' and kind in KINDS[:2]:
        oldkind='sector_diagonal_shrinkage' if kind==KINDS[0] else 'style_estimated_continuation'
        return PARENT.generate(base,returns,observed,oldkind,'information')
    panels=panels or {};out=base*0.;rows=[];columns=list(base.columns);idx={c:columns.index(c) for c in SOURCE_CODES[kind]};accepted=None
    for date in base.index:
        b=base.loc[date].to_numpy(float);G=float(b.sum());risk=returns.loc[:date].tail(63).reindex(columns=columns)
        needed=set(SOURCE_CODES[kind])|set(base.columns[b>0]);seen=observed.reindex(index=risk.index,columns=sorted(needed)).fillna(False)
        ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and seen.all().all();cause='source_prefix'
        row={'formation_date':date,'kind':kind,'role':role,'base_gross':G,'risk_ready':False,'base_fallback':True,'selected':'fallback','accepted_state_preserved':True}
        fits={};history=None;solver=None
        if ready and kind==KINDS[1]:
            history=returns.loc[:date,[CN,MID,RED]].tail(83)
            ready=len(history)==83 and np.isfinite(history.to_numpy()).all() and observed.reindex(index=history.index,columns=[CN,MID,RED]).fillna(False).all().all()
            if ready:
                fits={c:PARENT.ols(history.iloc[:63],CN,c) for c in (MID,RED)};ready=all(v is not None for v in fits.values());cause='ols_degenerate'
        if ready and kind==KINDS[2]:
            eligible=panels['eligible'].reindex(index=[date],columns=list(COMMODITIES)).fillna(False).iloc[0]
            ready=bool(eligible.all());cause='formation_eligible'
            if ready:
                solver=rc_balance(risk[list(COMMODITIES)].cov().to_numpy(float));ready=solver is not None;cause='singular_or_solver'
        if ready and kind==KINDS[3]:
            bad=risk[CN]<0;row['market_negative_days']=int(bad.sum());ready=int(bad.sum())>=12;cause='fewer_than_12_market_bad_days'
        if not ready:
            out.loc[date]=b;row['fallback_reason']=cause;rows.append(row);continue
        raw=b.copy();B=float(b[columns.index(TEN)]) if TEN in columns else 0.;S=max(0.,G-B)
        row.update(risk_ready=True,base_fallback=False,bond_core=B,risk_sleeve=S)
        if kind==KINDS[0]:
            cov=risk[list(SECTORS)].cov().to_numpy(float);shrunk=.5*cov+.5*np.diag(np.diag(cov));desired=PARENT._sector_minvar(shrunk)
            if role=='fixed':w=np.repeat(1./6,6);row.update(selected='fixed',updated=False)
            elif S<=ZERO_TOL:
                w=desired if accepted is None else accepted.copy();row.update(selected='zero_sleeve',updated=False,risk_utility_proxy=0.,nominal_update_cost=0.)
            elif accepted is None:
                accepted=desired.copy();w=accepted.copy();row.update(selected='initialize',updated=True,risk_utility_proxy=0.,nominal_update_cost=0.)
            else:
                gain=.5*10.*20.*S*S*float(accepted@shrunk@accepted-desired@shrunk@desired);cost=nominal_cost(abs(desired-accepted),S)
                update=gain>cost and np.max(abs(desired-accepted))>ZERO_TOL
                if update:accepted=desired.copy()
                w=accepted.copy();row.update(selected='accept' if update else 'retain',updated=update,risk_utility_proxy=gain,nominal_update_cost=cost)
            raw[:]=0.;raw[columns.index(TEN)]=B
            for c,wc in zip(SECTORS,w):raw[idx[c]]=S*wc
            row['internal_weights']=str({c:float(wc) for c,wc in zip(SECTORS,w)})
        elif kind==KINDS[1]:
            signal=history.iloc[63:];errors={c:float((signal[c]-fits[c][0]-fits[c][1]*signal[CN]).sum()) for c in (MID,RED)};diff=errors[MID]-errors[RED];desired=.5 if abs(diff)<=ZERO_TOL else .7 if diff>0 else .3
            if role=='fixed':share=.5;updated=False;gain=cost=0.
            elif G<=ZERO_TOL:
                share=.5 if accepted is None else accepted;updated=False;gain=cost=0.
            else:
                initial=accepted is None
                if initial:accepted=.5
                delta=abs(desired-accepted);gain=G*delta*abs(diff);cost=nominal_cost([delta,delta],G);updated=not initial and delta>ZERO_TOL and gain>cost
                if updated:accepted=desired
                share=accepted
            raw[:]=0.;raw[idx[MID]]=G*share;raw[idx[RED]]=G*(1-share)
            row.update(selected='mid' if share>.5 else 'red' if share<.5 else 'half',mid_share=share,error_mid=errors[MID],error_red=errors[RED],error_difference=diff,desired_mid_share=desired,updated=updated,opportunity_proxy=gain,nominal_update_cost=cost)
        elif kind==KINDS[2]:
            cov=risk[list(COMMODITIES)].cov().to_numpy(float)
            if role=='information':w=solver[0]
            elif role=='matched':w=project(1./np.sqrt(np.diag(cov)),.1,.6)
            else:w=np.repeat(1./3.,3)
            var=float(w@cov@w);rc=w*(cov@w)/var
            raw[:]=0.
            for c,wc in zip(COMMODITIES,w):raw[idx[c]]=G*wc
            row.update(selected=role,internal_weights=str(dict(zip(COMMODITIES,map(float,w)))),normalized_rc=str(dict(zip(COMMODITIES,map(float,rc)))),rc_squared_residual=float(np.sum((rc-1./3.)**2)),bound_hits=int(np.sum((abs(w-.1)<=1e-8)|(abs(w-.6)<=1e-8))))
        elif kind==KINDS[3]:
            loss=-risk[list(SECTORS)].clip(upper=0)
            values=loss.loc[risk[CN]<0].mean().to_numpy(float) if role=='information' else loss.mean().to_numpy(float)
            w=np.repeat(1./6.,6) if role=='fixed' else project(1./np.maximum(values,1e-8),.05,.35)
            raw[:]=0.;raw[columns.index(TEN)]=B
            for c,wc in zip(SECTORS,w):raw[idx[c]]=S*wc
            row.update(selected=role,loss_values=str(dict(zip(SECTORS,map(float,values)))),internal_weights=str(dict(zip(SECTORS,map(float,w)))))
        else:
            L=np.log1p(risk[CN].to_numpy(float));total=float(L.sum());largest=float(L.max());robust=total-largest
            share=.5 if role=='fixed' else .7 if total>0 and (role=='matched' or robust>0) else .3
            raw[:]=0.;raw[idx[CN]]=G*share;raw[idx[RED]]=G*(1-share)
            row.update(selected='cn' if share>.5 else 'red' if share<.5 else 'half',cn_share=share,log_total63=total,log_max63=largest,log_without_max63=robust,only_possible_difference=bool(0<total<=largest))
        target,factor,ceiling=PARENT._risk_cap(b,raw,risk.cov().to_numpy(float));out.loc[date]=target;row.update(risk_scale=factor,base_variance=ceiling,target_gross=float(target.sum()),raw_gross=float(raw.sum()));rows.append(row)
    return out,pd.DataFrame(rows)

def prepare(request):
    prepared=aer_actual.prepare(request);config=request['config']
    def panel(key):
        frame=pd.read_parquet(verify_ref(config[key],request['workspace']))
        if 'trade_date' in frame.columns:frame.trade_date=pd.to_datetime(frame.trade_date);frame=frame.set_index('trade_date')
        frame.index=pd.to_datetime(frame.index);return frame
    quote=pd.read_parquet(verify_ref(config['quote_ref'],request['workspace']));t,receipt=generate(prepared['targets'],panel('risk_returns_ref'),panel('observed_ref'),config['kind'],config['role'],quote_panels(quote))
    first=receipt.loc[receipt.risk_ready,'formation_date'];require(len(first)>0,'no source ready dates');participation=REQUIRED[config['kind']][config['role']]
    prepared.update(targets=t,details={'decisions':prepared['sessions'],'receipt':receipt,'implementation':{'version':2,'signal_start':pd.Timestamp(first.iloc[0]).date().isoformat(),'required_instruments':list(participation),'participation':participation}})
    return prepared
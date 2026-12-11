"""FIRE71 source-specific five mechanisms, awaiting parent freeze review."""
from sources_v3 import *
KEYS=('amount_order','broader_customer_credit','quarter_cfo_change','float_fraction_change','amount_next_downside')
ROLES={1:'candidate',0:'control',2:'parent',3:'extra',-1:'reverse'}
def load(a):
    f=pd.read_parquet(OUT/'source-frame-v3.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet');cash,same=amount(a)
    return f,ev,cash,same
def ranked(p):
    fields=[r+'_raw' for r in ('candidate','control','parent','extra')]
    assert np.isfinite(p[fields].to_numpy(float)).all()
    assert len(p)>=40 and int(p.groupby('industry').size().clip(upper=2).sum())>=10
    for c in fields:p[c.replace('_raw','_score')]=stocks.residual_score(p,p[c])
    return p
def corr(x,y):
    x=x-np.nanmean(x,axis=0);y=y-np.nanmean(y,axis=0)
    sd=np.nanstd(x,axis=0)*np.nanstd(y,axis=0)
    assert np.isfinite(sd).all() and (sd>0).all()
    return np.nanmean(x*y,axis=0)/sd
def quantize(x):return np.rint(np.asarray(x)/1e-5)*1e-5
def pool(key,f,day,ev,a,cash,same,q):
    p=base(f,day,ev)
    if key in (KEYS[0],KEYS[3],KEYS[4]) and day<pd.Timestamp('2022-07-06'):
        for role in ('candidate','control','parent','extra'):p[role+'_raw']=p.paid_yield_1y
        return ranked(p),{'warmup':True}
    state={'warmup':False}
    if key==KEYS[1]:
        p=credit(p,day);asset=p.prior64_balance_total_assets;receipt=p.fin_c_fr_sale_sg-p.prior_fin_c_fr_sale_sg
        expansion=(p.accounts_receiv+p.credit71_notes_receiv+p.credit71_receiv_financing)-(p.prior64_balance_accounts_receiv+p.prior_credit71_notes_receiv+p.prior_credit71_receiv_financing)
        p['candidate_raw']=(receipt-expansion.clip(lower=0))/asset;p['control_raw']=receipt/asset
        p['parent_raw']=(receipt-(p.accounts_receiv-p.prior64_balance_accounts_receiv).clip(lower=0))/asset;p['extra_raw']=-expansion.clip(lower=0)/asset
    elif key==KEYS[2]:
        p=quarter(p,day,q);asset=p.prior64_balance_total_assets
        p['candidate_raw']=(p.quarter_current-p.quarter_prior)/asset;p['control_raw']=p.quarter_current/asset
        p['parent_raw']=p.quarter_prior/asset;p['extra_raw']=(p.fin_n_cashflow_act-p.prior_fin_n_cashflow_act)/asset
        state['quarter_end_counts']=p.quarter_end.astype(str).value_counts().to_dict()
    elif key==KEYS[3]:
        p=float_pool(p,day,f,a)
        p['candidate_raw']=-quantize(p.float_current-p.float_prior);p['control_raw']=-quantize(p.float_current)
        p['parent_raw']=-quantize(p.float_prior);p['extra_raw']=-quantize(p.float_total_share_growth)
        state['quantized_zero_change']=int(p.candidate_raw.eq(0).sum());state['exact_lag_date']=str(p.float_lag_date.iloc[0].date());state['precision']=1e-5
    else:
        p,idx,v,r,A,pairs=prices(p,day,a,ev,cash,same,downside=key==KEYS[4])
        A=np.where(v,A,np.nan);la=np.log(A);loss=np.maximum(-r,0)
        lx=np.where(pairs,la[:-1],np.nan);rx=np.where(pairs,la[1:],np.nan);dy=np.where(pairs,loss[1:],np.nan)
        if key==KEYS[0]:
            p['candidate_raw']=corr(lx,rx);p['control_raw']=np.nanmean(A,axis=0)
            p['parent_raw']=-np.nanvar(A,axis=0)/np.nanmean(A,axis=0)**2;p['extra_raw']=-np.nanmax(A,axis=0)/np.nanmean(A,axis=0)
        elif key==KEYS[4]:
            p['candidate_raw']=-corr(lx,dy);p['control_raw']=-corr(rx,dy)
            p['parent_raw']=-np.nanmean(dy,axis=0);p['extra_raw']=np.nanmean(np.where(pairs,A[:-1],np.nan),axis=0)
        else:raise KeyError(key)
        state.update({'window_start':str(a.market.calendar[idx[0]].date()),'window_sessions':120,'valid_min':int(v.sum(0).min()),'adjacent_pairs_min':int(pairs.sum(0).min()),'downside_variance_filter':key==KEYS[4]})
    return ranked(p),state
def targets(a,key,direction,f,ev,cash,same,q,cache):
    role=ROLES[direction];base_targets,receipt=stocks.targets(f,a.lane,'paid_price_common',direction=1,end=a.end)
    pieces=[];states=[]
    for day,template in base_targets.groupby('formation_date',sort=True):
        day=pd.Timestamp(day)
        if (key,day) not in cache:cache[key,day]=pool(key,f,day,ev,a,cash,same,q)
        p,state=cache[key,day];field='candidate_score' if role=='reverse' or state['warmup'] else role+'_score'
        names=old.f64._choose(p,field,reverse=role=='reverse' and not state['warmup'])
        chosen=p.set_index('ts_code').loc[names];rows=[];source_dates=[]
        for code,r in chosen.iterrows():
            available_at=r.available_at
            date_record={'ts_code':code,'annual_available':r.available_at,'formation_close_inputs_date':day}
            if key==KEYS[2]:
                available_at=max(available_at,r.quarter_current_available,r.quarter_prior_available)
                date_record.update({'quarter_current_available':r.quarter_current_available,'quarter_prior_available':r.quarter_prior_available})
            elif key==KEYS[1]:
                available_at=max(available_at,r.credit71_available,r.prior_credit71_available,r.fin_available,r.prior_fin_available)
                date_record.update({'credit_current_available':r.credit71_available,'credit_prior_available':r.prior_credit71_available,'receipt_current_available':r.fin_available,'receipt_prior_available':r.prior_fin_available})
            if not state['warmup'] and key in (KEYS[0],KEYS[3],KEYS[4]):available_at=max(available_at,day)
            date_record['target_available_metadata']=available_at;assert available_at<=day
            source_dates.append(date_record)
            rows.append({'formation_date':day,'ts_code':code,'target_weight':.04,'available_at':available_at,'industry':r.industry,'feature':float(r[field]),'beta120':r.beta120,'circ_mv':r.circ_mv,'adv20':r.adv20})
        bonds=template[template.ts_code.isin(BONDS)].copy()
        for code,w in zip(BONDS,(.42,.18)):bonds.loc[bonds.ts_code.eq(code),'target_weight']=w
        pieces.append(pd.concat([pd.DataFrame(rows),bonds],ignore_index=True))
        states.append({'formation':str(day.date()),'role':role,'selected':names,'source_pool':len(p),'weights':dict.fromkeys(names,.04),'selected_source_dates':source_dates,'selected_source_values':chosen[[r+'_raw' for r in ('candidate','control','parent','extra')]].reset_index().to_dict('records'),**state})
    table=pd.concat(pieces).sort_values(['formation_date','ts_code']).reset_index(drop=True)
    start=next(s['formation'] for s in states if not s['warmup'])
    return table,{'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60','implementation':{'version':2,'signal_start':start,'required_instruments':list(BONDS),'participation':{c:'holding' for c in BONDS}}},states

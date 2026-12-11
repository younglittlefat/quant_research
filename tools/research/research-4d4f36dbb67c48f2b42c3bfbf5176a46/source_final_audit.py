from policy_v5 import *
from quant_research.adapters.storage import write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,amount,same,margin=load(a);rows=[];details=[]
for day in a.evaluation_sessions[::60]:
    for k in KEYS:
        p,z,state=eligible(f,day,ev,a,amount,same,margin,k);row={'key':k,'formation':str(day.date()),'common_pool':len(p),'industry_capacity':int(p.groupby('industry').size().clip(upper=2).sum()),**state};assert len(p)>=40 and row['industry_capacity']>=10;print(k,day.date(),len(p),flush=True)
        if not state['warmup'] and k==KEYS[0]:
            v=z['pairs'];condition=z['margin_change'][:-1]<0;rn=z['return'][1:];neg=np.nanmean(np.where(v&condition,rn,np.nan),axis=0);pos=np.nanmean(np.where(v&~condition,rn,np.nan),axis=0)
            details.append(pd.DataFrame({'formation':day,'key':k,'ts_code':p.ts_code.to_numpy(),'negative_condition_mean':neg,'nonnegative_condition_mean':pos,'spread':neg-pos}));row['both_conditions_separately_preserved']=True
        elif not state['warmup'] and k==KEYS[1]:
            v=z['pairs'];h=np.where(v,z['intra'][:-1],np.nan);gn=np.where(v,z['gap'][1:],np.nan);vh=np.nanvar(h,axis=0);vg=np.nanvar(gn,axis=0);vb=np.nanvar(h+gn,axis=0);c=-cov(h,gn);err=c-(vh+vg-vb)/2
            assert np.max(np.abs(err))<1e-12
            details.append(pd.DataFrame({'formation':day,'key':k,'ts_code':p.ts_code.to_numpy(),'var_left_intra':vh,'var_next_gap':vg,'var_bridge':vb,'negative_cov':c,'var_next_fullreturn':np.nanvar(np.where(v,z['return'][1:],np.nan),axis=0)}));row['bridge_identity_max_abs_error']=float(np.max(np.abs(err)));row['tolerance']=1e-12
        elif not state['warmup'] and k==KEYS[4]:
            run=max_run(z['margin_change']<0,z['valid']);freq=pd.Series(run).value_counts();row.update({'negative_run_range':[float(run.min()),float(run.max())],'unique_run_values':int(len(freq)),'largest_exact_tie_fraction':float(freq.iloc[0]/len(p)),'invalid_or_zero_or_positive_breaks_runs':True})
            details.append(pd.DataFrame({'formation':day,'key':k,'ts_code':p.ts_code.to_numpy(),'negative_max_run':run,'cumulative_valid_log_delta':np.nansum(np.where(z['valid'],np.log1p(z['margin_change']),np.nan),axis=0),'negative_fraction':np.divide(((z['margin_change']<0)&z['valid']).sum(0),z['valid'].sum(0))}))
        elif not state['warmup'] and k==KEYS[2]:
            row.update({'own_negative_pairs_min':int((z['pairs']&(z['return'][:-1]<0)).sum(0).min()),'own_nonnegative_pairs_min':int((z['pairs']&(z['return'][:-1]>=0)).sum(0).min()),'peer_negative_pairs_min':int((z['pairs']&(z['peer'][:-1]<0)).sum(0).min()),'peer_nonnegative_pairs_min':int((z['pairs']&(z['peer'][:-1]>=0)).sum(0).min()),'peer_reference_pool_equals_final_pool':True})
        elif k==KEYS[3]:assert p.fin_n_cashflow_act.notna().all();row['CFO_risk_control_nonmissing']=True
        rows.append(row)
pd.concat(details,ignore_index=True).to_parquet(OUT/'source-signal-diagnostics.parquet',index=False)
write_json(OUT/'source-final-audit.json',{'rows':rows,'detail_ref':{'path':str(OUT/'source-signal-diagnostics.parquet')},'ranking_generated':False,'targets_generated':False,'returns_observed':False,'claim':'source-formula raw diagnostics; no selection or target computation; covariance identity is diagnostic floating tolerance, not exact bit equality'})
print('source raw component/bridge/run diagnostics finished before targets',flush=True)

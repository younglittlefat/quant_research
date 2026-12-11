from sources_v3 import *
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.adapters.storage import write_json,file_hash
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,cash,same,balance=load(a)
rows=[];identity=[]
for day in a.evaluation_sessions[::60]:
    row={'formation':str(day.date())}
    for k in KEYS:
        p,z,state=eligible(f,day,ev,a,cash,same,balance,k)
        capacity=int(p.groupby('industry').size().clip(upper=2).sum());assert len(p)>=40 and capacity>=10,(day,k,len(p),capacity)
        row[k]={'common_pool':len(p),'industry_capacity2':capacity,**state}
        if k==KEYS[2] and not state['warmup']:row[k]['negative_margin_sessions_min']=int(z['margin_negative'].sum(0).min())
        if k==KEYS[3] and not state['warmup']:
            v=z['valid'];g=np.where(v,z['gap'],np.nan);h=np.where(v,z['intra'],np.nan);r=np.where(v,z['return'],np.nan)
            cov=np.nanmean((g-np.nanmean(g,axis=0))*(h-np.nanmean(h,axis=0)),axis=0)
            rhs=(np.nanvar(g,axis=0)+np.nanvar(h,axis=0)-np.nanvar(g+h,axis=0))/2
            assert np.allclose(r,g+h,rtol=1e-10,atol=1e-12,equal_nan=True)
            assert np.allclose(-cov,rhs,rtol=1e-8,atol=1e-12)
            identity.append({'formation':str(day.date()),'pool':len(p),'max_return_log_identity_abs':float(np.nanmax(np.abs(r-g-h))),'max_cov_identity_abs':float(np.max(np.abs(-cov-rhs)))})
        if k==KEYS[4] and not state['warmup']:
            error=np.where(z['valid'],z['margin_balance']-z['margin_prior_balance']-z['loan_borrow']+z['loan_repay'],np.nan)
            row[k]['borrow_repay_balance_identity']={'max_absolute_CNY':float(np.nanmax(np.abs(error))),'nonnull':int(np.isfinite(error).sum()),'nonzero_gt_1yuan':int(np.nansum(np.abs(error)>1)),'q99_abs_CNY':float(np.nanquantile(np.abs(error),.99)),'interpretation':'Reported broker totals can differ; no imputed adjustment, same raw rows retained.'}
    rows.append(row);print(row,flush=True)
write_json(OUT/'source-audit-v3.json',{'run_id':RUN,'rows':rows,'offset_covariance_identity':identity,'targets_generated':False,'rankings_generated':False,'returns_observed':False,'source_identities':a.sources,'units':{'financial':'CNY; exact upstream fin immutable annual source','amount':'native quotes amount thousandCNY times1000, CNY','margin':'rzye/rzmre/rzche all raw CNY; rates use SAME previous raw rzye; rawCNY correlation directly controls shared divisor','prices':'native open/close/prevclose log returns; same valid full day','lots':'100share; legal close*100<=43000; native14 positive quantity slots'},'timing':'Annual next trading session after maxann/fann;550day expiry.03/05 margin cutoff formation previous trading session, T published T+1 morning.120 actual sessions90valid60finalmask adjacent pairs;01 all lag/same/opposite arrow roles same pairs,04 same full day,05 all four roles same rows and raw/rate std>0.Original vendor first-vintage PIT unproven.','source_rules_ref':{'path':str(Path(__file__).with_name('sources_v3.py')),'sha256':file_hash(Path(__file__).with_name('sources_v3.py'))},'required_keys':list(KEYS)})
print('source v3 windows/common masks and return-covariance identity audited; no targets or returns',flush=True)

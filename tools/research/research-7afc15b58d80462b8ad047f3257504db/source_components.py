from sources import *
from quant_research.adapters.storage import write_json,file_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,m=load(a);rows=[];details=[]
for day in a.evaluation_sessions[::60]:
    for key in (KEYS[0],KEYS[4]):
        p,z,state=eligible(f,day,ev,a,A,same,m,key)
        if state['warmup']:continue
        v=z['valid'];row={'key':key,'formation':str(day.date()),'pool':len(p)}
        if key==KEYS[0]:
            d=np.maximum(-z['margin_logchange'],0);n=((d>0)&v).sum(0);s=np.nansum(d,0);c=np.where(v&(d>0),d,np.nan);cv2=np.nanvar(c,axis=0)/np.nanmean(c,axis=0)**2;H=np.nansum(d*d,0)/s**2
            err=H-(1+cv2)/n;assert abs(err).max()<1e-12
            detail=pd.DataFrame({'ts_code':p.ts_code.to_numpy(),'valid_sessions':v.sum(0),'positive_decline_count':n,'decline_frequency':n/v.sum(0),'positive_decline_CV2':cv2,'HHI':H,'identity_error':err})
            row.update({'identity_max_abs_error':float(abs(err).max()),'tolerance':1e-12,'decline_count_range':[int(n.min()),int(n.max())],'valid_range':[int(v.sum(0).min()),int(v.sum(0).max())],'CV2_range':[float(cv2.min()),float(cv2.max())],'HHI_range':[float(H.min()),float(H.max())],'exact_unique':{c:int(detail[c].nunique()) for c in ('HHI','positive_decline_count','positive_decline_CV2')}})
        else:
            x=z['peer'];y=z['return'];out={}
            for label,valid in (('positive',v&(x>0)),('negative',v&(x<0)),('all',v)):
                xx=np.where(valid,x,np.nan);yy=np.where(valid,y,np.nan);vx=np.nanvar(xx,axis=0);b=np.nanmean((xx-np.nanmean(xx,axis=0))*(yy-np.nanmean(yy,axis=0)),axis=0)/vx
                out[label+'_count']=valid.sum(0);out[label+'_peer_variance']=vx;out[label+'_beta']=b
            detail=pd.DataFrame({'ts_code':p.ts_code.to_numpy(),**out});row.update({'ownpairedmask_each_beta':True,'peer_final_pool':len(p),'positive_count_min':int(out['positive_count'].min()),'negative_count_min':int(out['negative_count'].min()),'positive_var_min':float(out['positive_peer_variance'].min()),'negative_var_min':float(out['negative_peer_variance'].min())})
        detail['key']=key;detail['formation']=day;details.append(detail);rows.append(row)
pd.concat(details,ignore_index=True).to_parquet(OUT/'source-component-proof.parquet',index=False)
write_json(OUT/'source-component-proof.json',{'rows':rows,'proof_ref':{'path':str(OUT/'source-component-proof.parquet'),'sha256':file_hash(OUT/'source-component-proof.parquet')},'ranking_generated':False,'targets_generated':False,'returns_observed':False,'identity_is_diagnostic_float_tolerance':True})
print('FIRE74 source HHI identity andownmask beta components checked',flush=True)

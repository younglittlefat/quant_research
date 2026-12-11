from policy import *
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,C=load(a);rows=[]
for key in KEYS:
 for day in a.evaluation_sessions[::60]:
  p,z,st=eligible(f,day,ev,a,A,same,C,key)
  row={'key':key,'formation':str(day.date()),'pool':len(p),'warmup':st['warmup']}
  if st['warmup']:rows.append(row);continue
  if key==KEYS[0]:
   y,b,vy,vb=z['yc'],z['bc'],z['vy'],z['vb'];beta=np.nanmean(y*b,0)/vb;den=np.sqrt(vy)*vb;direct=np.nanmean(y*b*b,0)/den;lin=beta*np.nanmean(b**3,0)/den;orth=np.nanmean((y-b*beta)*b*b,0)/den
   row.update({'sameownmask_count_min':int(z['valid'].sum(0).min()),'centered_mean_max':float(np.nanmax(np.abs(np.nanmean(y,0)))),'linear_beta_peer_third_component_meanabs':float(np.nanmean(abs(lin))),'orthogonal_component_meanabs':float(np.nanmean(abs(orth))),'coskew_decomposition_max_abs_error':float(np.nanmax(abs(direct-lin-orth))),'identity':'coskew=beta*E[b^3]/(sqrt(Vy)*Vb)+E[(y-beta*b)*b^2]/(sqrt(Vy)*Vb);diagnostic no ranking/residualcandidate'})
  elif key==KEYS[3]:
   d=p.cash76_decr_def_inc_tax_assets;l=p.cash76_incr_def_inc_tax_liab;net=(d+l).abs();gross=d.abs()+l.abs();ratio=net/gross.replace(0,np.nan)
   row.update({'opposite_sign_count':int((d*l<0).sum()),'exact_cancel_nonzero_count':int((net.eq(0)&gross.gt(0)).sum()),'zero_both_count':int(gross.eq(0).sum()),'median_net_to_gross':float(ratio.median()),'net_to_gross_min':float(ratio.min())})
  else:
   cols=FIELD_SETS[key];row['component_sums_cny']={c:float(p['cash76_'+c].sum()) for c in cols}
  rows.append(row)
write_json(OUT/'formula-source-probe-v1.json',{'rows':rows,'source_ref':reference(OUT/'source-frame-v3.parquet'),'rankings_generated':False,'targets_generated':False,'returns_observed':False,'no_new_formula_or_control':'source/formula components only; frozenprovisionaldefinitions kept'})
print('formula componentprobe',len(rows),flush=True)

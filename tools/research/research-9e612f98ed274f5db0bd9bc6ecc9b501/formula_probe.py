"""Read source values and algebra only, without selectors or targets."""
import ast
from policy import *
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
for fn in Path(__file__).parent.glob('*.py'):ast.parse(fn.read_text(encoding='utf-8-sig'),filename=str(fn))
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,C,O,U,same=load(a);rows=[]
for key in KEYS:
 for day in a.evaluation_sessions[::60]:
  p,z,st=pool(key,f,day,ev,a,C,O,U,same)
  row={'key':key,'formation':str(day.date()),'pool':len(p),'warmup':st['warmup'],'score_stats':{r:{'min':float(p[r+'_raw'].min()),'max':float(p[r+'_raw'].max()),'unique':int(p[r+'_raw'].nunique())}for r in ['candidate',*CONTROLS[key]]}}
  if key==KEYS[2]and not st['warmup']:
   x=z['return'][1:];n1=z['negative'].sum(0);n2=z['positive'].sum(0);pi=n1/(n1+n2);m1,v1,_=moments(x,z['negative']);m2,v2,_=moments(x,z['positive']);_,v,_=moments(x,z['negative']|z['positive'])
   err=np.max(np.abs(v-(pi*v1+(1-pi)*v2+pi*(1-pi)*(m1-m2)**2)));assert err<1e-14
   row['mixture_variance_identity_max_error']=float(err);row['negative_positive_counts']=[int(n1.min()),int(n1.max()),int(n2.min()),int(n2.max())]
  if key==KEYS[4]and not st['warmup']:
   err=np.max(np.abs(-p.candidate_raw.to_numpy()*p.population_variance.to_numpy()**2-p.fourth_moment.to_numpy()));assert err<1e-16
   row['kurtosis_identity_max_error']=float(err)
  if key==KEYS[0]and not st['warmup']:
   cov=z['centered'].T@z['centered']/len(z['idx']);row['diagonal_variance_error']=float(np.max(np.abs(np.diag(cov)+p.control_raw.to_numpy())))
  rows.append(row)
 print(key,'formulafinite',len([r for r in rows if r['key']==key]),flush=True)
write_json(OUT/'input-formula-probe-v1.json',{'rows':rows,'policy_ref':reference(Path(__file__).with_name('policy.py')),'sources_ref':reference(Path(__file__).with_name('sources.py')),'same_pool_mask_ref':reference(OUT/'source-common-pool-v3.parquet'),'rankings_generated':False,'targets_generated':False,'returns_observed':False,'AST_all_current_private_scripts_passed':True,'sourcecalls':0})

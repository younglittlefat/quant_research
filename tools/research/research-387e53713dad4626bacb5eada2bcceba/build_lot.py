from common import *
import json,py_compile,shutil
from quant_research.adapters.central import CentralStore
original=CODE/'provider.py';s=original.read_text(encoding='utf8');insert='''
def feasible_gold_fraction(vb,vg,c,k,objective_cross):
 # Current retained Base has zero GOLD. Feasibility is on final true-S cap.
 if not np.isfinite([vb,vg,c,k,objective_cross]).all() or vb<=TINY or not 0<k<=1:return 0.,'zero_or_invalid_budget'
 A=vb-k*k*(vb+vg-2*c);B=-2*k*k*(c-vb);C=-k*k*vb
 roots=np.roots([A,B,C]) if abs(A)>TINY else np.roots([B,C]) if abs(B)>TINY else np.array([])
 if not np.isfinite(roots).all():return 0.,'unreliable_roots'
 cuts=sorted(set([k,1.]+[float(z.real) for z in roots if abs(z.imag)<=1e-12 and k<=z.real<=1]))
 def variance(a,cross):return (1-a)**2*vb+a*a*vg+2*a*(1-a)*cross
 def feasible(a):
  v=variance(a,c)
  return v>TINY and a*min(1.,np.sqrt(vb/v))>=k-1e-14
 objective_opt=gold_fraction(vb,vg,objective_cross);options=[0.]
 for lo,hi in zip(cuts[:-1],cuts[1:]):
  if feasible((lo+hi)/2):options.append(float(np.clip(objective_opt,lo,hi)))
 for a in cuts:
  if feasible(a):options.append(a)
 best=0.;bestv=vb
 for a in sorted(set(options)):
  if a>0 and feasible(a):
   v=variance(a,objective_cross)
   if v<bestv:best=a;bestv=v
 if best==0:return 0.,'zero_optimum_or_empty_feasible'
 if not feasible(best):return 0.,'final_cap_feasibility_degenerate'
 return best,'nonzero_final_cap_feasible'
'''
s=s.replace('def quote_panels(q):',insert+'\ndef quote_panels(q):')
s=s.replace("a=1. if role=='gold' else .5 if role=='fixed' else gold_fraction(vb,vg,0. if role=='matched' else c);raw=(1-a)*b+a*g;", "k=(100*float(panels['close'].at[date,GOLD])+5)/50000;lot_reason='static_control';a=1. if role=='gold' else .5 if role=='fixed' else 0.\n   if role in ('information','matched'):a,lot_reason=feasible_gold_fraction(vb,vg,c,k,0. if role=='matched' else c)\n   raw=(1-a)*b+a*g;test_t,test_f,_=risk_cap(b,raw,cov)\n   if role in ('information','matched') and a>0 and (a*test_f<k-1e-14 or float(raw@cov@raw)<=TINY):a=0.;raw=b.copy();lot_reason='selected_solution_degenerate_to_base'\n   row.update(gold_lot_min_fraction=k,gold_lot_projection_reason=lot_reason,final_gold_fraction=float(raw[idx[GOLD]]*test_f) if a>0 else 0.); ")
(CODE/'provider_lot.py').write_text(s,encoding='utf8',newline='\n');py_compile.compile(str(CODE/'provider_lot.py'),cfile=str(ART/'provider_lot.pyc'),doraise=True)
for stem in ('analyze','mechanism_audit'):
 s=(CODE/(stem+'.py')).read_text(encoding='utf8').replace("read_json(ART/'frozen-designs.json')", "read_json(ART/(sys.argv[2] if len(sys.argv)>2 else 'frozen-designs.json'))")
 (CODE/(stem+'_v2.py')).write_text(s,encoding='utf8',newline='\n');py_compile.compile(str(CODE/(stem+'_v2.py')),cfile=str(ART/(stem+'_v2.pyc')),doraise=True)
n='reports/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a/candidates/AER247-05/plan.md';p=ROOT/n;store=CentralStore();dest=ART/'restored-originals/history'/n;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(store.resolve(file_hash(p)),dest);assert file_hash(dest)==file_hash(p);write_json(ART/'capital-repair-history.json',{'old_plan_ref':ref(p),'original_sha_readback_ref':ref(dest),'difference':'AER247-05 raises TEN lot by reducing fixedCN20/TEN80; current solves Base/GOLD GMV over finalcap feasible set including zero, never forces a buy. Same economic item02 repair, original zeroaccount failure not extra N.'})
print(json.dumps({'lot_provider':ref(CODE/'provider_lot.py'),'history':ref(ART/'capital-repair-history.json')}))

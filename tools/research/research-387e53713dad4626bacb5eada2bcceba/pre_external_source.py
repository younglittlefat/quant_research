from common import *
import json,numpy as np,pandas as pd,shutil
from quant_research.adapters.central import CentralStore
m=read_json(ART/'contract.json');raw=[json.loads(z) for z in Path(m['benchmarks']['deployed']['config']['decisions_ref']['path']).read_text(encoding='utf8').splitlines()];rows=[]
for r in raw:
 if not '2021-07-01'<=r['as_of_date']<='2023-12-29':continue
 weights=r['decision']['target_weights'];md=r['decision']['metadata'];picked=None
 for label in ('latest_rebalance_event','latest_trace'):
  z=md.get(label,{})
  if 'relative_guarded_broad_weight' not in z or 'broad_target' not in z or 'reference_target' not in z:continue
  B,R=z['broad_target'],z['reference_target'];q=float(z.get('external_guarded_broad_weight',z.get('used_broad_weight',float('nan'))));expected={B:q,R:1-q} if B!=R else {B:1.}
  if label=='latest_rebalance_event' and 'weights' in z:
   ew=z['weights'];match=all(abs(float(ew.get(c,0))-float(weights.get(c,0)))<5e-9 for c in set(ew)|set(weights))
  else:match=all(abs(float(expected.get(c,0))-float(weights.get(c,0)))<5e-9 for c in set(expected)|set(weights))
  if match and np.isfinite(z['relative_guarded_broad_weight']) and 0<=z['relative_guarded_broad_weight']<=1:picked={'selected_metadata':label,'broad':B,'reference':R,'pre_external_budget_u':float(z['relative_guarded_broad_weight']),'identity_and_external_target_agree':True};break
 rows.append({'date':r['as_of_date'],'score':md['model_score'],'score_date':md['model_score_date'],'basis_date':md['latest_decision_basis_date'],'selection':picked})
assert len(rows)==609 and all(r['selection'] for r in rows)
write_json(ART/'base-pre-external-budget-source.json',{'rows':rows,'source_ref':m['benchmarks']['deployed']['config']['decisions_ref'],'matched609':True,'u_min':min(r['selection']['pre_external_budget_u'] for r in rows),'u_max':max(r['selection']['pre_external_budget_u'] for r in rows),'candidate_targets_not_computed':True})
s=CentralStore();names=['reports/research-82363f2af56c47d2acab6975598d0ac5/candidates/AER245-01/plan.md','reports/research-82363f2af56c47d2acab6975598d0ac5/candidates/AER245-03/plan.md','reports/research-82363f2af56c47d2acab6975598d0ac5/candidates/AER245-03/review.md','tools/research/research-82363f2af56c47d2acab6975598d0ac5/provider-bound.py','reports/research-3ca2a28961a14363ab020bab0fbc892d/plan.md','reports/research-d3d9395c5cd140eb8cfba68941b49a0e/plan.md','reports/research-dbb40c97f2bd47c9bcc902bb4f8ed928/plan.md','reports/aer-price-transmission-review.md'];resolved=s.resolve_many(file_hash(ROOT/n) for n in names);refs=[]
for n in names:
 p=ROOT/n;dest=ART/'restored-originals/history'/n;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(resolved[file_hash(p)],dest);assert file_hash(dest)==file_hash(p);refs.append({'git_ref':ref(p),'restored_ref':ref(dest)})
write_json(ART/'precise-additional-history.json',{'originals':refs,'all_nas_verified':True});cap=read_json(ART/'gap-field-capability.json');print(json.dumps({'base_u':ref(ART/'base-pre-external-budget-source.json'),'matched':609,'u_range':[min(r['selection']['pre_external_budget_u'] for r in rows),max(r['selection']['pre_external_budget_u'] for r in rows)],'gap_source_ready':cap['source_ready_days'],'gap_min_counts':{c:{f:min(z['counts'][c][f] for z in cap['formation_counts']) for f in ('valid63','negative_gap63')} for c in ('159919.SZ','518880.SH')},'additional_history':ref(ART/'precise-additional-history.json')},ensure_ascii=False))

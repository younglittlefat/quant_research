from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
import json
d=OUT/'analysis/FIRE77-05';s=read_json(d/'selected-source-counts.json');c=s['formation_rows']['candidate'];p=s['formation_rows']['parent'];rows=[]
for a,b in zip(c,p):
 assert a['formation']==b['formation']
 rows.append({'formation':a['formation'],'candidate_min_sum':a['selected_min_of_sum'],'parent_min_sum':b['selected_min_of_sum'],
 'difference':a['selected_min_of_sum']-b['selected_min_of_sum'],
 'candidate_min_sum_minus_sum_min':a['selected_min_of_sum']-a['selected_sum_of_min'],
 'candidate_historical_weighted_floor':.04*a['selected_min_of_sum'],
 'weak_year_counts':a['weak_year_counts'],'mean_changed_slots':a['mean_tiebreak_changed_slots']})
out={'source_ref':reference(d/'selected-source-counts.json'),'rows':rows,
 'higher_parent':sum(r['difference']>0 for r in rows),'equal_parent':sum(r['difference']==0 for r in rows),'lower_parent':sum(r['difference']<0 for r in rows),
 'noncoincident_min_sum_and_sum_min':sum(r['candidate_min_sum_minus_sum_min']>0 for r in rows),
 'scope':'Historical transformed paid rate at formation price, 4%each target scaled arithmetic only; not future payment promise, actual executed quantity differs, greedy is not global optimum.'}
write_json(d/'cash-vector-evidence.json',out);print(json.dumps(out,ensure_ascii=False),flush=True)

from common import *
import json
from quant_research.lanes import aer_actual
m=read_json(ART/'contract.json');b,rr=aer_actual.load_prefixes(m['benchmarks']['deployed']['config'],ROOT);b=b.loc['2021-07-01':'2023-12-29'];rr=rr.loc[rr.formation_date.between('2021-07-01','2023-12-29')]
p=Path(m['benchmarks']['deployed']['config']['decisions_ref']['path']);raw=[json.loads(x) for x in p.read_text(encoding='utf8').splitlines()];pick=[x for x in raw if '2021-07-01'<=x['as_of_date']<='2023-12-29' and len(x['decision']['target_weights'])==2]
out={'cohort_sessions':len(b),'codes':b.gt(0).sum().to_dict(),'count':b.gt(0).sum(axis=1).value_counts().to_dict(),'model_score_min':float(rr.model_score.min()),'model_score_max':float(rr.model_score.max()),'samples':[x['decision'] for x in pick[:2]],'no_candidate_targets_computed':True}
write_json(ART/'base-window-structure.json',out);print(json.dumps(out,ensure_ascii=False))

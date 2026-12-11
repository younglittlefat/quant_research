from pathlib import Path
import json
from quant_research.adapters.storage import read_json,write_json
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
rows=[]
for d in read_json(ART/'active-designs.json')['definitions']:
 out=ART/'candidates'/d['item_id']/'evaluation';review=read_json(out/'development-review.json');result=read_json(out/'result.json')
 rows.append({'item_id':d['item_id'],'name':d['name'],'allocation':d['allocation'],'status':result['status'],'metrics':{k:v['metrics'] for k,v in review['roles'].items()},'comparisons':review['comparisons'],'gates':{k:{'passed':v['passed'],'interventions':v['evidence']['interventions'],'effective_interventions':v['evidence']['effective_interventions'],'active_days':v['evidence']['active_days'],'power_for_1pp':v['evidence']['power_planning']['power_for_1pp']} for k,v in result['gates'].items()},'economic_decision':read_json(REPORT/'candidates'/d['item_id']/'analysis.json')['decision']})
write_json(REPORT/'summary.json',{'run_id':RUN,'round_number':224,'cohort':['2021-07-01','2023-12-29'],'sessions':609,'initial_cash':50000,'descriptive_comparisons':rows,'qualification':'No historical account is independent confirmation; original gates remain.'})
print(json.dumps([{'item':x['item_id'],'normal':x['metrics']['information:normal']['annual_return'],'control':x['metrics']['matched:normal']['annual_return'],'cost':x['metrics']['information:cost']['annual_return'],'delay':x['metrics']['information:delay']['annual_return']} for x in rows]))

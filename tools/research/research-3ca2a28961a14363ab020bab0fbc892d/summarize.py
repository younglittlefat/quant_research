"""AER226 final machine summary: six full attempts and one preserved partial failure."""
from pathlib import Path
import json
from quant_research.adapters.storage import read_json, write_json
ROOT=Path.cwd().resolve();RUN='research-3ca2a28961a14363ab020bab0fbc892d';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
FULL=['AER226-01','AER226-02','AER226-03','AER226-04','AER226-06-R1','AER226-07']
rows=[]
for item in FULL:
 out=ART/'candidates'/item/'evaluation'; review=read_json(out/'development-review.json');result=read_json(out/'result.json')
 rows.append({'item_id':item,'trial_id':read_json(ART/'candidates'/item/'registered-plan.json')['trial_id'],
  'status':result['status'],'role_accounts':len(read_json(out/'accounts.json')),
  'metrics':{k:v['metrics'] for k,v in review['roles'].items()},'comparisons':review['comparisons'],
  'gates':{k:{'passed':v['passed'],'interventions':v['evidence']['interventions'],
    'effective_interventions':v['evidence']['effective_interventions'],'active_days':v['evidence']['active_days'],
    'power_for_1pp':v['evidence']['power_planning']['power_for_1pp']} for k,v in result['gates'].items()},
  'economic_decision':read_json(REPORT/'candidates'/item/'analysis.json')['decision']})
partial=read_json(ART/'candidates/AER226-06/partial-observed.json')['observed']
assert not partial['complete'] and partial['backtested'] and len(partial['account_summary']['roles'])==7
write_json(REPORT/'summary.json',{'run_id':RUN,'round_number':226,'cohort':['2021-07-01','2023-12-29'],
 'sessions':609,'initial_cash':50000,'full_attempts':rows,
 'partial_attempt':{'item_id':'AER226-06','trial_id':'AER226-BOND_EQUITY_RISK_SHARE-FIXED_BOND-DEVELOPMENT',
   'role_accounts':7,'missing_roles':partial['missing_roles'],'errors':partial['errors'],
   'economic_review_ref':str(REPORT/'candidates/AER226-06/economic-review-initial-failure.json')},
 'candidate_count_semantics':'Six distinct backtested candidates, five centrally complete because original 06 failed; repair 06-R1 is same candidate and cannot erase original control identity error.',
 'qualification':'Exposed historical comparison only. Original risk, net, power, PIT, capacity and independent confirmation gates unchanged.'})
print(json.dumps({'full_attempts':len(rows),'partial_accounts':7,'normal_returns':{x['item_id']:round(100*x['metrics']['information:normal']['annual_return'],3) for x in rows}},ensure_ascii=False))

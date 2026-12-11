from common import *
from quant_research.adapters.storage import read_json
for i in range(1,6):
 p=OUT/'history/previous/campaigns'/f'FIRE77-{i:02}'
 plan=read_json(p/'plan.json');r=read_json(p/'result.json')
 print('FIRE77',i,'PLAN EXPERIMENTS',plan['experiments'],'ROLES',plan['roles'],'JOBS',plan['account_jobs'],'STATISTICAL',plan['statistical_plan'],'REOPENING',plan['reopening'],'TARGETDIR',plan['target_directions'],flush=True)
 print('RESULT',i,{k:r[k]for k in ['status','qualification','inference','interventions','comparison','cost_comparison','delay_comparison','reverse_comparison','base_comparisons','base_equivalences','year_windows','household','deployment_allowed']},flush=True)
 print('ACCOUNT_ORIGINALREFS',i,r['accounts'],'BASEACCOUNT_ORIGINALREFS',r['base_accounts'],flush=True)

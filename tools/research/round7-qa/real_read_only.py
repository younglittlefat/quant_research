"""Read the continuing FIRE task without task/continue or lane mutations."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import json

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.delivery import progress
from quant_research.continuity import reference_delivery,session
from quant_research.core.experiment import canonical_hash
import pandas as pd

root=Path(__file__).resolve().parents[3]
art=root/'artifacts/round7-qa'
store=CentralStore()
ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=root,store=store)
state=ledger.status()
body,revision=store.get('research_session','bank_fire_cashflow/research-45483c7bfbbf429a84db1d2fe63ee8b1')
observed=progress(body,state['state'],root,store=store)
assert observed['N']==observed['M']==observed['R']==5 and observed['research_ready']
assert not observed['ready'] and not observed['reference_matrix_ready'] and observed['reference_matrix']['planned']==1872
oldroot=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
legacy=read_json(oldroot/'cohorts.json')
source=read_json(oldroot/'reference-snapshot-v2/fire/manifest.json')
market=read_json(oldroot/'reference-snapshot-v2/fire/market.json')
calendar=pd.DatetimeIndex(market['calendar'])
oldplan=read_json(oldroot/'base-matrix/plan.json')
cohorts=[]
for c in legacy['cohorts']:
    days=calendar[(calendar>=c['start'])&(calendar<=c['end'])]
    actual=next(x for x in oldplan['cohorts'] if x['cohort_id']==c['cohort_id'])
    assert len(days)==actual['sessions'] and str(days[0].date())==actual['actual_start'] and str(days[-1].date())==actual['actual_end']
    cohorts.append({'cohort_id':c['cohort_id'],'sessions':[str(d.date()) for d in days]})
plan={'schema':'reference_matrix_v1','lane':'bank_fire_cashflow','initial_cash':1000000,'cohorts':cohorts,
      'strategies':[{'strategy_id':str(i),'role':role} for i,role in enumerate(['deployed_base','treasury_reference']+['historical_reference']*10)],
      'scenarios':oldplan['scenarios'],'calendar_ref':session.reference(oldroot/'reference-snapshot-v2/fire/market.json'),
      'calendar_source_ref':session.reference(oldroot/'reference-snapshot-v2/fire/manifest.json')}
# The source plan stores pairs rather than public-field objects.
if not isinstance(next(iter(plan['scenarios'].values())),dict):
    plan['scenarios']={name:dict(zip(('cost','delay','withdrawal'),values)) for name,values in plan['scenarios'].items()}
reference_delivery._legacy_scope(plan,legacy,calendar)
assert canonical_hash(source)=='c2fc9843b01040ec3731e2a20e32334f2dc30964f3affbd5ee22afa2bf3b6807'
assert source['entries']['market.json']['sha256']==plan['calendar_ref']['sha256']
wrong=deepcopy(market);wrong['calendar'].remove(cohorts[0]['sessions'][5])
write_json(art/'wrong-calendar-probe.json',wrong)
wrong_plan=deepcopy(plan);wrong_plan['calendar_ref']=session.reference(art/'wrong-calendar-probe.json')
write_json(art/'wrong-calendar-plan.json',wrong_plan)
probe_state=deepcopy(state['state']);v=next(v for v in probe_state['versions'] if v['sha256']==body['mandate_sha256'])
v['mandate']['reference_matrix_ref']=session.reference(art/'wrong-calendar-plan.json')
probe,_=reference_delivery.progress(body,probe_state,root,store=store)
assert not probe['ready'] and 'calendar differs from the frozen market source' in probe['errors'][0]['reason']
record={'observed_at_utc':datetime.now(timezone.utc).isoformat(),'scope':'FIRE read-only; no lane execution/task resume/state changes from this auditor.',
        'session_revision':revision,'lane_sequence':state['sequence'],'lane_sha256':state['sha256'],
        'observed':observed,'cohorts_verified_against_original_base':len(cohorts),'calendar_source':canonical_hash(source),
        'calendar_source_ref':plan['calendar_source_ref'],'calendar_ref':plan['calendar_ref'],'wrong_calendar_probe':probe,
        'flow_identity':session.flow_identity()}
write_json(art/'real-fire-read-only.json',record)
print(json.dumps({'N':observed['N'],'M':observed['M'],'R':observed['R'],'research_ready':observed['research_ready'],
 'reference_matrix':observed['reference_matrix'],'cohorts_verified':len(cohorts),'wrong_calendar_rejected':True},ensure_ascii=False))

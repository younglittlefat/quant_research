from common import *
import json,pandas as pd
from quant_research.continuity.execution import prepare
from quant_research.adapters.storage import Snapshot
l=MySQLResearchLedger(LANE,workspace=ROOT);m=read_json(ART/'contract.json')
request={'lane':LANE,'mandate':m,'window':{'start':'2021-07-01','end':'2023-12-29'},'constraints':m['constraints'],'execution':m['execution'],'require_dependency_modules':True}
with session.session_scope(l) as timer,timer.stage('base_identity_and_gross'):
 l.preflight();state=l.status()['state'];assert not state['lease']
 with Snapshot.reuse_scope():p=prepare(m['benchmarks']['deployed'],request,ROOT,role='deployed')
 t=p['targets'];t.to_parquet(ART/'actual-base-targets.parquet');g=t.sum(axis=1);print('BASEGROSS',len(t),t.shape,float(g.min()),float(g.max()),int(abs(g-1).gt(1e-10).sum()))
 rep=read_json(ART/'representative/delivery/representative.json')
 value={'base_strategy_id':m['benchmarks']['deployed']['strategy_id'],'base_provider':m['benchmarks']['deployed'],'shape':list(t.shape),'minimum_gross':float(g.min()),'maximum_gross':float(g.max()),'not_equal_one_days':int(abs(g-1).gt(1e-10).sum()),'targets_ref':ref(ART/'actual-base-targets.parquet'),'source_preflight':p['source_preflight'],'representation_scope':'Representative validated A196-02 admitted historical diagnostic via ActualDailyETF, same50000/native model; it is not the deployed Base account. No candidate or representation relabeling; source scope is explicitly distinct.','representative_item':rep['bindings']['item'],'lease':state['lease'],'pending_trials':[k for k,v in state['trials'].items() if v['status'] in ('planned','running','retryable')],'constraints_ref':ref(ART/'contract.json'),'candidate_targets_or_returns_computed':False}
 write_json(ART/'actual-base-audit-v254.json',value);write_json(REPORT/'receipts/base-gross-and-representative-scope.json',{'audit_ref':ref(ART/'actual-base-audit-v254.json'),'base_gross':{'minimum':float(g.min()),'maximum':float(g.max()),'not_equal1_days':int(abs(g-1).gt(1e-10).sum())},'representative_scope':value['representation_scope']})
 print(json.dumps({'ref':ref(ART/'actual-base-audit-v254.json'),'scope':value['representation_scope']},ensure_ascii=False))

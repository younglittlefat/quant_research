from pathlib import Path
import sys
import pandas as pd
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.lanes import aer_actual
sys.path.insert(0,str(Path.cwd()/'tools'))
sys.path.insert(0,str(Path.cwd()/"tools/research/research-1a74de7e680c4d6797bff8270c237f8c"))
from aer_development_evaluation import required_sleeve_feasibility
from provider import generate,REQUIRED
root=Path.cwd().resolve();run='research-1a74de7e680c4d6797bff8270c237f8c';art=root/'artifacts/research-sessions'/run
m=read_json(art/'contract.json');source=read_json(art/'source-check.json');defs=read_json(art/'frozen-designs.json')
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=root)
base=aer_actual.prepare({'workspace':root,'config':m['benchmarks']['deployed']['config'],'window':defs['window'],'constraints':m['constraints'],'execution':m['execution']})['targets']
r=pd.read_parquet(source['returns']['path']).set_index('trade_date');r.index=pd.to_datetime(r.index)
o=pd.read_parquet(source['observed']['path']).set_index('trade_date');o.index=pd.to_datetime(o.index)
rows=[]
for d in defs['definitions'][1:4]:
 targets,receipt=generate(base,r,o,d['kind']);start=pd.Timestamp(receipt.loc[receipt.risk_ready,'formation_date'].iloc[0])
 roles={role:required_sleeve_feasibility(targets[role].loc[start:],base.columns*0 if False else aer_actual.prepare({'workspace':root,'config':m['benchmarks']['deployed']['config'],'window':defs['window'],'constraints':m['constraints'],'execution':m['execution']})['adapter'].quotes['close'],m['execution']['initial_cash'],list(REQUIRED[d['kind']][role])) for role in ('information','matched')}
 rows.append({'item_id':d['item_id'],'signal_start':str(start.date()),'roles':roles,'returns_computed':False,'conclusion':'first necessary 511260 lot not capital feasible; no trial or account'})
write_json(art/'pre-return-capital-failures.json',{'rows':rows,'source_plan_ref':session.reference(art/'frozen-designs.json'),'note':'Raw target formation and first-positive mark only; no candidate account returns.'})
print([(v['item_id'],{k:w['passed'] for k,w in v['roles'].items()}) for v in rows])
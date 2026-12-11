from common import *
import pandas as pd,json
from quant_research.continuity.execution import prepare
from quant_research.adapters.storage import Snapshot
from aer_development_evaluation import required_sleeve_feasibility,target_activity
P=provider();defs=read_json(ART/'frozen-designs.json');source=read_json(ART/'source-audit.json');m=read_json(ART/'contract.json');l=MySQLResearchLedger(LANE,workspace=ROOT)
def panel(key):
 v=pd.read_parquet(source[key]['path']).set_index('trade_date');v.index=pd.to_datetime(v.index);return v
r=panel('returns_ref');o=panel('observed_ref');panels=P.quote_panels(pd.read_parquet(source['quote_ref']['path']));base=pd.read_parquet(ART/'actual-base-targets.parquet');rows=[]
with session.session_scope(l) as timer,timer.stage('return_blind_original_capital_diagnostic'):
 for d in defs['definitions'][1:]:
  dest=ART/'candidates'/d['item_id']/'original-capital-diagnostic';assert not dest.exists();dest.mkdir();rolechecks={}
  for role in P.ROLES[d['kind']]:
   t,z=P.generate(base,r,o,d['kind'],role,panels);start=z.loc[z.risk_ready,'formation_date'].iloc[0];check=required_sleeve_feasibility(t.loc[start:],panels['close'],50000,list(P.REQUIRED[d['kind']][role]));t.to_parquet(dest/('targets-'+role+'.parquet'));z.to_parquet(dest/('receipt-'+role+'.parquet'),index=False);rolechecks[role]=check
  row={'item_id':d['item_id'],'roles':rolechecks,'frozen_provider_ref':ref(CODE/'provider.py'),'frozen_designs_ref':ref(ART/'frozen-designs.json'),'candidate_accounts':0,'returns_computed':False};write_json(dest/'capital.json',row);rows.append({'ref':ref(dest/'capital.json'),**row});print(json.dumps(row,ensure_ascii=False),flush=True)
 write_json(ART/'original-capital-diagnostic.json',{'rows':rows,'candidate_accounts':0,'returns_computed':False})
from common import *
from quant_research.adapters.storage import Snapshot
import pandas as pd,json
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('existing_nonprice_source_inspection'):
 s=Snapshot('D:/git/quant-research/artifacts/snapshots-v2/etf'); rows={}
 for name in ['shares','nav','shibor','valuation','margin','fx','treasury','pmi_initial']:
  if name not in s.manifest['entries']:rows[name]={'present':False};continue
  x=s.table(name);rows[name]={'present':True,'ref':ref(s.root/s.manifest['entries'][name]['file']),'rows':len(x),'columns':list(x),'sample':x.head(2).astype(str).to_dict('records'),'missing':{c:int(x[c].isna().sum()) for c in x.columns},'date_range':{c:[str(x[c].min()),str(x[c].max())] for c in x.columns if 'date' in c or c=='available_at'}}
 write_json(ART/'existing-nonprice-source-inspection.json',{'snapshot_ref':ref(s.root/'manifest.json'),'sources':rows,'current_base_snapshot_tables':list(read_json(ART/'current-snapshot-manifest.json')['entries']),'current_contract_source_revision':None,'candidate_targets_or_returns_computed':False,'not_yet_admitted':True})
 print(json.dumps(rows,ensure_ascii=False))

from common import *
import json
from quant_research.adapters.storage import Snapshot
from quant_research.lanes import aer_actual
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('new_field_capability_and_base_structure'):
 m=read_json(ART/'contract.json');a=read_json(ART/'source-audit.json');snap=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']);np=read_json(ART/'current-nonprice-sources.json');out={}
 for c,v in a['assets'].items():
  if v['eligible']==609 and v['observed']==609 and v['missing_returns']==0:out[c]={'identity':v['identity'],'lot_min_cny':v['lot_min_cny'],'lot_max_cny':v['lot_max_cny']}
 b,r=aer_actual.load_prefixes(m['benchmarks']['deployed']['config'],ROOT)
 stats={'days':len(b),'gross_min':float(b.sum(axis=1).min()),'gross_max':float(b.sum(axis=1).max()),'positive_codes':b.gt(0).sum().to_dict(),'count_distribution':b.gt(0).sum(axis=1).value_counts().to_dict(),'weights_sample':b.iloc[63].loc[lambda x:x>0].to_dict()}
 for n in ('shibor','treasury','margin','pmi_initial'):
  if n in snap.manifest['entries']:
   x=snap.table(n);out[n]={'columns':list(x),'date_fields':{c:[str(x[c].min()),str(x[c].max())] for c in x if 'date' in c or c=='available_at'},'sample':x.head(2).astype(str).to_dict('records'),'ref':ref(snap.root/snap.manifest['entries'][n]['file'])}
 write_json(ART/'new-field-and-base-capability.json',{'capability':out,'base_structure':stats,'candidate_targets_or_returns_computed':False});print(json.dumps({'capability':out,'base_structure':stats},ensure_ascii=False))


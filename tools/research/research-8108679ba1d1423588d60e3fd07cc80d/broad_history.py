from common import *
from quant_research.adapters.central import CentralStore,published_memory
from quant_research.adapters.storage_cli import search_continuous_trials
from quant_research.core.knowledge import search_memory
import json
l=MySQLResearchLedger(LANE,workspace=ROOT);store=CentralStore();s=l.status();memory=published_memory(offline=False);rows=[]
with session.session_scope(l) as timer,timer.stage('broad_history_terms_before_any_targets'):
 for i,q in enumerate(['gold','commodity','nominal','lag','margin']):
  v={'query':q,'source':'shared_mysql','current':search_memory(memory,query=q,lane=LANE,limit=15),'continuous':search_continuous_trials(s,query=q,limit=15),'legacy':store.legacy_search(query=q,lane=LANE,limit=10),'documents':store.search_documents(query=q,lane=LANE,limit=10)};path=ART/('broad-query-%d.json'%i);write_json(path,v);rows.append({'query':q,'ref':ref(path),'continuous_trials':[x['trial_id'] for x in v['continuous']['matches']]})
 write_json(ART/'broad-history-summary.json',{'rows':rows,'coverage':'bounded terms plus exact originals; relatedmatches not equivalence or novelty proof','targets_or_returns':0});print(json.dumps(rows,ensure_ascii=False))
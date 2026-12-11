from pathlib import Path
from types import SimpleNamespace
import json,shutil,sys
ROOT=Path.cwd().resolve();RUN='research-b6082933c3a34069906a2dc5988c3ced';LANE='adaptive_etf_rotation';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json,file_hash,Snapshot
from quant_research.adapters.storage_cli import dispatch
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ref=session.reference

def history():
 l=MySQLResearchLedger(LANE,workspace=ROOT); dest=ART/'history';dest.mkdir(exist_ok=True)
 with session.session_scope(l) as timer,timer.stage('history_reading'):
  prev=read_json(ART/'history.json')['previous_completed_task'];refs={}
  def restore(v,label):
   if v['sha256'] in refs:return read_json(refs[v['sha256']]['path']) if Path(v['path']).suffix=='.json' else None
   path=dest/(label+Path(v['path']).suffix);shutil.copyfile(l.store.resolve(v['sha256']),path);assert file_hash(path)==v['sha256'];refs[v['sha256']]=ref(path)
   return read_json(path) if path.suffix=='.json' else None
  restore(prev['closeout_ref'],'predecessor-closeout')
  for d in prev['deliveries']:
   item=d['item_id'];restore(d['result_ref'],item+'-result')
   if d.get('economic_review_ref'):
    e=restore(d['economic_review_ref'],item+'-economic')
    if e:
     print('economic_keys',item,list(e.keys()))
     restore(e['report_ref'],item+'-report')
  write_json(dest/'predecessor-index.json',{'run_id':prev['run_id'],'restored_refs':refs})
  queries=['minimum variance','semivariance','downside covariance','correlation trend','overnight intraday','Amihud','liquidity','price volume','breadth','AER219']
  for i,q in enumerate(queries):
   p=dest/('query-'+str(i)+'.json');r=dispatch(SimpleNamespace(action='search',query=q,lane=LANE,run=None,limit=12,out=None));write_json(p,r)
   print(json.dumps({'query':q,'ref':ref(p),'legacy':[(x.get('run_id'),x.get('title'),x.get('evidence')) for x in r.get('legacy',{}).get('matches',[])],'continuous':[(x.get('trial_id'),x.get('mechanism')) for x in (r.get('continuous') or {}).get('matches',[])]},ensure_ascii=False),flush=True)

def source():
 import pandas as pd
 l=MySQLResearchLedger(LANE,workspace=ROOT)
 with session.session_scope(l) as timer,timer.stage('source_validation'):
  m=l.mandate(l.status()['state']);write_json(ART/'contract.json',m);source=Path('D:/git/quant-research/artifacts/aer-capacity-input-source-v1');market=source/'inputs/market150'
  bundle=read_json(source/'artifact_bundle.json');n=0
  for name,row in bundle['files'].items():
   if name.startswith('inputs/market150/'):assert file_hash(source/name)==row['sha256'];n+=1
  with Snapshot.reuse_scope():
   snap=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']);q=snap.table('etf_quotes');b=snap.table('base_quotes')
  r=pd.read_parquet(market/'return-library44.parquet');o=pd.read_parquet(market/'observed-components44.parquet')
  result={'source_bundle':ref(source/'artifact_bundle.json'),'market_members_verified':n,'returns':ref(market/'return-library44.parquet'),'observed':ref(market/'observed-components44.parquet'),'quote_columns':list(q.columns),'base_quote_columns':list(b.columns),'dates':[str(r.trade_date.min()),str(r.trade_date.max())],'source_calls':0,'initial_cash':m['execution']['initial_cash'],'candidate_targets_computed':False,'candidate_returns_computed':False,'historical_first_vintage_certified':False,'exact_opening_capacity_certified':False}
  write_json(ART/'source-check.json',result);print(json.dumps(result,ensure_ascii=False));print(q.head(2).to_dict('records'))

def representative():
 import research_efficiency_round2 as previous
 l=MySQLResearchLedger(LANE,workspace=ROOT)
 with session.session_scope(l) as timer,timer.stage('representative_validation'):
  receipt=previous.representative(Path('D:/git/quant-research'),ART/'representative');session.record_validation(l,receipt);write_json(REPORT/'receipts/representative.json',receipt);print(json.dumps(receipt))

if __name__=='__main__':globals()[sys.argv[1]]()

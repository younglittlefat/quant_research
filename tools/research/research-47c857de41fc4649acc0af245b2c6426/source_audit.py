from pathlib import Path
import json, shutil
import pandas as pd
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.adapters.storage import Snapshot, file_hash, write_json, read_json
from quant_research.continuity import session
ROOT=Path.cwd().resolve(); RUN='research-47c857de41fc4649acc0af245b2c6426'; ART=ROOT/'artifacts/research-sessions'/RUN; REPORT=ROOT/'reports'/RUN
ART.mkdir(parents=True,exist_ok=True); REPORT.mkdir(parents=True,exist_ok=True)
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('source_and_history'):
 m=l.mandate(l.status()['state']);write_json(ART/'contract.json',m)
 source=Path('D:/git/quant-research/artifacts/aer-capacity-input-source-v1');market=source/'inputs/market150';bundle=read_json(source/'artifact_bundle.json')
 count=0
 for name,row in bundle['files'].items():
  if name.startswith('inputs/market150/'):
   assert file_hash(source/name)==row['sha256'];count+=1
 with Snapshot.reuse_scope():
  snap=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']);q=snap.table('etf_quotes');b=snap.table('base_quotes')
 r=pd.read_parquet(market/'return-library44.parquet');o=pd.read_parquet(market/'observed-components44.parquet')
 selected=['159915.SZ','159919.SZ','511010.SH','511260.SH','518880.SH']
 rr=r[(r.trade_date>='2021-07-01')&(r.trade_date<='2023-12-29')]
 oo=o[(o.trade_date>='2021-07-01')&(o.trade_date<='2023-12-29')]
 qq=q[q.ts_code.isin(selected)&(q.trade_date>='2021-07-01')&(q.trade_date<='2023-12-29')]
 stats={'source_bundle':session.reference(source/'artifact_bundle.json'),'market_members_verified':count,'returns':session.reference(market/'return-library44.parquet'),'observed':session.reference(market/'observed-components44.parquet'),'returns_dates':[str(r.trade_date.min()),str(r.trade_date.max())],'window_dates':[str(rr.trade_date.min()),str(rr.trade_date.max())],'window_sessions':int(len(rr)),'return_columns':len(r.columns)-1,'selected_return_missing':{c:int(rr[c].isna().sum()) for c in selected},'selected_observed_false':{c:int((~oo[c].astype(bool)).sum()) for c in selected},'quote_rows':int(len(qq)),'quote_counts':{str(k):int(v) for k,v in qq.groupby('ts_code').size().items()},'quote_columns':list(q.columns),'base_quote_columns':list(b.columns),'information_clock':'formation date T close; retained historical revised data first-vintage not certified; execution T+1/T+2 native raw open','initial_cash':m['execution']['initial_cash'],'candidate_targets_computed':False,'candidate_returns_computed':False,'historical_first_vintage_certified':False,'exact_opening_capacity_certified':False}
 write_json(ART/'source-check.json',stats)
 history=read_json(ART/'history.json')['previous_completed_task'];dest=ART/'history-originals';dest.mkdir(exist_ok=True)
 refs=[]
 for item in history['deliveries']:
  if item['item_id'] in ['AER221-01-review-correction','AER221-03-review','AER221-04-review','AER221-05-review']:
   for label,key in [('result','result_ref'),('economic','economic_review_ref')]:
    ref=item.get(key)
    if ref:
     target=dest/(item['item_id']+'-'+label+'.json');shutil.copyfile(l.store.resolve(ref['sha256']),target);assert file_hash(target)==ref['sha256'];refs.append(session.reference(target))
 ref=history['closeout_ref'];target=dest/'AER221-closeout.json';shutil.copyfile(l.store.resolve(ref['sha256']),target);assert file_hash(target)==ref['sha256'];refs.append(session.reference(target))
 write_json(ART/'history-readback.json',{'previous_completed_run':history['run_id'],'restored':refs,'searches':[session.reference(p) for p in sorted(ART.glob('search*.json'))],'coverage':'exact indexed search is bounded; misses do not imply novelty; prior frozen AER221 reports and actual central objects read'})
 print(json.dumps({'source':{k:stats[k] for k in ['window_sessions','return_columns','selected_return_missing','selected_observed_false','quote_counts','initial_cash']},'history_originals':len(refs)},ensure_ascii=False))

"""Read authoritative prior originals and inspect available inputs, no candidate targets."""
from pathlib import Path
import json, shutil
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.execution import prepare
from quant_research.continuity.session import session_scope, reference

ROOT=Path(__file__).resolve().parents[3]
RUN='research-a0c9e431f9484f8e84cace641dbb916e'
OUT=ROOT/'artifacts/research-sessions'/RUN
ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
state=ledger.status()['state'];m=ledger.mandate(state)
write_json(OUT/'mandate-before.json',m)
print(json.dumps({'constraints':m['constraints'],'execution':m['execution'],'criteria':m['criteria']},ensure_ascii=False))
with session_scope(ledger) as timer,timer.stage('history_source_originals'):
 h=read_json(OUT/'history.json')['previous_completed_task']; originals=[]
 for row in h['deliveries']:
  for key in ('economic_review_ref','result_ref'):
   ref=row[key];src=ledger.store.resolve(ref['sha256']);dst=OUT/'history'/(row['trial_id']+'-'+key+'.json');dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
   doc=read_json(dst);originals.append({'trial_id':row['trial_id'],'kind':key,'sha256':file_hash(dst),'keys':list(doc)})
   if key=='economic_review_ref':print(json.dumps({'trial':row['trial_id'],'original':doc.get('analysis',doc)},ensure_ascii=False))
 write_json(OUT/'history/original-readback.json',originals)
 req={'mandate':m,'lane':'trend_following','execution':m['execution'],'constraints':m['constraints'],'window':{'start':'2020-08-13','end':'2026-09-08'}}
 p=prepare(m['benchmarks']['deployed'],req,ROOT);q=p['adapter'].quotes
 print(json.dumps({'quote_columns':list(q),'dates':[str(q.trade_date.min()),str(q.trade_date.max())]},ensure_ascii=False))
 cols=[c for c in q if c in ('open','high','low','close','adjusted_close','amount_cny','vol','amount','volume_shares','adj_factor')]
 symbols=['510300.SH','159920.SZ','513520.SH','518880.SH','159980.SZ','159981.SZ','159985.SZ'];rows=[]
 for symbol in symbols:
  t=q[q.ts_code.eq(symbol)].sort_values('trade_date');start=t.trade_date.searchsorted('2020-08-13');sub=t.iloc[max(0,start-252):]
  rows.append({'symbol':symbol,'rows':len(t),'before_start':int(start),'first':str(t.trade_date.min()),'last':str(t.trade_date.max()),'nulls':sub[cols].isna().sum().to_dict(),'nonpositive':{c:int((sub[c]<=0).sum()) for c in cols},'head':t[cols].head(1).to_dict('records')})
 source={'window':req['window'],'data_admission_ref':m['data_admission_ref'],'quote_columns':list(q),'assets':rows,'units':'amount_cny is full-session CNY turnover; raw OHLC prices in CNY per share; adjusted_close retains archived corporate-action treatment. Adjusted open is raw open times adjusted_close/raw close. Not net flows or opening capacity.','source_clock':'Each OHLC/amount known only after T close. All candidate signals execute T+1 or T+2. Retained current revision, not first vintage.','status':'available_before_formula_design','candidate_returns_inspected':False}
 write_json(OUT/'source-before-design.json',source);print(json.dumps(source,ensure_ascii=False))

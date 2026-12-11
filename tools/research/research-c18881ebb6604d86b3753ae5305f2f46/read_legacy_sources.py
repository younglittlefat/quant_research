from pathlib import Path
import json,shutil
import numpy as np
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare
from quant_research.continuity.session import session_scope
root=Path(__file__).resolve().parents[3]; out=root/'artifacts/research-sessions/research-c18881ebb6604d86b3753ae5305f2f46'
l=MySQLResearchLedger('trend_following',workspace=root)
with session_scope(l) as timer,timer.stage('source_formula_boundaries'):
 refs={'i20':'54e9377171a94e911f4174fe9db4179bbc53c4c33ea7bf5867d5041098fa6f1e','i29':'92f6f0ccfc8778608a33d6fc123e3274ac5927aa347bf001b12b476477c1fd7c','i22':'84c10c0bebff80025e4b16c1821b29203815b52432691bb99be45f9d182f4006'}
 for name,sha in refs.items():
  src=l.store.resolve(sha); dst=out/'history'/(name+'-original.txt');shutil.copyfile(src,dst);assert file_hash(dst)==sha
  print(name, dst.read_text(encoding='utf8'))
 m=l.mandate(l.status()['state']);q=prepare(m['benchmarks']['deployed'],{'mandate':m,'lane':'trend_following','execution':m['execution'],'constraints':m['constraints'],'window':{'start':'2020-08-13','end':'2026-09-08'}},root)['adapter'].quotes
 syms=['510300.SH','159920.SZ','513520.SH','518880.SH','159980.SZ','159981.SZ','159985.SZ'];rows=[]
 for s in syms:
  t=q[q.ts_code.eq(s)].sort_values('trade_date');v=t.amount_cny/t.volume_shares
  rows.append({'symbol':s,'amount_unit_error':float((t.amount_cny-t.amount*1000).abs().max()),'volume_unit_error':float((t.volume_shares-t.vol*100).abs().max()),'vwap_nonfinite':int((~np.isfinite(v)).sum()),'vwap_outside_ohlc_beyond_rounding':int(((v<t.low-.003)|(v>t.high+.003)).sum()),'vwap_ratio_range':[float((v/t.close).min()),float((v/t.close).max())]})
 write_json(out/'source-units-vwap.json',{'rows':rows,'clock':'Full-session amount and volume observed T close; not opening capacity, current revision only. VWAP is turnover/share-volume proxy, not exact trade-level VWAP.', 'candidate_targets_inspected':False});print('UNITS',rows)

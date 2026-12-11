from pathlib import Path
import json, shutil, subprocess, sys
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path.cwd().resolve(); RUN='research-988dee38fadc4c3ea13ef931ea2c4c11'; A=ROOT/'artifacts/research-sessions'/RUN; O=A/'restored-originals'; R=ROOT/'reports'/RUN; R.joinpath('receipts').mkdir(parents=True,exist_ok=True)
PREV='research-82363f2af56c47d2acab6975598d0ac5'; store=CentralStore();ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
with session.session_scope(ledger) as timer,timer.stage('source_and_exact_history'):
 inv=read_json(A/'full-source-inventory.json'); returns=pd.read_parquet(O/'return-library44.parquet').set_index('trade_date');q=pd.read_parquet(O/'snapshot-etf-quotes.parquet');basic=pd.read_parquet(O/'etf-basic.parquet')
 chosen=[c for c,v in inv['assets'].items() if v['eligible']==609 and v['missing_returns']==0 and v['observed']==609]; rows={}
 for c in chosen:
  v=q[q.ts_code==c];cols=['raw_open','raw_close','raw_high','raw_low','raw_pre_close','raw_amount'];assert len(v)==609 and np.isfinite(v[cols].to_numpy()).all() and (v[cols].to_numpy()>0).all(),c
  rows[c]={'quotes':len(v),'identity':basic[basic.ts_code==c][['cname','index_name']].iloc[0].to_dict(),'open_range':[float(v.raw_open.min()),float(v.raw_open.max())],'one_lot_max_cny':float(v.raw_open.max()*100),'return_missing':int(returns.loc['2021-07-01':'2023-12-29',c].isna().sum())}
 source={'sessions':609,'return_library_columns':44,'assets_with_quote_rows':sum(v['rows']>0 for v in inv['assets'].values()),'prechecked_codes':chosen,'chosen':rows,'returns_ref':session.reference(O/'return-library44.parquet'),'observed_ref':session.reference(O/'observed-components44.parquet'),'quote_ref':session.reference(O/'snapshot-etf-quotes.parquet'),'identity_ref':session.reference(O/'etf-basic.parquet'),'amount_unit':'CNY thousand','return_unit':'decimal total return','price_unit':'CNY/share','clock':'retained T-close, current vintage; no first publication/depth certification','candidate_targets_or_returns_computed':False,'first_publication_pit_certified':False}
 write_json(A/'source-audit.json',source)
 paths=list((ROOT/'reports'/PREV).rglob('review.md'))+list((ROOT/'reports'/PREV).rglob('*addendum*.md'))+[ROOT/'reports'/PREV/'README.md',ROOT/'reports'/PREV/'plan.md',ROOT/'tools/research'/PREV/'provider-bound.py',ROOT/'tools/research'/PREV/'multi_control_evaluation.py',ROOT/'tools/research/research-e49bca5b589040df93b7605390b0ad6f/provider.py',ROOT/'reports/aer-cohorts-v1/source-and-funding-review.md']
 resolved=store.resolve_many(file_hash(p) for p in paths); originals=[]
 for p in paths:
  sha=file_hash(p); dest=O/'history'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(resolved[sha],dest);assert file_hash(dest)==sha
  originals.append({'item':p.parent.name,'name':p.name,'git_ref':session.reference(p),'restored_ref':session.reference(dest),'sha256':sha})
 searches=[]
 for num,query in enumerate(['transaction cost no trade','style estimated continuation','downside semivariance','intraday overnight','513100'],1):
  output=A/('search-%02d.json'%num)
  args=[sys.executable,'-B','-m','quant_research.cli','storage','search','--lane','adaptive_etf_rotation','--query',query,'--out',str(output)]
  result=subprocess.run(args,capture_output=True);(A/('search-%02d.stdout'%num)).write_bytes(result.stdout);(A/('search-%02d.stderr'%num)).write_bytes(result.stderr);assert result.returncode==0,(query,result.stderr.decode('utf8','replace'))
  body=read_json(output);searches.append({'query':query,'raw_ref':session.reference(output),'legacy_truncated':body['legacy']['results_truncated'],'coverage':body['legacy']['coverage']})
 write_json(A/'history-readback.json',{'previous_completed':PREV,'originals':originals,'central_searches':searches,'all_nas_verified':True,'limitation':'有界词法检索和选定原文，不证明全历史新颖性'})
 write_json(R/'receipts/source-history.json',{'source_ref':session.reference(A/'source-audit.json'),'history_ref':session.reference(A/'history-readback.json'),'prechecked_codes':chosen,'originals':len(originals)})
 print(json.dumps({'source_ref':session.reference(A/'source-audit.json'),'history_ref':session.reference(A/'history-readback.json'),'codes':rows,'history_originals':len(originals)},ensure_ascii=False))
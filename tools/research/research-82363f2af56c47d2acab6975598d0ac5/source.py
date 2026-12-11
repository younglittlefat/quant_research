from pathlib import Path
import json,shutil
import numpy as np,pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
ROOT=Path.cwd().resolve();RUN='research-82363f2af56c47d2acab6975598d0ac5';A=ROOT/'artifacts/research-sessions'/RUN;O=A/'restored-originals';s=CentralStore();l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('source_and_exact_history'):
 inv=read_json(A/'full-source-inventory.json');r=pd.read_parquet(O/'return-library44.parquet').set_index('trade_date');q=pd.read_parquet(O/'snapshot-etf-quotes.parquet');basic=pd.read_parquet(O/'etf-basic.parquet')
 chosen=[c for c,v in inv['assets'].items() if v['eligible']==609 and v['missing_returns']==0 and v['observed']==609]
 rows={}
 for c in chosen:
  z=q[q.ts_code==c]; cols=['raw_open','raw_close','raw_high','raw_low','raw_pre_close','raw_amount']
  assert len(z)==609 and np.isfinite(z[cols].to_numpy()).all() and (z[cols].to_numpy()>0).all(),c
  assert z.raw_high.ge(z[['raw_open','raw_close','raw_low']].max(axis=1)).all() and z.raw_low.le(z[['raw_open','raw_close','raw_high']].min(axis=1)).all(),c
  rows[c]={'quotes':len(z),'identity':basic[basic.ts_code==c][['cname','index_name']].iloc[0].to_dict(),'open_range':[float(z.raw_open.min()),float(z.raw_open.max())],'one_lot_max_cny':float(100*z.raw_open.max()),'cash_distribution_events':int(z.cash_per_old_share.ne(0).sum()),'cash_distribution_min':float(z.cash_per_old_share.min()),'return_missing':int(r.loc['2021-07-01':'2023-12-29',c].isna().sum())}
 source={'sessions':609,'return_library_columns':44,'assets_with_quote_rows':sum(v['rows']>0 for v in inv['assets'].values()),'prechecked_full_609_carriers':len(chosen),'prechecked_codes':chosen,'chosen':rows,'returns_ref':session.reference(O/'return-library44.parquet'),'observed_ref':session.reference(O/'observed-components44.parquet'),'quote_ref':session.reference(O/'snapshot-etf-quotes.parquet'),'identity_ref':session.reference(O/'etf-basic.parquet'),'amount_unit':'CNY thousand','return_unit':'decimal total return','price_unit':'CNY/share','cash_per_old_share_unit':'CNY/old share on observed ex-date, not historical advance announcement','clock':'Retained T-close prefix; native T+1/T+2 raw open; current-vintage limitations','candidate_targets_or_returns_computed':False,'first_publication_pit_certified':False,'exact_opening_capacity_certified':False}
 write_json(A/'source-audit.json',source)
 paths=[ROOT/'docs/adaptive-etf-tracking-cost-development.md',ROOT/'reports/aer-cohorts-v1/base-review.md',ROOT/'reports/aer-cohorts-v1/source-and-funding-review.md']
 runs={'AER244':'research-dbb40c97f2bd47c9bcc902bb4f8ed928','AER240':'research-e49bca5b589040df93b7605390b0ad6f','AER220':'research-64b679907d8e4af49b0eaa4af5e28a16','AER237':'research-dc6221b552e145bcb3b42565746fb284'}
 for key,run in runs.items():
  ids=range(1,6) if key=='AER244' else (4,) if key=='AER240' else (2,) if key=='AER220' else (5,)
  for i in ids:
   for name in ('plan.md','review.md','result-reference.json'):
    paths.append(ROOT/'reports'/run/'candidates'/('%s-%02d'%(key,i))/name)
 for p in (ROOT/'reports'/runs['AER244']/'README.md',ROOT/'reports'/runs['AER244']/'ERRATUM.md'):
  paths.append(p)
 resolved=s.resolve_many(file_hash(p) for p in paths);out=[]
 for p in paths:
  sha=file_hash(p);dest=O/'history'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(resolved[sha],dest);assert file_hash(dest)==sha
  out.append({'item':p.parent.name,'name':p.name,'git_ref':session.reference(p),'restored_path':str(dest),'sha256':sha})
 searches=[]
 for p in sorted(A.glob('search-?.json')):
  v=read_json(p);searches.append({'query':p.stem,'raw_ref':session.reference(p),'legacy_coverage':v['legacy']['coverage'],'legacy_truncated':v['legacy']['results_truncated'],'external_complete':v['legacy']['external_scan']['eligible_scope_complete']})
 write_json(A/'history-readback.json',{'previous_completed':'research-dbb40c97f2bd47c9bcc902bb4f8ed928','central_searches':searches,'originals':out,'all_nas_verified':True,'frozen_AER240_provider':session.reference(ROOT/'tools/research'/runs['AER240']/'provider.py'),'frozen_AER244_provider':session.reference(ROOT/'tools/research'/runs['AER244']/'provider.py'),'limitation':'Bounded lexical search and selected originals; not full-history novelty proof.'})
 print(json.dumps({'prechecked':len(chosen),'rows':rows,'history_originals':len(out),'history_ref':session.reference(A/'history-readback.json'),'source_ref':session.reference(A/'source-audit.json')},ensure_ascii=False))
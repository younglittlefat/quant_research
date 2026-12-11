from common import *
import json, shutil, subprocess
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot
s=CentralStore(); l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('source_and_exact_history'):
 source=read_json(ART/'full-source-inventory.json'); O=ART/'restored-originals'; q=pd.read_parquet(O/'snapshot-etf-quotes.parquet'); ret=pd.read_parquet(O/'return-library44.parquet').set_index('trade_date'); observed=pd.read_parquet(O/'observed-components44.parquet').set_index('trade_date')
 rows={}
 for c,v in source['assets'].items():
  x=q.loc[q.ts_code.eq(c)]
  rows[c]={**v,'lot_min_cny':float(x.raw_open.min()*100) if len(x) else None,'lot_max_cny':float(x.raw_open.max()*100) if len(x) else None}
 m=read_json(ART/'contract.json'); codes=sorted(q.ts_code.unique()); contract=m['constraints']['assets']
 audit={'sessions':609,'return_library_columns':44,'quote_table_codes':len(codes),'quote_contract_intersection':len(set(codes)&set(contract)),'prechecked_codes':[c for c,v in rows.items() if v['eligible']==609 and v['observed']==609 and v['missing_returns']==0],'unquoted_returns':sorted(set(contract)-set(codes)),'quoted_not_in_contract':sorted(set(codes)-set(contract)),'assets':rows,'returns_ref':ref(O/'return-library44.parquet'),'observed_ref':ref(O/'observed-components44.parquet'),'quote_ref':ref(O/'snapshot-etf-quotes.parquet'),'identity_ref':ref(O/'etf-basic.parquet'),'price_unit':'CNY/share','amount_unit':'CNY thousand','return_unit':'decimal total return','clock':'retained ETF T-close; existing late-evening source admission, not first-publication/depth certification','candidate_targets_or_returns_computed':False}
 write_json(ART/'source-audit.json',audit)
 snap=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']); write_json(ART/'current-snapshot-manifest.json',snap.manifest)
 state=l.status()['state']; write_json(ART/'current-source-revisions.json',{'source_revision':m.get('source_revision'),'state_source_revisions':{k:v for k,v in state.items() if 'source' in k},'benchmark_config':m['benchmarks']['deployed']['config'],'manifest_ref':ref(ART/'current-snapshot-manifest.json')})
 searches=[]
 for n,query in enumerate(['dividend','fund_share','fund_nav','shibor','redemption','correlation','rebalancing','risk parity','trend','dual momentum','minimum variance','Hong Kong'],1):
  p=ART/('search-%02d.json'%n); x=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane',LANE,'--query',query,'--out',str(p)],capture_output=True); (ART/('search-%02d.stdout'%n)).write_bytes(x.stdout);(ART/('search-%02d.stderr'%n)).write_bytes(x.stderr); assert x.returncode==0,x.stderr.decode('utf8','replace'); searches.append({'query':query,'ref':ref(p)})
 paths=[]
 for run in ('research-cb04ee0ae48d4e2ea13f89a3bfd4b04a','research-e87a2cf51dde4757a8f79d6aca273019'):
  paths.extend((ROOT/'reports'/run).glob('candidates/*/review.md'));paths.extend((ROOT/'reports'/run).glob('candidates/*/*addendum*.md'));paths += [ROOT/'reports'/run/'README.md',ROOT/'reports'/run/'plan.md',ROOT/'tools/research'/run/'provider.py']
 paths += [ROOT/'tools/research/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a/provider-extra.py',ROOT/'tools/research/research-e87a2cf51dde4757a8f79d6aca273019/provider-v3.py',ROOT/'reports/aer-ten-rounds-20261002/README.md']
 resolved=s.resolve_many(file_hash(p) for p in paths); originals=[]
 for p in paths:
  sha=file_hash(p);dest=O/'history'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(resolved[sha],dest);assert file_hash(dest)==sha; originals.append({'name':str(p.relative_to(ROOT)),'git_ref':ref(p),'restored_ref':ref(dest)})
 write_json(ART/'history-readback.json',{'previous_completed':'research-e87a2cf51dde4757a8f79d6aca273019','originals':originals,'central_searches':searches,'all_nas_verified':True,'limitation':'bounded lexical search; whole-history novelty unknown'})
 write_json(REPORT/'receipts/source-history.json',{'source_ref':ref(ART/'source-audit.json'),'history_ref':ref(ART/'history-readback.json'),'originals':originals})
 print(json.dumps({'prechecked':audit['prechecked_codes'],'snapshot_tables':list(snap.manifest.get('tables',{})),'state_source_fields':[k for k in state if 'source' in k],'selected_prices':{c:{k:rows[c][k] for k in ('identity','lot_min_cny','lot_max_cny')} for c in ('511010.SH','511260.SH','159919.SZ','510880.SH','159920.SZ','159915.SZ','518880.SH')},'originals':len(originals)},ensure_ascii=False))

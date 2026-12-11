from common import *
import json, shutil, subprocess
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
store=CentralStore(); ledger=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(ledger) as timer,timer.stage('source_and_exact_history'):
 inv=read_json(ART/'full-source-inventory.json'); O=ART/'restored-originals'; q=pd.read_parquet(O/'snapshot-etf-quotes.parquet'); ret=pd.read_parquet(O/'return-library44.parquet').set_index('trade_date')
 chosen=[c for c,v in inv['assets'].items() if v['eligible']==609 and v['missing_returns']==0 and v['observed']==609]
 rows={}
 for c,v in inv['assets'].items():
  quote=q[q.ts_code==c]
  rows[c]={'identity':v['identity'],'rows':len(quote),'observed':v['observed'],'eligible':v['eligible'],'missing_returns':v['missing_returns'],'lot_max_cny':float(quote.raw_open.max()*100) if len(quote) else None,'ineligible_dates':[str(x)[:10] for x in quote.loc[~quote.eligible,'trade_date']]}
 allcodes=sorted(q.ts_code.unique()); contract=read_json(ART/'contract.json')['constraints']['assets']
 audit={'sessions':609,'return_library_columns':44,'quote_table_codes':len(allcodes),'quote_contract_intersection':len(set(allcodes)&set(contract)),'unquoted_returns':sorted(set(contract)-set(allcodes)),'quoted_not_in_contract':sorted(set(allcodes)-set(contract)),'prechecked_codes':chosen,'assets':rows,'returns_ref':ref(O/'return-library44.parquet'),'observed_ref':ref(O/'observed-components44.parquet'),'quote_ref':ref(O/'snapshot-etf-quotes.parquet'),'identity_ref':ref(O/'etf-basic.parquet'),'price_unit':'CNY/share','amount_unit':'CNY thousand','return_unit':'decimal total return','clock':'retained T-close exchange ETF prices/current vintage; no first-publication/depth certification','candidate_targets_or_returns_computed':False}
 write_json(ART/'source-audit.json',audit)
 searches=[]
 for num,query in enumerate(['risk parity','residual momentum','volume','rebalancing','downside beta'],1):
  dest=ART/('search-%02d.json'%num); r=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane',LANE,'--query',query,'--out',str(dest)],capture_output=True)
  (ART/('search-%02d.stdout'%num)).write_bytes(r.stdout);(ART/('search-%02d.stderr'%num)).write_bytes(r.stderr);assert r.returncode==0,r.stderr.decode('utf8','replace')
  body=read_json(dest); searches.append({'query':query,'ref':ref(dest),'legacy_truncated':body['legacy']['results_truncated'],'coverage':body['legacy']['coverage']})
 paths=list((ROOT/'reports/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a').rglob('review.md'))+[ROOT/'reports/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a/README.md',ROOT/'reports/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a/plan.md',ROOT/'tools/research/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a/provider.py',ROOT/'tools/research/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a/provider-extra.py',ROOT/'reports/research-725ec2dc664145598be516f7f71d94b5/plan.md',ROOT/'reports/research-159ec417706143a3af219664fa9a9c41/plan.md']
 resolved=store.resolve_many(file_hash(p) for p in paths); originals=[]
 for p in paths:
  sha=file_hash(p);dest=O/'history'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(resolved[sha],dest);assert file_hash(dest)==sha;originals.append({'name':str(p.relative_to(ROOT)),'git_ref':ref(p),'restored_ref':ref(dest)})
 write_json(ART/'history-readback.json',{'previous_completed':'research-cb04ee0ae48d4e2ea13f89a3bfd4b04a','originals':originals,'central_searches':searches,'all_nas_verified':True,'limitation':'bounded lexical search; unknown whole-history novelty'})
 write_json(REPORT/'receipts/source-history.json',{'source_ref':ref(ART/'source-audit.json'),'history_ref':ref(ART/'history-readback.json'),'quote_codes':len(allcodes),'intersection':len(set(allcodes)&set(contract)),'originals':originals})
 print(json.dumps({'source_ref':ref(ART/'source-audit.json'),'history_ref':ref(ART/'history-readback.json'),'selected':{c:rows[c] for c in ['511010.SH','511260.SH','159919.SZ','510880.SH','513500.SH','159915.SZ','159980.SZ','159981.SZ','159985.SZ']},'originals':len(originals)},ensure_ascii=False))
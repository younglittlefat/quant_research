"""Issuer adjudication; no historical result or signal is rewritten."""
from pathlib import Path
import os,shutil,urllib.request
import pandas as pd
from quant_research.adapters.storage import Snapshot,read_json,write_json,file_hash
from quant_research.adapters.market_inputs import load_stock_market

ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'artifacts/snapshots-v2';dest=ROOT/'artifacts/snapshots-v3'
evidence=ROOT/'artifacts/review/second-pass-v1'
rules=[
    {'ts_code':'002307.SZ','ex_date':'20240808','drop_end_date':'20240331','keep_end_date':'20240630','cash_per_share':.01,
     'url':'https://epaper.stcn.com/pic/202408/02/994069a1a20307fd962a44574dcee99b.pdf','file':'002307-20240802.pdf'},
    {'ts_code':'600188.SH','ex_date':'20220714','drop_end_date':'20220331','keep_end_date':'20211231','cash_per_share':2.,
     'url':'https://www.hkexnews.hk/listedco/listconews/sehk/2022/0707/2022070701149_c.pdf','file':'600188-20220707.pdf'}]
def copy_immutable(src,dst):
    if Path(src).suffix=='.json':return shutil.copy2(src,dst)
    try:os.link(src,dst)
    except OSError:shutil.copy2(src,dst)
    return dst
assert not dest.exists(),'Do not overwrite a frozen source revision'
shutil.copytree(source,dest,copy_function=copy_immutable)
snapshot=Snapshot(source/'stocks');frame=snapshot.table('dividend').copy()
for rule in rules:
    path=evidence/rule['file']
    urllib.request.urlretrieve(rule['url'],path)
    rule['document_sha256']=file_hash(path)
    match=frame.ts_code.eq(rule['ts_code'])&frame.ex_date.eq(rule['ex_date'])
    assert match.sum()==2
    frame=frame[~(match&frame.end_date.eq(rule['drop_end_date']))].copy()
    match=frame.ts_code.eq(rule['ts_code'])&frame.ex_date.eq(rule['ex_date'])
    assert match.sum()==1
    frame.loc[match,'cash_div_tax']=rule['cash_per_share']
path=dest/'stocks/dividend_second_pass.parquet';frame.to_parquet(path,index=False)
manifest=read_json(dest/'stocks/manifest.json')
manifest['entries']['v2_dividend']=dict(manifest['entries']['dividend'])
manifest['entries']['dividend']={**manifest['entries']['dividend'],'file':path.name,'sha256':file_hash(path),'rows':len(frame),'source_revision':'second-pass issuer review; 600188 total dividend 2.00, not special component 0.40'}
write_json(dest/'stocks/second_pass_adjudications.json',rules)
manifest['entries']['second_pass_adjudications']={'file':'second_pass_adjudications.json','sha256':file_hash(dest/'stocks/second_pass_adjudications.json')}
write_json(dest/'stocks/manifest.json',manifest)
revised=Snapshot(dest/'stocks');market=load_stock_market(revised)
audit=read_json(evidence/'new_action_audit.json');assert not audit['hits'] and audit['accounts']==270
write_json(ROOT/'reports/second-pass-v1/source_revision.json',{'old_identity':snapshot.identity,'new_identity':revised.identity,'rules':rules,'historical_accounts_checked':270,'record_holdings_checks':540,'affected_accounts':0,'audit_path':str((evidence/'new_action_audit.json').relative_to(ROOT)),'audit_sha256':file_hash(evidence/'new_action_audit.json'),'v3_normalization':'passed','historical_results':'initial-v2 preserved; no ex-entitlement or record holdings for both events; no PnL change','remaining_limit':'automatic duplicate guard does not verify every dividend amount against issuer; current-vintage financial statements remain exploratory'})
print('v3 prepared; native events',len(market.actions),'historical affected accounts 0')

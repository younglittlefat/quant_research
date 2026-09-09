"""Immutable source revision and proved-unaffected account reuse.

Only issuer-adjudicated action records change. No signals, quotes, costs,
parameters or research decision rules are edited after observing returns.
"""
from pathlib import Path
import os,shutil,json
import pandas as pd
from quant_research.adapters.storage import Snapshot,RunStore,read_json,write_json,file_hash
from quant_research.core.experiment import canonical_hash

ROOT=Path(__file__).resolve().parents[1]
original=ROOT/'artifacts/snapshots';revised=ROOT/'artifacts/snapshots-v2'
old_run=ROOT/'artifacts/runs/initial-v1';new_run=ROOT/'artifacts/runs/initial-v2'
source_rules=Path('D:/git/backtesting/scripts/research/bank_fire_cashflow/fire_iter39_action_adjudications.json')
rules=read_json(source_rules)

def link_or_copy(source,destination):
    # Every link points to our own immutable input or completed account. Mutable
    # JSON manifests are copied so replacing metadata cannot touch original bytes.
    if Path(source).suffix=='.json':return shutil.copy2(source,destination)
    try:os.link(source,destination)
    except OSError:shutil.copy2(source,destination)
    return destination

if not revised.exists():shutil.copytree(original,revised,copy_function=link_or_copy)
stock=original/'stocks';dest=revised/'stocks'
f=pd.read_parquet(stock/'dividend.parquet');before=f.copy();changes=[]
for case in rules['duplicate_fiscal_rows']:
    match=f.ts_code.eq(case['ts_code'])&f.ex_date.eq(case['ex_date'])&f.end_date.eq(case['drop_end_date'])
    changes.append({'kind':'duplicate_fiscal_entitlement','rows':int(match.sum()),'case':case})
    f=f[~match].copy()
for case in rules['nonholder_transfers']:
    match=f.ts_code.eq(case['ts_code'])&f.ex_date.eq(case['ex_date'])
    changes.append({'kind':'nonholder_share_transfer','rows':int(match.sum()),'case':case})
    f.loc[match,['stk_div','stk_bo_rate','stk_co_rate']]=0.
p=dest/'dividend_adjudicated.parquet';f.to_parquet(p,index=False)
manifest=read_json(stock/'manifest.json')
manifest['entries']['original_dividend']=dict(manifest['entries']['dividend'])
manifest['entries']['dividend']={**manifest['entries']['dividend'],'file':p.name,'sha256':file_hash(p),'rows':len(f),'source_revision':'issuer holder-entitlement adjudications; raw rows retained as original_dividend'}
write_json(dest/'holder_adjudications.json',rules)
manifest['entries']['holder_adjudications']={'file':'holder_adjudications.json','sha256':file_hash(dest/'holder_adjudications.json'),'source_file':str(source_rules),'source_sha256':file_hash(source_rules)}
write_json(dest/'manifest.json',manifest)
old_source=Snapshot(stock);new_source=Snapshot(dest)
assert old_source.identity!=new_source.identity
for name,entry in old_source.manifest['entries'].items():
    if name!='dividend':assert entry==new_source.manifest['entries'][name]
new_run.mkdir(parents=True,exist_ok=True)
if not (new_run/'_accounts').exists():shutil.copytree(old_run/'_accounts',new_run/'_accounts',copy_function=link_or_copy)
old_cache=RunStore(old_run/'_accounts');new_cache=RunStore(new_run/'_accounts')
affected=[];reused=[];seen=set()
for lane in ['bank_fire_cashflow','equity_market_neutral']:
    for path in sorted((old_run/lane/'items').glob('*/result.json')):
        r=read_json(path)
        for role,ref in r['accounts'].items():
            aid=ref['account_id']
            if aid in seen:continue
            seen.add(aid)
            tables,receipt=old_cache.load_account(aid,ref['identity'])
            a=tables['corporate_actions']
            impacted=[]
            for change in changes:
                if not change['rows'] or not len(a):continue
                c=change['case']
                ex=a[a.ts_code.eq(c['ts_code'])&pd.to_datetime(a.trade_date).eq(pd.Timestamp(c['ex_date']))&a.phase.eq('ex_entitlement')]
                if len(ex):impacted.append(change)
            identity={**ref['identity'],'sources':{**ref['identity']['sources'],'stocks':new_source.identity}}
            new_id=canonical_hash(identity)
            if impacted:
                affected.append({'item':r['item_id'],'role':role,'old_account':aid,'new_account':new_id,'changes':impacted})
                continue
            # Native account records ex_entitlement for every positive record
            # holding, including share-only distributions. No row proves zero
            # recorded holdings for these specific corrections, not just no fills.
            audit={**receipt['audit'],'source_revision_reuse':{'status':'proved_unaffected','old_source':old_source.identity,'new_source':new_source.identity,'original_account':aid,'changed_action_record_holdings':0,'unchanged_quotes_signals_and_rules':True}}
            if not new_cache.load_account(new_id,identity):new_cache.save_account(new_id,tables,identity,audit)
            reused.append({'old_account':aid,'new_account':new_id,'item':r['item_id'],'role':role})
write_json(ROOT/'artifacts/verification/action_revision.json',{'supersedes':'initial-v1','effective_run':'initial-v2','old_source':old_source.identity,'new_source':new_source.identity,'changes':changes,'affected':affected,'proved_unaffected_reused':reused,'signal_changed':False,'rule_changed':False,'raw_snapshot_preserved':True})
print('proved unaffected',len(reused),'accounts; must replay',len(affected),'accounts',flush=True)

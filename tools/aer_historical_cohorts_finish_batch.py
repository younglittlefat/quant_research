"""Continue the same owned batch; isolate real missing-price blocks by parent."""
from pathlib import Path
from datetime import datetime,timezone
import time,json,shutil,traceback,io
import pandas as pd
import aer_historical_cohorts_recovery as batch
from aer_historical_cohorts_continue import pinned_prepare
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot,RunStore,read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.execution import account_request
from quant_research.core.experiment import canonical_hash
from quant_research.runner import execute_account

ROOT=batch.ROOT; RUN=batch.OUT; PREP=batch.PREP

def main():
    fix=ROOT/'artifacts/aer-historical-cohorts-block-isolation-v2'; fix.mkdir(exist_ok=False)
    ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT); state=ledger.status()['state']
    token=state['lease']['token']; assert state['lease']['trial_id']==batch.TRIAL
    write_json(fix/'continuation.json',{'started_at':datetime.now(timezone.utc).isoformat(),
        'original_failure':read_json(RUN/'errors.json'),'original_claim':read_json(RUN/'claim.json'),
        'rule':'Preserve real missing held quotes as individual data blocks. Canonicalize sliced receipt schema by Parquet roundtrip before account identity; assert all values unchanged. Resume verified completed items without rerunning them.',
        'schema_failure':read_json(RUN/'unexpected-error.json'),
        'driver_ref':batch.ref(__file__)})
    shutil.copyfile(__file__,fix/Path(__file__).name); print(CentralStore().freeze_tree(fix),flush=True)
    started=time.perf_counter(); protocol=read_json(PREP/'protocol.json'); store=RunStore(RUN/'run')
    records=read_json(RUN/'accounts.json'); done={r['item'] for r in records}
    errors=[{'item':'A196-01','error':'Missing held quote: 2025-01-10/159612.SZ','kind':'missing_execution_price','prior_observed':True}]
    snapshots={}; base_prepared={}; base_accounts={}
    import quant_research.adapters.storage as storage
    import quant_research.lanes.aer_actual as actual
    def cached_snapshot(root,**kwargs):
        key=str(Path(root).resolve())
        if key not in snapshots: snapshots[key]=Snapshot(root,**kwargs)
        return snapshots[key]
    storage.Snapshot=cached_snapshot; actual.Snapshot=cached_snapshot
    for spec in protocol['specs']:
        item=spec['item']
        if item=='A196-01' or item in done: continue
        request={'lane':'adaptive_etf_rotation','window':batch.FULL,'execution':protocol['execution'],
                 'constraints':spec['parent_constraints'],'runtime':runtime_identity(),'data_refs':[]}
        item_rows=[]
        try:
            bp=spec['providers']['deployed']; key=canonical_hash(bp)
            with batch.timed('prepare_base',item=item,cached=key in base_prepared):
                if key not in base_prepared: base_prepared[key]=pinned_prepare(bp,request,ROOT)
                base=base_prepared[key]
            with batch.timed('prepare_candidate',item=item):
                cand=pinned_prepare(spec['providers']['information'],request,ROOT)
                assert cand['adapter'].sources==base['adapter'].sources
                assert cand['sessions'].equals(base['sessions'])
                for field in base['adapter'].quotes: pd.testing.assert_frame_equal(cand['adapter'].quotes[field],base['adapter'].quotes[field])
            with batch.timed('development_target_parity',item=item):
                central=CentralStore(); m=read_json(central.resolve(spec['source_bundle']['sha256']))['files']
                acc=read_json(central.resolve(m['accounts.json']['sha256']))
                key=next(k for k in acc if k.startswith('information:') and k.endswith(':normal')); aid=acc[key]['account_id']
                name=next(n for n in m if n.endswith('/'+aid+'/frozen_targets.parquet'))
                old=pd.read_parquet(central.resolve(m[name]['sha256'])).set_index('formation_date')
                pd.testing.assert_frame_equal(cand['targets'].loc[old.index].reindex(columns=old.columns),old,check_names=False,check_freq=False,atol=1e-12,rtol=0)
                (RUN/'targets').mkdir(exist_ok=True); cand['targets'].rename_axis('formation_date').reset_index().to_parquet(RUN/'targets'/f'{item}.parquet',index=False)
            for label,start in [('full','2021-07-01'),('fresh_2024','2024-01-01'),('fresh_2025','2025-01-01')]:
                ps={'deployed':batch.subset(base,start),'information':batch.subset(cand,start)}
                for prepared in ps.values():
                    receipt=prepared['details']['receipt']; canonical=pd.read_parquet(io.BytesIO(receipt.to_parquet(index=False)))
                    pd.testing.assert_frame_equal(canonical,receipt,check_exact=True,check_dtype=False)
                    prepared['details']['receipt']=canonical
                base_key=batch.economic_key(ps['deployed'])
                for scenario in ['normal','cost','delay']:
                    cost,delay=protocol['scenarios'][scenario]; pair=[]
                    for role,p in ps.items():
                        cachekey=(base_key,label,scenario)
                        hit=role=='deployed' and cachekey in base_accounts
                        with batch.timed('account',item=item,cohort=label,scenario=scenario,role=role,cached=hit):
                            if hit: account=base_accounts[cachekey]
                            else:
                                identity=account_request(request,spec['providers'][role],p,cost,delay); aid=canonical_hash(identity)
                                oldrun=ROOT/'artifacts/aer-historical-cohorts-v1/run'
                                shared=oldrun if label=='full' and (oldrun/'accounts'/aid/'manifest.json').exists() else None
                                _,account=execute_account(p['adapter'],store,store,aid,identity,p['targets'],p['details'],cost=cost,delay=delay,withdrawal=False,shared_cache=shared)
                                assert account['audit']['status']=='passed'
                                if role=='deployed': base_accounts[cachekey]=account
                        pair.append({'item':item,'name':spec['name'],'cohort':label,'scenario':scenario,'role':role,'account':account})
                    item_rows+=pair
            records+=item_rows
            write_json(RUN/'accounts.json',records)
            ledger.heartbeat(token,lease_seconds=3600)
        except Exception as e:
            error={'item':item,'error':str(e),'traceback':traceback.format_exc()}
            if isinstance(e,ValueError) and 'Missing held quote:' in str(e):
                error['kind']='missing_execution_price'; errors.append(error)
                print('DATA_BLOCKED',item,str(e),flush=True)
                write_json(RUN/'data-blocks.json',errors)
                continue
            write_json(RUN/'unexpected-error.json',error); raise
    result={'seconds':time.perf_counter()-started,'records':len(records),'complete_items':sorted({r['item'] for r in records}),
            'unique_accounts':len({r['account']['account_id'] for r in records}),'data_blocks':errors,'errors':[],
            'finished_at':datetime.now(timezone.utc).isoformat(),'token':token}
    write_json(RUN/'run-completion.json',result); write_json(RUN/'data-blocks.json',errors)
    print('RUN_COMPLETE',json.dumps({k:v for k,v in result.items() if k not in ['token','data_blocks']},ensure_ascii=False),flush=True)

if __name__=='__main__': main()

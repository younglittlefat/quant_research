"""One authorized, descriptive batch of frozen AER parents; no new alpha search."""
from copy import deepcopy, copy
from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager
import argparse
import json
import shutil
import time
import traceback
import numpy as np
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash, RunStore, Snapshot
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref, runtime_identity
from quant_research.continuity.execution import prepare, account_request, variants
from quant_research.core.experiment import canonical_hash
from quant_research.core.evaluation import metrics
from quant_research.runner import execute_account, frame_identity

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/aer-historical-cohorts-recovery-v1'
PREP=ROOT/'artifacts/aer-historical-cohorts-recovery-preparation-v1'
TRIAL='AER-HISTORICAL-COHORTS-171'
DIRECTION='authorized-historical-cohorts-execution-repair'
FULL={'start':'2021-07-01','end':'2026-07-16'}
AUTH=ROOT/'docs/aer-historical-cohorts-authorization.md'

def ref(path):
    return {'path':str(Path(path).resolve()),'sha256':file_hash(path)}

@contextmanager
def timed(stage,**fields):
    begin=time.perf_counter(); OUT.mkdir(exist_ok=True,parents=True)
    row={'stage':stage,**fields,'started_at':datetime.now(timezone.utc).isoformat()}
    try:
        yield
        row['status']='completed'
    except Exception as e:
        row.update(status='failed',error=str(e)); raise
    finally:
        row.update(seconds=time.perf_counter()-begin,finished_at=datetime.now(timezone.utc).isoformat())
        with (OUT/'timing.jsonl').open('a',encoding='utf-8') as f: f.write(json.dumps(row,ensure_ascii=False)+'\n')
        print(json.dumps(row,ensure_ascii=False),flush=True)

def preflight():
    assert not (PREP/'protocol.json').exists()
    PREP.mkdir(parents=True,exist_ok=True)
    s=CentralStore(); l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=l.status(); assert not before['state']['lease'] and not l.handoff(compact=True)['pending_trials']
    write_json(PREP/'lane-before.json',before)
    old=read_json(s.resolve('ac17373d7d975ac82bc8080c2f5566747aaa11e7d5b9e1080cb2ee3a7c0a19d1'))['files']
    prior=read_json(s.resolve(old['snapshot.json']['sha256']))
    write_json(PREP/'prior-status.json',prior)
    copied={}; snapshots={}; specs=[]; proof=[]
    def copy_ref(r):
        if r['sha256'] not in copied:
            src=s.resolve(r['sha256']); dst=PREP/'inputs'/r['sha256']/Path(r['path']).name
            dst.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(src,dst)
            assert file_hash(dst)==r['sha256']; copied[r['sha256']]=ref(dst)
            proof.append({'original_ref':r,'local_ref':copied[r['sha256']]})
        return copied[r['sha256']]
    def remap(v):
        if isinstance(v,dict):
            if 'path' in v and 'sha256' in v: return copy_ref(v)
            return {k:remap(x) for k,x in v.items()}
        if isinstance(v,list): return [remap(x) for x in v]
        return v
    with timed('input_freeze'):
        for row in sorted(prior['rows'],key=lambda r:r['item']):
            m=read_json(s.resolve(row['source_bundle']['sha256']))['files']
            design=read_json(s.resolve(m['design.json']['sha256']))
            ps=design['providers']; chosen={role:deepcopy(ps[role]) for role in ['deployed','information']}
            for p in chosen.values():
                c=p['config']; original_root=Path(c['snapshot_root'])
                if not original_root.is_absolute(): original_root=Path('D:/git/quant-research')/original_root
                ident=c['snapshot_identity']
                if ident not in snapshots:
                    snapshot=Snapshot(original_root); assert snapshot.identity==ident
                    dest=PREP/'snapshots'/ident; dest.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(original_root/'manifest.json',dest/'manifest.json')
                    for entry in snapshot.manifest['entries'].values():
                        target=dest/entry['file']; target.parent.mkdir(parents=True,exist_ok=True)
                        shutil.copyfile(original_root/entry['file'],target)
                        assert file_hash(target)==entry['sha256']
                    snapshots[ident]=str(dest)
                c['snapshot_root']=snapshots[ident]
            projected=remap(chosen)
            specs.append({'item':row['item'],'name':row['name'],'parent_trial':row['trial_id'],
                'source_bundle':row['source_bundle'],'original_providers':ps,
                'providers':projected,'old_development_metrics':row['metrics'],
                'old_window':row['window'],'original_status':row['original_status']})
        assert len(specs)==17 and l.status()==before
        write_json(PREP/'input-proofs.json',proof)
        protocol={'created_at':datetime.now(timezone.utc).isoformat(),'trial_id':TRIAL,'specs':specs,
            'parents':[r['parent_trial'] for r in specs],'full_window':FULL,
            'fresh_starts':['2024-01-01','2025-01-01'],
            'scenarios':{'normal':[1.,1],'cost':[4.,1],'delay':[1.,2]},
            'slices':['full','2024_to_end','2025_to_end','recent_12m','recent_24m','each_calendar_year'],
            'ranking':'Within same cohort order annual net-return gap; all 17 retained, no shortlist tuning.',
            'execution':l.mandate(before['state'])['execution'],'constraints':l.mandate(before['state'])['constraints'],
            'qualification':'Historical descriptive only; all old failures, conditional vintages and future confirmation gates retained.',
            'fresh_start_semantics':'Cash 50000, no positions or old receivables; signal state warmed by full frozen history, no parameter refit.',
            'cache_policy':'Snapshot hash verified once per distinct snapshot; shared Base only for identical economic inputs. Independent fresh adapters filter corporate actions to each account window.',
            'plan':['1 run and profile','2 verify compare archive','3 reconstruct prior efficiency','4 prescribe timing and stop disciplines'],
            'authorization_ref':ref(AUTH),'driver_ref':ref(__file__),'runtime':runtime_identity(),
            'preflight_failures':['Read-only inventory attempted two absent filenames and one Windows rg glob; no research execution or ledger mutation occurred.']}
        write_json(PREP/'protocol.json',protocol)
        shutil.copyfile(AUTH,PREP/AUTH.name)
        shutil.copyfile(__file__,PREP/Path(__file__).name)
    print('PREFLIGHT_READY',flush=True)

def register():
    s=CentralStore(); l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    before=l.status(); protocol=read_json(PREP/'protocol.json')
    assert before==read_json(PREP/'lane-before.json')
    bundle=s.freeze_tree(PREP); m=deepcopy(l.mandate(before['state']))
    m['historical_diagnostic_policy']={'authorization_ref':ref(AUTH),'protocol_ref':ref(PREP/'protocol.json'),
        'parent_trials':protocol['parents'],'scope':'This exact batch only; original criteria and statistics unchanged; no promotion.',
        'parent_asset_scopes':{r['item']:r['parent_constraints']['assets'] for r in protocol['specs']}}
    l.revise({'mandate':m,'authorization_ref':ref(AUTH),'reason':'User authorized the frozen 17-parent historical diagnostic and profiling; preserve all original gates and failures.'})
    after=l.status()['state']
    for k in ['used','trials','exposures','confirmations','rounds']: assert after[k]==before['state'][k]
    l.direction({'direction_id':DIRECTION,'mechanism':'已冻结17个机制的用户授权历史cohort诊断',
        'difference':'No new economic hypothesis, source or parameter; separate descriptive historical evidence from deployment qualification.',
        'scope':{'assets':m['constraints']['assets'],'holding_sessions':5,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':'Input mismatch, account audit failure or unmatched Base invalidates affected comparisons.',
        'priority_reason':'Answer the requested recent comparison before any further mechanism search.',
        'memory_query':'cohort','memory_application':'Reopen all 17 exact parents from NAS; retain their development failures and full historical exposure. No new mechanism claimed.',
        'history_refs':[bundle]+[r['source_bundle'] for r in protocol['specs']]})
    l.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Authorized finite historical comparison batch.',
              'next_action':'Prepare each frozen signal once, replay full and two fresh accounts, then compare and profile.'})
    card={k:'Historical descriptive batch; no promotion inference.' for k in ['history_application','mechanism_difference','matched_controls','observations','active_risk_assumptions','power_method','falsifier','stop_condition']}
    card.update(history_refs=[bundle],data_availability={'input_bundle':bundle},effect_threshold=m['criteria']['min_annual_return_gap'])
    plan={'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'historical_diagnostic',
        'window':FULL,'expected':'Complete paired histories and measured runtime; no assumed winner.',
        'falsifier':'Any input or ledger mismatch invalidates affected rows.',
        'resources':{'seconds':14400.,'data_calls':0,'storage_bytes':2147483648},
        'memory_application':'All exact original parent failures and exposure retained; additional history is descriptive.',
        'diagnostic_question':'How do all 17 frozen candidates compare with their exact Base across the requested cohorts and costs?',
        'parent_trials':protocol['parents'],'protocol_ref':ref(PREP/'protocol.json'),'selection_card':card,
        'controls':{'deployed':protocol['specs'][0]['providers']['deployed']},'data_refs':[bundle],
        'repair_of':'AER-HISTORICAL-COHORTS-170','repair_reason':'Reset sliced receipt index and use each frozen parent asset scope.',
        'repair_refs':[read_json(ROOT/'artifacts/aer-historical-cohorts-failure-ref.json')['bundle']]}
    l.plan(plan); write_json(OUT/'registration.json',{'input_bundle':bundle,'plan':plan,'handoff':l.handoff(compact=True)})
    print('REGISTERED',flush=True)

def subset(p,start):
    dates=p['sessions'][p['sessions']>=pd.Timestamp(start)]
    q={**p,'sessions':dates,'targets':p['targets'].loc[dates].copy(),
       'details':{'decisions':pd.DatetimeIndex(p['details']['decisions']).intersection(dates),
                  'receipt':p['details']['receipt'].loc[p['details']['receipt'].formation_date.isin(dates)].reset_index(drop=True)}}
    a=copy(p['adapter']); a.quotes={k:v.loc[dates].copy() for k,v in a.quotes.items()}
    a.dividends=a.dividends[pd.to_datetime(a.dividends.record_date,format='mixed').isin(dates)].copy()
    a.splits=[e for e in a.splits if pd.Timestamp(e['record_date']) in dates and pd.Timestamp(e['effective_date']) in dates]
    if getattr(a,'session',None) is not None:
        a.session={k:v.loc[dates].copy() if isinstance(v,pd.DataFrame) else v for k,v in a.session.items()}
    q['adapter']=a
    return q

def economic_key(p):
    a=p['adapter']
    return canonical_hash({'sources':a.sources,'quotes':{k:frame_identity(v) for k,v in a.quotes.items()},
        'targets':frame_identity(p['targets']),'dividends':frame_identity(a.dividends),
        'splits':a.splits,'basis':a.basis,'dates':[str(x) for x in p['details']['decisions']],
        'session':{k:frame_identity(v) if isinstance(v,pd.DataFrame) else v for k,v in getattr(a,'session',{}).items()}})

def run():
    protocol=read_json(PREP/'protocol.json'); l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
    assert protocol['driver_ref']['sha256']==file_hash(__file__)
    token=l.claim(TRIAL,owner='primary-agent-historical-cohorts',lease_seconds=3600)['token']
    write_json(OUT/'claim.json',{'token':token,'started_at':datetime.now(timezone.utc).isoformat()})
    start=time.perf_counter(); records=[]; errors=[]; bases={}; prepared_bases={}; snapshots={}
    # Explicit per-batch snapshot cache; all input bytes copied and hashed before registration.
    import quant_research.adapters.storage as storage
    import quant_research.lanes.aer_actual as actual
    def cached_snapshot(root,**kw):
        key=str(Path(root).resolve())
        if key not in snapshots: snapshots[key]=Snapshot(root,**kw)
        return snapshots[key]
    storage.Snapshot=cached_snapshot; actual.Snapshot=cached_snapshot
    store=RunStore(OUT/'run')
    request={'lane':'adaptive_etf_rotation','window':FULL,'execution':protocol['execution'],
             'constraints':protocol['constraints'],'runtime':runtime_identity(),'data_refs':[]}
    for spec in protocol['specs']:
        item=spec['item']
        try:
            request['constraints']=spec['parent_constraints']
            base_provider=spec['providers']['deployed']; bk=canonical_hash(base_provider)
            with timed('prepare_base',item=item,cached=bk in prepared_bases):
                if bk not in prepared_bases: prepared_bases[bk]=prepare(base_provider,request,ROOT)
                base=prepared_bases[bk]
            with timed('prepare_candidate',item=item):
                candidate=prepare(spec['providers']['information'],request,ROOT)
                assert candidate['adapter'].sources==base['adapter'].sources
                assert candidate['sessions'].equals(base['sessions'])
                for k in base['adapter'].quotes: pd.testing.assert_frame_equal(candidate['adapter'].quotes[k],base['adapter'].quotes[k])
            # Warm-state targets must reproduce every original development target.
            with timed('development_target_parity',item=item):
                central=CentralStore(); manifest=read_json(central.resolve(spec['source_bundle']['sha256']))['files']
                acc=read_json(central.resolve(manifest['accounts.json']['sha256']))
                key=next(k for k in acc if k.startswith('information:') and k.endswith(':normal'))
                aid=acc[key]['account_id']
                name=next(n for n in manifest if n.endswith('/'+aid+'/frozen_targets.parquet'))
                old=pd.read_parquet(central.resolve(manifest[name]['sha256'])).set_index('formation_date')
                now=candidate['targets'].loc[old.index].reindex(columns=old.columns)
                pd.testing.assert_frame_equal(now,old,check_names=False,check_freq=False,atol=1e-12,rtol=0)
                target_path=OUT/'targets'/f'{item}.parquet'; target_path.parent.mkdir(exist_ok=True)
                candidate['targets'].rename_axis('formation_date').reset_index().to_parquet(target_path,index=False)
            for label,begin in [('full','2021-07-01'),('fresh_2024','2024-01-01'),('fresh_2025','2025-01-01')]:
                ps={'deployed':subset(base,begin),'information':subset(candidate,begin)}
                for scenario,(cost,delay) in protocol['scenarios'].items():
                    for role,p in ps.items():
                        cachekey=(economic_key(p),label,scenario) if role=='deployed' else None
                        with timed('account',item=item,cohort=label,scenario=scenario,role=role,cached=cachekey in bases):
                            if role=='deployed' and cachekey in bases:
                                account=bases[cachekey]
                            else:
                                identity=account_request(request,spec['providers'][role],p,cost,delay)
                                aid=canonical_hash(identity)
                                data,account=execute_account(p['adapter'],store,store,aid,identity,p['targets'],p['details'],cost=cost,delay=delay,withdrawal=False,
                                    shared_cache=ROOT/'artifacts/aer-historical-cohorts-v1/run' if label=='full' and (ROOT/'artifacts/aer-historical-cohorts-v1/run/accounts'/aid/'manifest.json').exists() else None)
                                assert account['audit']['status']=='passed'
                                if role=='deployed': bases[cachekey]=account
                        records.append({'item':item,'name':spec['name'],'cohort':label,'scenario':scenario,'role':role,'account':account})
            write_json(OUT/'accounts.json',records)
            l.heartbeat(token,lease_seconds=3600)
        except Exception as e:
            errors.append({'item':item,'error':str(e),'traceback':traceback.format_exc()})
            write_json(OUT/'errors.json',errors); print('ITEM_FAILED',item,str(e),flush=True)
            raise
    write_json(OUT/'run-completion.json',{'seconds':time.perf_counter()-start,'records':len(records),
        'unique_accounts':len({r['account']['account_id'] for r in records}),'errors':errors,
        'finished_at':datetime.now(timezone.utc).isoformat(),'token':token})
    print('RUN_COMPLETE',len(records),len(errors),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['preflight','register','run'])
    globals()[parser.parse_args().action]()

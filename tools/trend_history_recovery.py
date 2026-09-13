"""Recover unclassified legacy trend requests and frozen target evidence; no returns."""
from copy import deepcopy
from pathlib import Path
import json
import re
import shutil
import subprocess
import sys
import time

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import require
from quant_research.core.experiment import EvidenceError
from trend_history_inventory import ref, records

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
TRIAL='TREND-HISTORY-RECOVERY-27'
DIRECTION='trend-unclassified-history-and-target-recovery-nullable-repair'
REPAIR=OUT/'TREND-HISTORY-RECOVERY-26/21154684b0464b8bb2e8ccc6407b6e92/failure.json'
EARLY=['9297b52f730a429494262af1f2d00c7e','baacd36ea59b41fbb3862e6cdc691688',
    'f70f83b458314da99e724fb6973e272e','7a3513740ba74f3eb60490acc3fa1d04','34f49b0c39ac44f2b94d8f2d679687bb']


def identifier_summary(series):
    values=series.dropna().astype(str)
    return {'distinct':int(values.nunique()),'nulls':int(series.isna().sum()),
        'min':values.min() if len(values) else None,'max':values.max() if len(values) else None}


def main():
    ledger=MySQLResearchLedger('trend_following',workspace=ROOT)
    state=ledger.status()['state']
    require(state['lease'] is None and TRIAL not in state['trials'],'inspect existing recovery before attempting again')
    mandate=deepcopy(ledger.mandate(state))
    mandate['plan_allocation']={'engineering':24,'research':40}
    ledger.revise({'mandate':mandate,'authorization_ref':mandate['requirements_ref'],
        'reason':'The authorized historical capital campaign requires unclassified-source recovery and native contract admission. Reallocate four unspent research plan slots to engineering inside the same64 total; retain every previous plan and resource consumption.'})
    response=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search',
        '--lane','trend_following','--query','capital','--limit','5'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',check=True)
    history=json.loads(response.stdout)
    write_json(OUT/'recovery-history-search.json',history)
    ledger.direction({'direction_id':DIRECTION,'mechanism':'Recover frozen historical formulas and target identity before capital replay',
        'difference':'The first inventory used explicit lane tags; known promising early research rounds have null tags and need request-based recovery. Restore native target grids including unavailable-source boundaries.',
        'scope':{'assets':mandate['constraints']['assets'],'holding_sessions':1,'max_gross':1.,'tushare_points':8000},
        'data_status':'available','first_falsifier':'Missing request, target, native capital or source horizon remains unresolved; it cannot be turned into a negative strategy result.',
        'priority_reason':'User requested all promising historical strategies, including early retained anchors.',
        'memory_query':'capital','memory_application':'Inventory23 is complete only for explicitly tagged runs. Expand coverage and keep that limitation, old failed accounting and unviewed capital results separate.',
        'history_refs':[ref(OUT/'recovery-history-search.json'),read_json(OUT/'inventory-latest.json')['bundle']],
        'parent_mechanism':'trend-unclassified-history-and-target-recovery',
        'reopening':{'reason':'Handle nullable identifiers in native derivative target metadata without altering original rows; no new strategy returns.','evidence_refs':[ref(REPAIR)]}})
    ledger.decide({'mode':'focused','direction_id':DIRECTION,'reason':'Restore historical policy evidence before selecting and executing capital comparisons.',
        'next_action':'Recover unclassified requests and all primary frozen target grids, check dates/symbols/weights, then freeze potential coverage.'})
    ledger.plan({'trial_id':TRIAL,'direction_id':DIRECTION,'kind':'diagnostic','stage':'source_check',
        'window':{'start':'2020-08-13','end':'2026-09-08'},'diagnostic_code_ref':ref(__file__),
        'diagnostic_question':'Which unclassified early trend definitions and native target grids can be restored with verified original identities?',
        'data_refs':[mandate['requirements_ref'],read_json(OUT/'inventory-latest.json')['bundle']],
        'resources':{'seconds':1800.,'data_calls':0,'storage_bytes':536870912},
        'expected':'Registered frozen ETF target grids exist; recent extension and derivative executability need separate admission.',
        'falsifier':'Incomplete source recovery prevents an account-ready claim; no newly computed candidate returns are allowed.',
        'memory_application':'No new formula, candidate result, independent sample or historical round is created.',
        'repair_of':'TREND-HISTORY-RECOVERY-26','repair_reason':'Summarize nonnull identifiers as strings and retain explicit null counts.','repair_refs':[ref(REPAIR)]})
    lease=ledger.claim(TRIAL,owner='trend-continuous',lease_seconds=2400)
    root=OUT/TRIAL/lease['token'];root.mkdir(parents=True)
    started=time.perf_counter()
    try:
        inventory=Path(read_json(OUT/'inventory-latest.json')['root'])
        runs=read_json(inventory/'registered-runs.json')
        items=read_json(inventory/'items.json')
        with ledger.store.connection() as con,con.cursor() as c:
            extra=records(c,"SELECT r.* FROM research_artifact_run r WHERE r.strategy_family IS NULL AND (r.source_path LIKE %s OR r.metadata_json LIKE %s OR r.title LIKE %s OR EXISTS (SELECT 1 FROM research_artifact_document d WHERE d.run_id=r.run_id AND d.logical_name IN ('strategy_lane_metadata.json','request.json') AND (d.content_json LIKE %s OR d.content_text LIKE %s OR d.content_json LIKE %s OR d.content_json LIKE %s OR d.content_json LIKE %s OR d.content_json LIKE %s)))",
                ('%trend%','%trend%','%trend%','%trend_following%','%trend_following%','%family_mix_portfolio%','%supertrend%','%macd_cross%','%aroon_hybrid%'))
            write_json(root/'additional-run-catalog.json',extra)
            all_ids={r['run_id'] for r in extra}|set(EARLY)
            names=['request.json','analysis_summary.json','summary.json','round_manifest.json','linked_pool_run.json',
                'linked_backtest_run.json','linked_family_mix_run.json','strategy_lane_metadata.json','knowledge_review.json',
                'family_mix/summary.json','family_mix/walk_forward_validation.json','effective_config.json']
            docs=records(c,'SELECT run_id,logical_name,sha256,content_json,content_text FROM research_artifact_document WHERE run_id IN ('+
                ','.join(['%s']*len(all_ids))+') AND logical_name IN ('+','.join(['%s']*len(names))+')',(*sorted(all_ids),*names))
        recovered=[]
        for doc in docs:
            body=json.loads(doc['content_json']) if doc['content_json'] is not None else doc['content_text']
            if body is None:
                p=ledger.store.resolve(doc['sha256']);body=p.read_text(encoding='utf-8-sig')
                if doc['logical_name'].endswith('.json'):body=json.loads(body)
            envelope={'run_id':doc['run_id'],'logical_name':doc['logical_name'],'source_sha256':doc['sha256'],'body':body}
            filename=root/'documents'/doc['run_id']/(doc['logical_name']+'.envelope.json')
            write_json(filename,envelope);recovered.append({k:envelope[k] for k in ['run_id','logical_name','source_sha256']})
        write_json(root/'recovered-documents.json',recovered)
        print(f'Recovered {len(extra)} additional run identities and {len(recovered)} original request/decision documents.',flush=True)
        primary={}
        for row in runs:
            match=re.search(r'trend_iter(\d+)_',row['run_id'])
            if not match or 'retrospective' in row['run_id']:continue
            n=int(match[1])
            if not 3<=n<=41:continue
            count=sum(i['run_id']==row['run_id'] and i['role']=='candidate' for i in items)
            if not count:continue
            old=primary.get(n)
            if old is None or row['run_id'].endswith('_r1') or count>old[0]:primary[n]=(count,row)
        require(set(primary)==set(range(3,42)),'primary historical round coverage differs')
        recovered_targets=[]
        for n,(_,run) in sorted(primary.items()):
            rid=run['run_id']
            catalog=[d for d in read_json(inventory/'document-catalog.json') if d['run_id']==rid and
                any(k in d['logical_name'].lower() for k in ['target_position','derivative_target','overlay_target'])]
            entry={'round':n,'run_id':rid,'candidate_count':primary[n][0],'documents':[]}
            for doc in catalog:
                try:
                    value=ledger.store.legacy_document(rid,doc['logical_name'])
                except EvidenceError as exc:
                    if 'object is not registered' not in str(exc):raise
                    with ledger.store.connection() as con,con.cursor() as c:
                        c.execute('SELECT object_uri FROM research_artifact_document WHERE run_id=%s AND logical_name=%s',(rid,doc['logical_name']))
                        uri=c.fetchone()[0]
                    original=Path(uri)
                    if not original.is_file():
                        entry['documents'].append({'logical_name':doc['logical_name'],'status':'missing_registered_original',
                            'source_sha256':doc['sha256'],'original_uri':uri});continue
                    if ref(original)['sha256']!=doc['sha256']:
                        entry['documents'].append({'logical_name':doc['logical_name'],'status':'registered_original_hash_differs',
                            'source_sha256':doc['sha256'],'original_uri':uri,'actual_sha256':ref(original)['sha256']});continue
                    obj=ledger.store.stage_object(original,expected=doc['sha256'])
                    ledger.store.register_objects([{**obj,'sources':['backtesting:'+uri]}])
                    value=ledger.store.legacy_document(rid,doc['logical_name'])
                if 'path' not in value:
                    entry['documents'].append({'logical_name':doc['logical_name'],'status':'inline_non_table','source_sha256':value['sha256']});continue
                source=Path(value['path']);target=root/'targets'/rid/(doc['logical_name'].replace('/','__')+'.csv')
                target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
                require(ref(target)['sha256']==value['sha256'],'target copy changed original bytes')
                frame=pd.read_csv(target)
                info={'logical_name':doc['logical_name'],'source_sha256':value['sha256'],'local_ref':ref(target),
                    'rows':len(frame),'columns':list(frame),'status':'restored'}
                for col in ['formation_date','ts_code','item_id']:
                    if col in frame:
                        info[col]=identifier_summary(frame[col])
                if {'formation_date','ts_code','item_id','target_weight'}.issubset(frame):
                    info['duplicate_keys']=int(frame.duplicated(['formation_date','ts_code','item_id']).sum())
                    info['nonfinite_weights']=int((~pd.to_numeric(frame.target_weight,errors='coerce').map(lambda x:pd.notna(x) and abs(x)<float('inf'))).sum())
                    info['symbols']=sorted(frame.ts_code.dropna().unique().tolist())
                    info['item_ids']=sorted(frame.item_id.dropna().unique().tolist())
                entry['documents'].append(info)
            recovered_targets.append(entry)
            ledger.heartbeat(lease['token'],lease_seconds=2400)
            print(f'Frozen targets inspected: iter{n:02d}, {len(catalog)} target documents.',flush=True)
        write_json(root/'target-recovery.json',recovered_targets)
        finding={'additional_run_identities':len(extra),'additional_original_documents':len(recovered),
            'primary_rounds':len(primary),'primary_candidate_rows':sum(v[0] for v in primary.values()),
            'target_documents':sum(len(r['documents']) for r in recovered_targets),'new_returns_computed':0,
            'history_complete':False,'boundary':'Request-based expansion recovers previously unclassified registrations; unknown or absent historic attempts remain unknown. Target restoration is not recent source extension or execution admission.'}
        write_json(root/'summary.json',finding);bundle=ledger.store.freeze_tree(root)
        ledger.finish(lease['token'],outcome={'finding':finding,'evidence_refs':[bundle,ref(root/'summary.json')]},
            usage={'seconds':time.perf_counter()-started,'data_calls':0,'storage_bytes':sum(p.stat().st_size for p in root.rglob('*') if p.is_file())},
            reflection={'observed':f'Restored {len(recovered)} early/unclassified documents and primary targets for39 rounds without new returns.',
                'explanation':'Explicit lane tagging missed legacy research rounds. Original target horizons and native execution roles are now inspectable.',
                'next_action':'Freeze potential selection and exclusions using corrected old evidence; separately admit original execution calendars, recent input extension and native derivative feasibility.',
                'memory_application':'All earlier failures and capital levels retained. No claim of a comparable global winner or complete unknown history.',
                'failure_boundary':finding['boundary'],'learning_refs':[ref(root/'summary.json')]})
        write_json(OUT/'recovery-latest.json',{'root':str(root),'bundle':bundle,'finding':finding})
        print(json.dumps(finding),flush=True)
    except BaseException as exc:
        write_json(root/'failure.json',{'type':type(exc).__name__,'reason':str(exc)})
        ledger.store.freeze_tree(root)
        if ledger.status()['state']['lease']:ledger.fail(lease['token'],kind='implementation',reason=type(exc).__name__+': '+str(exc))
        raise


if __name__=='__main__':main()

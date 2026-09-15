"""Recover charged/settled timing from the authoritative event chain, not guesses."""
from pathlib import Path
from collections import defaultdict
from datetime import datetime,timezone
import json
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.ledger import _apply
from quant_research.core.experiment import canonical_hash
from research_timing import ResearchTiming

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'artifacts/aer-efficiency-review-v1'

def main():
    timer=ResearchTiming(OUT/'timing.jsonl',run_id='aer-efficiency-review-20260915',lane='adaptive_etf_rotation')
    prior=read_json(ROOT/'artifacts/aer-historical-cohorts-preparation-v1/lane-before.json')
    attempts={}; events=[]; reconstructed=None; previous=None
    with timer.stage('historical_event_reconstruction') as count:
        store=CentralStore()
        with store.connection() as con,con.cursor() as c:
            c.execute(f'SELECT seq,body,sha256 FROM {store.prefix}event WHERE stream_key=%s AND seq<=%s ORDER BY seq',('lane:adaptive_etf_rotation',prior['sequence']))
            raw=c.fetchall()
        for seq,body,digest in raw:
            event=json.loads(body); assert canonical_hash(event)==digest and event['previous']==previous
            before_used=dict(reconstructed['used']) if reconstructed else dict.fromkeys(['seconds','data_calls','storage_bytes','trials','attempts'],0)
            before_lease=dict(reconstructed['lease']) if reconstructed and reconstructed['lease'] else None
            reconstructed=_apply(reconstructed,event['changes']); previous=digest
            delta={k:reconstructed['used'][k]-before_used[k] for k in before_used}
            if event['operation']=='claim':
                lease=reconstructed['lease']; token=lease['token']; tid=lease['trial_id']; t=reconstructed['trials'][tid]
                attempts[token]={'trial':tid,'token':token,'claimed_at':event['at'],'charged_seconds':delta['seconds'],
                    'initial_reserved_seconds':delta['seconds'],'closed_at':None,'finish_operation':None}
            elif before_lease and delta['seconds']:
                attempts[before_lease['token']]['charged_seconds']+=delta['seconds']
            if before_lease and event['operation'] in ['diagnostic_finish','fail','evaluation_finish']:
                a=attempts[before_lease['token']]; a['closed_at']=event['at']; a['finish_operation']=event['operation']
                a['owned_wall_seconds']=(datetime.fromisoformat(event['at'])-datetime.fromisoformat(a['claimed_at'])).total_seconds()
            events.append({'sequence':seq,'sha256':digest,'at':event['at'],'operation':event['operation'],'used_delta':delta})
        assert previous==prior['sha256'] and reconstructed==prior['state']
        assert abs(sum(a['charged_seconds'] for a in attempts.values())-prior['state']['used']['seconds'])<1e-6
        count.update(events=len(raw),attempts=len(attempts))
    final=prior['state']; stage_rows=defaultdict(lambda:{'plans':0,'attempts':0,'settled_completed_seconds':0.,'retained_failed_reservations_seconds':0.,'owned_wall_seconds':0.,'explicit_worktree_plans':0})
    for tid,t in final['trials'].items():
        stage=t.get('stage',final.get('work_annotations',{}).get(tid,{}).get('stage','unknown'))
        stage_rows[stage]['plans']+=1
        anchored=str(t.get('diagnostic_code_ref',{}).get('path','')).replace('\\','/').lower().startswith(str(ROOT).replace('\\','/').lower()+'/')
        stage_rows[stage]['explicit_worktree_plans']+=int(anchored)
        for a in attempts.values():
            if a['trial']!=tid: continue
            a.update(stage=stage,explicit_driver_in_worktree=anchored,parent_status=t['status'])
            row=stage_rows[stage]; row['attempts']+=1
            bucket='settled_completed_seconds' if a['finish_operation']=='diagnostic_finish' else 'retained_failed_reservations_seconds'
            row[bucket]+=a['charged_seconds']; row['owned_wall_seconds']+=a.get('owned_wall_seconds',0.)
    phases=[]; engine=[]
    for folder in ['aer-historical-cohorts-v1','aer-historical-cohorts-recovery-v1']:
        path=ROOT/'artifacts'/folder/'timing.jsonl'
        phases += [{**json.loads(line),'run_folder':folder} for line in path.read_text(encoding='utf-8').splitlines()]
        path=ROOT/'artifacts'/folder/'run/events.jsonl'
        engine += [{**json.loads(line),'run_folder':folder} for line in path.read_text(encoding='utf-8').splitlines()]
    grouped=defaultdict(lambda:{'calls':0,'failed_calls':0,'seconds':0.,'cache_hits':0})
    for r in phases:
        a=grouped[r['stage']]; a['calls']+=1; a['failed_calls']+=r['status']=='failed'; a['seconds']+=r['seconds']; a['cache_hits']+=bool(r.get('cached'))
    engine_summary=defaultdict(lambda:{'calls':0,'seconds':0.})
    for r in engine:
        if r['phase']!='completed': continue
        e=engine_summary[r['stage']]; e['calls']+=1; e['seconds']+=r['elapsed_seconds']
    release=read_json(ROOT/'reports/aer-historical-cohorts-v1/release.json')
    benchmark=read_json(ROOT/'artifacts/aer-historical-cohorts-installed-benchmark-v1/result.json')
    result={'generated_at':datetime.now(timezone.utc).isoformat(),'prior_ledger_sha256':prior['sha256'],
        'prior_used':final['used'],'reconstructed_prior_stage_usage':dict(stage_rows),'attempts':list(attempts.values()),
        'event_proofs':events,'prior_first_claim':min(a['claimed_at'] for a in attempts.values()),
        'prior_last_close':max(a['closed_at'] for a in attempts.values() if a['closed_at']),
        'current_phase_summary':dict(grouped),'current_engine_summary':dict(engine_summary),'current_phase_events':phases,
        'archive_seconds':release['archive_and_publish_seconds'],'archive_bundles':release['bundles'],
        'installed_optimization':benchmark,'known_current_framework_development_parents':22,'inherited_A196_parents':3,'new_A197_A215_parents':19,
        'limitations':['Old trial settlement seconds are accounting observations with varying scope, not uniform CPU or end-to-end timers.',
            'Failed attempts retain reserved charges; recovered separately, not claimed actual runtime.',
            'Owned claim-to-close wall time includes agent work and waiting; unclaimed intervals cannot be split into thinking/network/idle from existing records.',
            'Current detailed phase recording begins at first input-freeze attempt; earlier planning and script drafting have no exact task-start timer.',
            'Nested account engine events are included in account phase time; do not sum both.']}
    write_json(OUT/'efficiency.json',result)
    pd.DataFrame(result['attempts']).to_csv(OUT/'historical-attempts.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame(phases).to_csv(OUT/'current-phases.csv',index=False,encoding='utf-8-sig')
    print(json.dumps({'stages':dict(stage_rows),'current_phases':dict(grouped),'engine':dict(engine_summary),
                     'archive_seconds':result['archive_seconds'],'first':result['prior_first_claim'],'last':result['prior_last_close']},ensure_ascii=False),flush=True)

if __name__=='__main__': main()

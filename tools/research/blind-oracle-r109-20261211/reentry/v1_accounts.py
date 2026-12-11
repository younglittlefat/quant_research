"""Admit all frozen C2 V1 definitions before execution; reuse exact prior control cells."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import time

import pandas as pd

from prepare_targets import (ROOT, OUT, REPORT, checked, encoded, bytes_ref, dense,
                             HELPER, D3, E4)
from replace_duplicate import ACTIVE
from ops.backtest_service.admit_research_orders import archive_order_inputs, publish_spec, reference, store_for
from ops.backtest_service.formed_research_orders import check_etf_targets
from ops.backtest_service.service_client import ServiceClient
from ops.blind_oracle.etf_orders import EngineeringInputs
from quant_research_backtest_service.admission import archive_approved_bytes, publish_once
from quant_research_backtest_service.daily import daily_release

V1=OUT/'v1'
TASK='r109-c2-reentry-20261211'
BUILD='3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039'
SCENARIOS=('normal','cost','delay')


def load(path):
    return json.loads(path.read_bytes())


def archive(store,path,value):
    raw=encoded(value)
    publish_once(path,raw)
    ref=archive_approved_bytes(store,raw)
    assert checked(store,ref)==raw
    return ref


def source_cell(receipt,account):
    return dict(run_id=receipt['run_id'],artifact_sha256=receipt['artifact']['sha256'],
                **{k:account[k] for k in ('role','scenario','cohort','computation_id')})


def prepare(client,store):
    started=datetime.now(timezone.utc).isoformat(); start=time.perf_counter()
    # A resumed task uses its latest immutable matrix, including linked corrections.
    for name in ('v1-complete-matrix-ref.json','v1-corrected-matrix-ref.json','v1-matrix-ref.json'):
        if (REPORT/name).exists():
            ref=load(REPORT/name); existing=json.loads(checked(store,ref))
            assert existing['task_id']==TASK
            print(json.dumps({'resumed_matrix_ref':ref,'task_id':TASK,'new_registrations':0}),flush=True)
            return
    approved=load(REPORT/'r06-close-only-ref.json')
    close=json.loads(checked(store,approved)); assert close['ready_for_root_review']
    targets=json.loads(checked(store,close['target_ref']))
    assert targets['active_variants']==list(ACTIVE)
    binary=client.release/'qr-backtest.exe'
    assert reference(binary)['sha256']==client.settings['build_sha256']==BUILD
    days,codes=targets['days'],targets['codes']
    assert len(days)==1699 and (days[0],days[-1])==('2018-01-02','2024-12-31')
    receipts,templates,reused={}, {}, []
    for label in ('D3','E4'):
        run,artifact=targets['source_evidence'][label]['receipt'].split('/')
        job=client.status(run)
        r=client.verify(run,job['trial_id'],job['definition_sha256'],tables=True,include_plan=True)
        assert r['artifact']['sha256']==artifact
        admission=json.loads(checked(store,r['verified_plan']['execution']['admission_ref']))
        assert admission['market_ref']==targets['source_evidence']['D3']['market_ref']
        formation,frames=HELPER.read_frozen_targets(store,admission)
        for role,stream in [('candidate',label),('base','base')]:
            if stream=='base' and label!='D3': continue
            pd.testing.assert_frame_equal(dense(targets['grids'][stream],frames[role].index,frames[role].columns),frames[role],check_exact=True,check_dtype=False,check_names=False)
            for cell in [x for x in r['accounts'] if x['role']==role]:
                src=source_cell(r,cell)
                reused.append(dict(stream=stream,scenario=cell['scenario'],origin='R108',source=src))
        if label=='D3':
            for binding in admission['accounts']:
                if binding['role']=='candidate':
                    templates[binding['scenario']]=json.loads(checked(store,binding['input_ref']))
        receipts[label]=archive(store,V1/(label+'-original-receipt.json'),r)
    for sc,template in templates.items():
        ac=template['account']
        assert ac['sessions']==days and ac['codes']==codes and ac['initial_cash']==50000
        assert ac['execution_lag']==(2 if sc=='delay' else 1)
        assert ac['cost_bps']==(10 if sc=='cost' else 5)
    definitions={d['candidate_id']:d for d in targets['definitions']}
    # Registration of every candidate completes before this command submits any job.
    prepared=[]
    for stream in (*ACTIVE,'base'):
        folder=V1/stream; folder.mkdir(parents=True,exist_ok=True)
        inputs=EngineeringInputs(folder)
        # AER's existing evaluator requires a mechanical candidate role even for
        # a stand-alone Base stress support plan. Economic stream remains 'base'.
        role='candidate'
        grid=targets['grids'][stream]
        frame=dense(grid,pd.to_datetime(days),codes).rename_axis('formation_date')
        ready=pd.DataFrame({'risk_ready':frame.index.strftime('%Y-%m-%d').isin(grid)},index=frame.index)
        members,roles={}, {role:{}}
        for label,table in [('frozen_targets',frame),('formation_receipt',ready)]:
            name=f'{role}-{label}.parquet'; path=folder/name
            if path.exists(): pd.testing.assert_frame_equal(pd.read_parquet(path),table.reset_index(),check_exact=True)
            else: table.reset_index().to_parquet(path,index=False)
            ref=inputs.pin(path); members[name]=ref; roles[role][label]={'file':name,'ref':ref}
        bindings,rows=[],[]
        for sc in SCENARIOS:
            payload=deepcopy(templates[sc]); ac=payload['account']
            ac.update(item_id=role,targets=frame.to_numpy().tolist(),target_event_dates=sorted(grid))
            check_etf_targets(ac,frame,event_days=sorted(grid))
            # Every non-target account byte is the original scenario template.
            for k,v in templates[sc]['account'].items():
                if k not in ('targets','target_event_dates','item_id'): assert ac[k]==v,k
            input_ref=inputs.save(role+'-'+sc,payload)
            order=json.loads(subprocess.check_output([str(binary),'form-target-orders',str(inputs.resolve(input_ref)),input_ref['sha256']]))
            orders_ref=inputs.save(role+'-'+sc+'-orders',order)
            axes=dict(role=role,cohort='blind_vault',scenario=sc)
            bindings.append(dict(**axes,account_rule='etf_formed_cash_v1',input_ref=input_ref,orders_ref=orders_ref))
            rows.append(dict(**axes,input_sha256=input_ref['sha256'],orders_ref=orders_ref))
        strategy_ref=inputs.save('strategy',dict(schema='qr-r109-c2-v1-strategy-v1',stream=stream,
            target_ref=close['target_ref'],definition=definitions.get(stream),grids={role:grid},
            source_receipts=targets['source_evidence'],exposure='contaminated_retest'))
        proof=inputs.save('formation',dict(schema='qr-order-aer-formation-v1',roles=roles,members=members,
            order_formation_build=BUILD,source_check={'active_targets_ref':close['target_ref'],'exact_parent_targets':True}))
        trial='r109-c2-'+stream.lower()+'-v1'
        admission=dict(schema='qr-research-order-admission-v2',trial_id=trial,task_id=TASK,
            lane='adaptive_etf_rotation',principal='research',build_sha256=BUILD,
            strategy_ref=strategy_ref,market_ref=targets['source_evidence']['D3']['market_ref'],
            formation_ref=proof,accounts=bindings,formation_contract='aer_reconstruction',
            clock={'information_cutoff':days[-1],'execution_phase':'open','timezone':'Asia/Shanghai'})
        # Concrete AER failure preflight: audit needs candidate formation and
        # sealing needs normal to contextualize both pressure accounts.
        assert set(roles)=={'candidate'} and {b['scenario'] for b in bindings}==set(SCENARIOS)
        archive_order_inputs(store,{p:h for h,p in inputs.paths.items()},io_workers=4)
        spec=publish_spec(client.release,folder,admission,rows)
        plan_path=folder/'plan.json'
        plan=load(plan_path) if plan_path.exists() else client.prepare_orders(spec)
        archive(store,plan_path,plan)
        prepared.append(dict(stream=stream,plan=plan,accounts=bindings,spec_path=str(spec)))
        print('registered '+stream,flush=True)
    matrix=dict(schema='qr-r109-c2-v1-matrix-v1',task_id=TASK,started_at=started,
        completed_at=datetime.now(timezone.utc).isoformat(),target_ref=close['target_ref'],
        new_plans=prepared,reused_cells=reused,original_receipts=receipts,
        distinct_cells=24,new_cells=18,reused_count=7,additional_duplicate_normal_support_cell=1,
        scenarios=list(SCENARIOS),window=[days[0],days[-1]],sessions=len(days),initial_cash_cny=50000,
        preparation_seconds=time.perf_counter()-start)
    ref=archive(store,V1/'matrix.json',matrix)
    (REPORT/'v1-matrix-ref.json').write_bytes(encoded(ref))
    print(json.dumps({'matrix_ref':ref,'prepared':len(prepared),'new_cells':18,'reused_cells':7}),flush=True)


def run(client,store,stream):
    matrix_path=REPORT/('v1-complete-matrix-ref.json' if (REPORT/'v1-complete-matrix-ref.json').exists()
                       else 'v1-corrected-matrix-ref.json' if (REPORT/'v1-corrected-matrix-ref.json').exists() else 'v1-matrix-ref.json')
    matrix=json.loads(checked(store,load(matrix_path)))
    assert {r['stream'] for r in matrix['new_plans']}==set(ACTIVE)|{'base'}
    item,=[r for r in matrix['new_plans'] if r['stream']==stream]
    folder=Path(item['spec_path']).parent; job_path=folder/'job.json'; start=time.perf_counter()
    if job_path.exists(): job=load(job_path)
    else:
        job=client.submit(item['plan'])
        archive(store,job_path,job)
    print('run '+stream+' '+job['run_id'],flush=True)
    client.poll_until_done(job['run_id'])
    p=item['plan']
    receipt=client.verify(job['run_id'],p['trial_id'],p['definition_sha256'],tables=True,include_plan=True)
    assert receipt['verified_accounts']==len(item['accounts']) and receipt['formation_authenticated']
    ref=archive(store,folder/'receipt.json',receipt)
    timing=dict(stream=stream,wall_seconds=time.perf_counter()-start,job=client.status(job['run_id']))
    archive(store,folder/'timing.json',timing)
    print(json.dumps({'stream':stream,'run_id':job['run_id'],'receipt_ref':ref,'artifact':receipt['artifact'],
                      'verified_accounts':receipt['verified_accounts']}),flush=True)


def repair_base(client,store):
    original_ref=load(REPORT/'v1-matrix-ref.json'); matrix=json.loads(checked(store,original_ref))
    old,=[p for p in matrix['new_plans'] if p['stream']=='base']
    failed=client.status(load(V1/'base/job.json')['run_id'])
    assert failed['state']=='verification_failed' and failed['failure']=='invalid_cash_orders_contract'
    folder=V1/'base/role-correction'; folder.mkdir(parents=True,exist_ok=True)
    inputs=EngineeringInputs(folder)
    targets=json.loads(checked(store,matrix['target_ref'])); grid=targets['grids']['base']
    frame=dense(grid,pd.to_datetime(targets['days']),targets['codes']).rename_axis('formation_date')
    ready=pd.DataFrame({'risk_ready':frame.index.strftime('%Y-%m-%d').isin(grid)},index=frame.index)
    members,roles={}, {'candidate':{}}
    for name,table in [('frozen_targets',frame),('formation_receipt',ready)]:
        filename='candidate-'+name+'.parquet'; path=folder/filename
        table.reset_index().to_parquet(path,index=False)
        ref=inputs.pin(path); members[filename]=ref; roles['candidate'][name]={'file':filename,'ref':ref}
    bindings,rows=[],[]
    for cell in old['accounts']:
        # Preserve actual input/order bytes; only binding/proof role is corrected.
        axes=dict(role='candidate',cohort=cell['cohort'],scenario=cell['scenario'])
        bindings.append(dict(cell,role='candidate'))
        rows.append(dict(**axes,input_sha256=cell['input_ref']['sha256'],orders_ref=cell['orders_ref']))
    strategy=inputs.save('strategy',dict(schema='qr-r109-c2-v1-strategy-v1',stream='base',
        target_ref=matrix['target_ref'],grids={'candidate':grid},original_failed_run=failed['run_id'],
        correction='binding role and formation filename only; account input and order refs exact'))
    proof=inputs.save('formation',dict(schema='qr-order-aer-formation-v1',roles=roles,members=members,
        order_formation_build=BUILD,source_check={'active_targets_ref':matrix['target_ref'],'exact_parent_targets':True}))
    admission=dict(schema='qr-research-order-admission-v2',trial_id=old['plan']['trial_id'],task_id=TASK,
        lane='adaptive_etf_rotation',principal='research',build_sha256=BUILD,strategy_ref=strategy,
        market_ref=targets['source_evidence']['D3']['market_ref'],formation_ref=proof,accounts=bindings,
        formation_contract='aer_reconstruction',clock={'information_cutoff':targets['days'][-1],'execution_phase':'open','timezone':'Asia/Shanghai'})
    archive_order_inputs(store,{p:h for h,p in inputs.paths.items()},io_workers=4)
    spec=publish_spec(client.release,folder,admission,rows); plan=client.prepare_orders(spec)
    archive(store,folder/'plan.json',plan)
    corrected=dict(stream='base',plan=plan,accounts=bindings,spec_path=str(spec))
    matrix['new_plans']=[corrected if p['stream']=='base' else p for p in matrix['new_plans']]
    matrix.update(original_matrix_ref=original_ref,failed_support_run=failed,
        correction='AER evaluator requires candidate-formation_receipt; source input and orders unchanged, same task/trial, revised plan')
    ref=archive(store,V1/'matrix-corrected.json',matrix)
    (REPORT/'v1-corrected-matrix-ref.json').write_bytes(encoded(ref))
    print(json.dumps({'corrected_matrix_ref':ref,'same_task':TASK,'same_trial':plan['trial_id'],'original_failed_run':failed['run_id']}),flush=True)


def complete_base(client,store):
    previous_ref=load(REPORT/'v1-corrected-matrix-ref.json'); matrix=json.loads(checked(store,previous_ref))
    old,=[p for p in matrix['new_plans'] if p['stream']=='base']
    old_folder=Path(old['spec_path']).parent
    failed=client.status(load(old_folder/'job.json')['run_id'])
    assert failed['state']=='seal_failed' and failed['failure']=='invalid_stress_reference'
    src=load(V1/'D3-original-receipt.json')
    original,=[b for b in src['verified_plan']['execution']['accounts'] if b['role']=='base' and b['scenario']=='normal']
    normal=dict(original,role='candidate')
    admission=load(client.release/'order-admissions'/(load(Path(old['spec_path']))['admission_sha256']+'.json'))
    admission['accounts']=[normal,*admission['accounts']]
    # Reject the concrete invalid forms encountered above before registering.
    assert {b['role'] for b in admission['accounts']}=={'candidate'}
    assert {b['scenario'] for b in admission['accounts']}==set(SCENARIOS)
    folder=V1/'base/complete-scenarios'; folder.mkdir(parents=True,exist_ok=True)
    rows=[{k:b[k] for k in ('role','cohort','scenario','orders_ref')}|{'input_sha256':b['input_ref']['sha256']} for b in admission['accounts']]
    spec=publish_spec(client.release,folder,admission,rows); plan=client.prepare_orders(spec)
    archive(store,folder/'plan.json',plan)
    corrected=dict(stream='base',plan=plan,accounts=admission['accounts'],spec_path=str(spec))
    matrix['new_plans']=[corrected if p['stream']=='base' else p for p in matrix['new_plans']]
    matrix.update(previous_matrix_ref=previous_ref,failed_stress_run=failed,
        correction='Original Base normal input/orders added for native AER stress scope; cost/delay refs unchanged',
        new_cells=18,additional_duplicate_normal_support_cell=1)
    ref=archive(store,V1/'matrix-complete.json',matrix)
    (REPORT/'v1-complete-matrix-ref.json').write_bytes(encoded(ref))
    print(json.dumps({'complete_matrix_ref':ref,'same_task':TASK,'same_trial':plan['trial_id'],'failed_stress_run':failed['run_id']}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','run','repair-base','complete-base'])
    parser.add_argument('--stream',choices=[*ACTIVE,'base'])
    args=parser.parse_args(); V1.mkdir(parents=True,exist_ok=True)
    with ServiceClient(daily_release()) as client:
        store=store_for(client.settings)
        if args.action=='prepare': prepare(client,store)
        elif args.action=='repair-base': repair_base(client,store)
        elif args.action=='complete-base': complete_base(client,store)
        else: run(client,store,args.stream)

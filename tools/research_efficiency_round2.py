"""Operational wrapper; the common frozen comparison driver stays byte-identical."""
from pathlib import Path
from types import SimpleNamespace
import argparse
import json
import uuid
import os
import subprocess
from contextlib import contextmanager

import research_efficiency_baseline as baseline
from quant_research.adapters.storage import ResearchTiming, read_json, write_json
from quant_research.adapters.central import CentralStore
from quant_research.continuity.contracts import require
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.session import reference, validate_representative, load_session, session_scope, record_validation
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.lanes.aer_target_checks import activity, verify_activity


def check_legacy_event_contract(root):
    """Exercise the exact legacy filename with a real child, before any account."""
    root=Path(root)/('log-contract-'+uuid.uuid4().hex)
    env=dict(os.environ); env.pop('QR_RESEARCH_CONTEXT',None)
    code='from pathlib import Path; import sys; from quant_research.adapters.storage import RunStore; RunStore(Path(sys.argv[1])).event("completed",stage="account_replay_and_audit",fixture=True)'
    subprocess.run([baseline.sys.executable,'-B','-c',code,str(root)],env=env,check=True)
    path=root/'events.jsonl'
    rows=[json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    require(len(rows)==1 and rows[0]['phase']=='completed' and rows[0]['stage']=='account_replay_and_audit',
            'legacy event contract failed before account work')
    return {'status':'passed','wrapper':reference(__file__),'event_ref':reference(path),'economic_accounts':0}


def register_legacy_logs(args, task, session_path):
    """Read-only root mapping for a frozen worker that predates task contexts."""
    from quant_research.adapters.storage import register_timing_log
    context={'run_id':task['run_id'],'root_run_id':task['run_id'],'lane':task['lane'],'session_path':str(session_path)}
    owner=SimpleNamespace()
    destination=Path(session_path).parent/'legacy-log-projections'; destination.mkdir(exist_ok=True)
    for path in sorted(args.attempt_root.rglob('*.jsonl')):
        lines=path.read_text(encoding='utf-8').splitlines()
        rows=[json.loads(line) for line in lines if line.strip()]
        if not rows or all(row.get('root_run_id')==task['run_id'] for row in rows): continue
        # Different original run ids remain explicit children; rows with no id
        # belong to this known worker file, never guessed from a naming suffix.
        for row in rows:
            row.update(root_run_id=task['run_id'],root_lane=task['lane'])
            row.setdefault('run_id','legacy-file:'+str(path.resolve()))
            row.setdefault('lane',task['lane'])
        from quant_research.core.experiment import canonical_hash
        projected=destination/(canonical_hash(str(path.resolve()))+'.jsonl')
        projected.write_text(''.join(json.dumps(row,ensure_ascii=False)+'\n' for row in rows),encoding='utf-8')
        write_json(projected.with_suffix('.source.json'),{'source':reference(path),'projection':reference(projected),'method':'explicit invocation-to-root mapping; original unchanged'})
        register_timing_log(owner,projected,context)


@contextmanager
def legacy_worker_environment():
    """Legacy roots are separate per process; retain their events.jsonl contract."""
    original=baseline.run_child
    def run_child(args,mode,timer):
        previous=os.environ.pop('QR_RESEARCH_CONTEXT',None)
        try: return original(args,mode,timer)
        finally:
            if previous is not None: os.environ['QR_RESEARCH_CONTEXT']=previous
    baseline.run_child=run_child
    try: yield
    finally: baseline.run_child=original


def inputs(workspace):
    root = Path(workspace).resolve()
    return root/'artifacts/research-efficiency-protocol-v1/protocol.json', root/'artifacts/aer-historical-cohorts-preparation-v1', root/'artifacts'


def finish_existing_phases(args, timer):
    """Both account phases survived; verify them and execute only the missing tail."""
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.core.experiment import canonical_hash
    public=read_json(args.protocol)
    rows={}
    for mode in ('cold','warm'):
        phase=args.attempt_root/'evidence'/mode
        row=read_json(phase/'worker-summary.json')
        require(row['status'] in ('completed','completed_recovered') and row['runtime_sha256']==canonical_hash(runtime_identity()),
                'tail recovery requires completed phases under the unchanged src runtime')
        require(row['account_tasks']==row['unique_accounts']==public['workload']['account_tasks'], 'tail account count differs')
        events=[json.loads(line) for line in (phase/'run/events.jsonl').read_text(encoding='utf-8').splitlines()]
        replays=sum(e.get('phase')=='completed' and e.get('stage')=='account_replay_and_audit' for e in events)
        expected=public['workload']['account_tasks'] if mode=='cold' else 0
        require(replays==row['replay_events']==row['computed_accounts']==expected,'tail actual replay count differs')
        require(row['reused_accounts']==(0 if mode=='cold' else public['workload']['account_tasks']), 'tail reuse count differs')
        rows[mode]=row
    with timer.stage('report',reason='reuse completed cold/warm accounts after interrupted publication'):
        result=baseline.make_report(args.attempt_root,public)
    receipt=baseline.archive_and_publish(args,timer,public,result)
    summary={'schema':1,'run_id':args.run_id,'status':'completed_with_tail_recovery',
        'commit':baseline.git_commit(Path(__file__).resolve().parents[1]),'driver':reference(baseline.__file__),
        'protocol':reference(args.protocol),'archive':receipt['archive'],
        'operational_review':{'key':receipt['record_key'],'revision':receipt['revision']},
        **rows,'task_wall_seconds':None,'finished_at':baseline.utcnow(),
        'comparability':'Original failed cold and completed warm are retained; compare their complete phases only. No strict full-driver total.',
        'tail_timing':str(timer.path)}
    write_json(args.output_root/'summary.json',summary)
    return summary


def representative(workspace, output):
    protocol, source, artifacts = inputs(workspace)
    output = Path(output).resolve()
    attempt = uuid.uuid4().hex
    timer = ResearchTiming(output/('timing-'+attempt+'.jsonl'), run_id='r2-representative-'+attempt, lane='adaptive_etf_rotation')
    timer.start_task()
    patches = None
    status = 'failed'
    try:
        with timer.activate():
            public, prepared, patches = baseline.prepare_workload(protocol, source, artifacts, timer)
            spec, request, base, candidate = prepared[0]
            account = baseline.reference_rows(public, artifacts)[(spec['item'],'full','normal','information')]['account']
            receipt = activity(base['targets'], candidate['targets'])
            write_json(output/'target-check.json', receipt)
            checked = validate_delivery(lambda:candidate, root=output/'delivery',
                reference_root=artifacts/public['reference']['run_path'], reference_account=account,
                cost=account['identity']['cost'], delay=account['identity']['delay'], store=CentralStore(),
                bindings={'protocol':reference(protocol), 'driver':reference(baseline.__file__),
                          'economic_dependencies':candidate.get('_dependency_receipt'), 'item':spec['item'],
                          'scope':'existing historical diagnostic; no economic admission'})
            verify_activity(base['targets'],candidate['targets'],read_json(output/'target-check.json'))
            write_json(output/'validation-ref.json', {'ref':checked})
            status = 'completed'
            return checked
    finally:
        if patches:
            storage, actual, storage_snapshot, actual_snapshot = patches
            storage.Snapshot, actual.Snapshot = storage_snapshot, actual_snapshot
        timer.finish_task(status)


def benchmark(args):
    protocol, source, artifacts = inputs(args.workspace)
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=Path.cwd())
    task, session_path, _ = load_session(ledger)
    require(task['scope'] == 'historical_diagnostic', 'fixed comparison is a historical diagnostic task')
    validation = reference(args.validation)
    receipt = validate_representative(validation, Path.cwd())
    require(receipt['bindings']['protocol']['sha256'] == reference(protocol)['sha256'] and
            receipt['bindings']['driver']['sha256'] == reference(baseline.__file__)['sha256'],
            'validation protocol or driver differs')
    record_validation(ledger, validation)
    command = SimpleNamespace(run_id=args.run_id, protocol=protocol, input_root=source, artifact_root=artifacts,
        attempt_root=args.attempt_root.resolve(), output_root=args.output_root.resolve(), operational_key='cross_lane/'+args.run_id+'/fixed')
    with session_scope(ledger) as timer, timer.stage('fixed_comparison'):
        write_json(command.output_root/('wrapper-contract-'+uuid.uuid4().hex+'.json'),check_legacy_event_contract(command.output_root))
        try:
            with legacy_worker_environment():
                if args.action=='resume' and (command.attempt_root/'evidence/warm/worker-summary.json').exists():
                    finish_existing_phases(command,timer)
                else:
                    (baseline.run_resume if args.action=='resume' else baseline.run_orchestrator)(command)
            timer.event('evidence_available', evidence_kind='returns', evidence_refs=[reference(command.output_root/'summary.json')])
        finally:
            register_legacy_logs(command,task,session_path)
    return read_json(command.output_root/'summary.json')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    validate=sub.add_parser('validate'); validate.add_argument('--workspace',type=Path,required=True); validate.add_argument('--out',type=Path,required=True)
    for action in ('run','resume'):
        run=sub.add_parser(action); run.add_argument('--workspace',type=Path,required=True)
        for name in ('attempt-root','output-root','validation'): run.add_argument('--'+name,type=Path,required=True)
        run.add_argument('--run-id',required=True)
    args=parser.parse_args()
    result=representative(args.workspace,args.out) if args.action=='validate' else benchmark(args)
    print(json.dumps(result,ensure_ascii=False,indent=2))

"""Operational wrapper; the common frozen comparison driver stays byte-identical."""
from pathlib import Path
from types import SimpleNamespace
import argparse
import json
import uuid

import research_efficiency_baseline as baseline
from quant_research.adapters.storage import ResearchTiming, read_json, write_json
from quant_research.adapters.central import CentralStore
from quant_research.continuity.contracts import require
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.session import reference, validate_representative, load_session, session_scope, record_validation
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.lanes.aer_target_checks import activity, verify_activity


def inputs(workspace):
    root = Path(workspace).resolve()
    return root/'artifacts/research-efficiency-protocol-v1/protocol.json', root/'artifacts/aer-historical-cohorts-preparation-v1', root/'artifacts'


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
    task, _, _ = load_session(ledger)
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
        baseline.run_orchestrator(command)
        timer.event('evidence_available', evidence_kind='returns', evidence_refs=[reference(command.output_root/'summary.json')])
    return read_json(command.output_root/'summary.json')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    validate=sub.add_parser('validate'); validate.add_argument('--workspace',type=Path,required=True); validate.add_argument('--out',type=Path,required=True)
    run=sub.add_parser('run'); run.add_argument('--workspace',type=Path,required=True)
    for name in ('attempt-root','output-root','validation'): run.add_argument('--'+name,type=Path,required=True)
    run.add_argument('--run-id',required=True)
    args=parser.parse_args()
    result=representative(args.workspace,args.out) if args.action=='validate' else benchmark(args)
    print(json.dumps(result,ensure_ascii=False,indent=2))

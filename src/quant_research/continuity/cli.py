"""A compact command surface for an external research agent."""
from pathlib import Path

from .contracts import require
from .ledger import ResearchLedger
from ..adapters.storage import read_json, observe_machine_operation


def configure(sub):
    p = sub.add_parser('research', help='Persistent single-lane research decisions and fixed evaluation')
    p.add_argument('action', choices=['init','revise','direction','decide','converge','plan','claim','heartbeat',
        'finish','fail','abandon','reflect','expose','seal-data','recover','import-history','run','status','handoff','learn','preflight','resume-publish','source-preflight','run-sources','annotate-work',
        'task','continue','task-stage','task-review','task-validation','task-delivery','task-evidence','task-progress','task-period-plan','task-period-scope','task-definition-bindings','economic-review','target-check','closeout',
        'batch-base-stream','batch-market','batch-freeze','batch-validate','batch-run','batch-inspect','batch-collect','batch-review',
        'batch-review-template','batch-representative-template','batch-freeze-template','task-retire','lane-readmit'])
    target = p.add_mutually_exclusive_group(required=True)
    target.add_argument('--ledger', type=Path, help='SQLite engineering fixture only')
    target.add_argument('--lane', help='Shared MySQL research lane')
    p.add_argument('--workspace', type=Path, default=Path('.'))
    p.add_argument('--input', type=Path)
    p.add_argument('--goal')
    p.add_argument('--run-id')
    p.add_argument('--scope', choices=['research','historical_supplement','historical_diagnostic','engineering_fixture'], default='research')
    p.add_argument('--phase')
    p.add_argument('--span-id')
    p.add_argument('--status', default='completed')
    p.add_argument('--compact', action='store_true', help='One-page handoff; full state remains authoritative')
    p.add_argument('--clock', action='store_true', help='Include elapsed workflow and machine time in task-progress')


@observe_machine_operation('batch_input_validation')
def _check_batch_input(ledger, *, validate, action, data, run_id=None, plan_ref=None):
    validate(action, data, ledger.workspace)


def dispatch(args):
    from . import session
    if args.action not in ('handoff', 'status'):
        session.verify_workspace_runtime(args.workspace)
        from ..adapters import placement
        placement.apply()  # EP-1: every research action computes on performance cores
    if args.lane:
        from .central_ledger import MySQLResearchLedger
        ledger = MySQLResearchLedger(args.lane, workspace=args.workspace)
    else:
        import os
        os.environ['QR_STORAGE_BACKEND'] = 'offline'
        ledger = ResearchLedger(args.ledger, workspace=args.workspace)
    if args.action == 'handoff': return ledger.handoff(compact=args.compact)
    if args.action in ['status', 'preflight']: return getattr(ledger,args.action)()
    if args.action == 'task-progress': return session.task_progress(ledger, clock=getattr(args, 'clock', False))
    if args.action in ('task', 'continue'):
        return session.prepare_session(ledger, goal=args.goal, run_id=args.run_id,
                                       scope=args.scope, resume=args.action == 'continue',
                                       **(read_json(args.input) if args.input else {}))
    if args.action == 'task-stage':
        return session.stage_session(ledger, phase=args.phase, span_id=args.span_id, status=args.status)
    require(args.input is not None, 'this action requires --input JSON')
    data = read_json(args.input)
    if args.action == 'lane-readmit':
        from . import lane_readmission
        return lane_readmission.dispatch(ledger, **data)
    if args.action.startswith('batch-'):
        from quant_research_signal_runtime import batch_inputs
        # Reject known input mistakes before data loading, accounts or central writes.
        identifiers = data if isinstance(data, dict) else {}
        _check_batch_input(ledger, validate=batch_inputs.require_valid, action=args.action, data=data,
                           run_id=identifiers.get('run_id'),
                           plan_ref=identifiers.get('plan_ref'))
        return batch_inputs.operations()[args.action](ledger, **data)
    if args.action == 'target-check':
        import pandas as pd
        from .contracts import verify_ref
        from ..lanes.aer_target_checks import activity, verify_activity
        require(ledger.status()['state']['lane'] == 'adaptive_etf_rotation', 'AER target receipt belongs to its lane')
        base = pd.read_parquet(verify_ref(data['base'], ledger.workspace))
        target = pd.read_parquet(verify_ref(data['target'], ledger.workspace))
        result = verify_activity(base, target, data['expected']) if 'expected' in data else activity(base, target)
        return result
    actions = {'task-period-plan':session.record_period_plan, 'task-period-scope':session.record_period_scope,
               'task-definition-bindings':session.record_definition_bindings,
               'task-review': session.record_review, 'task-validation': session.record_validation,
               'task-delivery': session.record_delivery, 'task-evidence': session.record_evidence,
               'closeout': session.close_session, 'economic-review': session.economic_review}
    if args.action == 'task-retire':
        from .task_retirement import retire_session
        return retire_session(ledger, **data)
    if args.action in actions: return actions[args.action](ledger, **data)
    state = ledger.status()['state'] if args.action != 'init' else None
    if state and args.action in ('direction', 'plan', 'claim') and ledger.mandate(state)['purpose'] == 'research':
        from ..adapters.order_timing import task_timer, stage
        pointer = session._pointer(ledger, state['lane'])
        try:
            current = read_json(pointer)['run_id']
        except (OSError, ValueError, KeyError):
            current = None
        with stage(task_timer(current, state['lane'], workspace=ledger.workspace), 'research_plan'):
            return dispatch_data(args, ledger, data)
    if state and ledger.mandate(state)['purpose'] == 'research' and args.action in ('run','run-sources','source-preflight','resume-publish','finish'):
        with session.session_scope(ledger):
            return dispatch_data(args, ledger, data)
    return dispatch_data(args, ledger, data)


def dispatch_data(args, ledger, data):
    if args.action == 'resume-publish':
        from .publication import resume_publication
        return resume_publication(ledger, **data)
    if args.action == 'run-sources':
        from .source_work import run_source_check
        return run_source_check(ledger, **data)
    if args.action == 'finish':
        from .publication import diagnostic_finish
        state=ledger.status()['state']; trial=ledger._owned(state,data['token'])
        root=ledger.path.parent/'runs'/trial['trial_id']/data['token']
        result=diagnostic_finish(ledger,root=root,**data)
        return {k:v for k,v in result.items() if k!='state'}
    if args.action == 'source-preflight':
        from .execution import provider_call
        ledger.preflight()
        result = provider_call(data['provider'], data['request'], ledger.workspace)
        require('source_preflight' in result, 'provider lacks source preflight receipt')
        return result['source_preflight']
    if args.action == 'init': result = ledger.create(data)
    elif args.action in ['revise','direction','decide','converge','plan','abandon','reflect','expose','seal-data','recover','import-history','annotate-work']:
        result = getattr(ledger,args.action.replace('-','_'))(data)
    elif args.action in ['claim','heartbeat','finish','fail']:
        result = getattr(ledger,args.action)(**data)
    elif args.action == 'run':
        from . import order_service
        if order_service.uses_orders(ledger):
            require(set(data) == {'trial_id', 'definition_sha256', 'idempotency_key'},
                    'Use the admitted Rust order trial_id, definition_sha256 and idempotency_key')
            return order_service.submit(ledger, **data)
        from .execution import run_trial
        return run_trial(ledger, **data)
    elif args.action == 'learn':
        from .learning import sync_learning
        return sync_learning(ledger, data['trial_id'])
    if 'state' not in result: return result
    return {k:v for k,v in result.items() if k != 'state'}

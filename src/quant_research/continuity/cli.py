"""A compact command surface for an external research agent."""
from pathlib import Path

from .contracts import require
from .ledger import ResearchLedger
from ..adapters.storage import read_json


def configure(sub):
    p = sub.add_parser('research', help='Persistent single-lane research decisions and fixed evaluation')
    p.add_argument('action', choices=['init','revise','direction','decide','converge','plan','claim','heartbeat',
        'finish','fail','abandon','reflect','expose','seal-data','recover','import-history','run','status','handoff','learn','preflight','resume-publish','source-preflight','run-sources','annotate-work'])
    target = p.add_mutually_exclusive_group(required=True)
    target.add_argument('--ledger', type=Path, help='SQLite engineering fixture only')
    target.add_argument('--lane', help='Shared MySQL research lane')
    p.add_argument('--workspace', type=Path, default=Path('.'))
    p.add_argument('--input', type=Path)
    p.add_argument('--compact', action='store_true', help='One-page handoff; full state remains authoritative')


def dispatch(args):
    if args.lane:
        from .central_ledger import MySQLResearchLedger
        ledger = MySQLResearchLedger(args.lane, workspace=args.workspace)
    else:
        import os
        os.environ['QR_STORAGE_BACKEND'] = 'offline'
        ledger = ResearchLedger(args.ledger, workspace=args.workspace)
    if args.action == 'handoff': return ledger.handoff(compact=args.compact)
    if args.action in ['status', 'preflight']: return getattr(ledger,args.action)()
    require(args.input is not None, 'this action requires --input JSON')
    data = read_json(args.input)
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
        from .execution import run_trial
        return run_trial(ledger, **data)
    elif args.action == 'learn':
        from .learning import sync_learning
        return sync_learning(ledger, data['trial_id'])
    if 'state' not in result: return result
    return {k:v for k,v in result.items() if k != 'state'}

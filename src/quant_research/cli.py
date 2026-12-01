import argparse
from pathlib import Path
import json
import sys
import uuid


def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    if sys.argv[1:3] == ['cells', 'clock']:
        from .continuity.cell_clock import configure as configure_clock, dispatch as dispatch_clock
        clock_parser = argparse.ArgumentParser(description='Append a NAS cell timing observation')
        configure_clock(clock_parser)
        print(json.dumps(dispatch_clock(clock_parser.parse_args(sys.argv[3:])), ensure_ascii=False))
        return
    from .adapters.storage import write_json,read_json
    from .lanes.adapters import REGISTRY,Context,designs_for
    from .runner import run_campaign
    p=argparse.ArgumentParser(description='Frozen, native-account quantitative research')
    p.add_argument('--offline',action='store_true',help='Explicit frozen projection; never a formal shared research authority')
    sub=p.add_subparsers(dest='command',required=True)
    from quant_research_backtest_service.cli import configure as configure_backtest
    configure_backtest(sub)
    from .continuity.cli import configure
    configure(sub)
    from .adapters.storage_cli import configure as configure_storage
    configure_storage(sub)
    cells = sub.add_parser('cells', help='Run frozen legacy stages; no implicit financial authority')
    cell_actions = cells.add_subparsers(dest='action', required=True)
    for action in ('preflight', 'run', 'resume'):
        command = cell_actions.add_parser(action)
        command.add_argument('--spec', type=Path, required=True, help='JSON containing strict path/sha256/bytes of the batch spec')
        command.add_argument('--out', type=Path)
    from .continuity.cell_clock import configure as configure_clock
    configure_clock(cell_actions.add_parser('clock', help='Append a NAS timing observation; no financial authority'))
    cell_spec_command = cell_actions.add_parser('spec', help='Freeze a model request through a pinned src stage')
    cell_spec_command.add_argument('--model', choices=['period_aer'], required=True)
    cell_spec_command.add_argument('--cell', required=True)
    cell_spec_command.add_argument('--spec', type=Path, required=True)
    cell_sign_command = cell_actions.add_parser('sign', help='Sign in the actual Root owner process; never launch beside a guarded owner')
    cell_sign_command.add_argument('--model', choices=['period_aer'], required=True)
    cell_sign_command.add_argument('--cell', required=True)
    cell_sign_command.add_argument('--stage', choices=['PUBLIC'], required=True)
    cell_sign_command.add_argument('--spec', type=Path, required=True)
    design=sub.add_parser('design');design.add_argument('--out',type=Path,required=True)
    run=sub.add_parser('run');run.add_argument('--lane',choices=['all',*REGISTRY],default='all');run.add_argument('--snapshots',type=Path,required=True);run.add_argument('--out',type=Path,required=True);run.add_argument('--limit',type=int)
    run.add_argument('--initial-cash',type=float,default=None,
        help='Explicit capital for a frozen historical contract; defaults: trend_following=100000, bank_fire_cashflow=1000000, other lanes=50000 CNY')
    run.add_argument('--reopening',type=Path,help='Item-keyed, evidence-hashed reopening contracts; no bypass flag')
    run.add_argument('--account-cache',type=Path,help='Explicit immutable shared cache; admission and readback remain mandatory')
    run.add_argument('--feasibility', type=Path, help='Item-keyed return-blind readiness cards checked before loading market data')
    run.add_argument('--task-id', help='Operational task identity; defaults to a new ID')
    timing = sub.add_parser('timing', help='Start or finish the whole research task, including work outside replay')
    timing.add_argument('action', choices=['start','finish'])
    timing.add_argument('--path', type=Path, required=True); timing.add_argument('--run-id', required=True)
    timing.add_argument('--lane', required=True); timing.add_argument('--status', default='completed')
    efficiency = sub.add_parser('efficiency', help='Generate per-lane timing views from existing logs')
    efficiency.add_argument('--logs', type=Path, nargs='+', required=True)
    efficiency.add_argument('--out', type=Path, required=True); efficiency.add_argument('--expected-seconds', type=float)
    feasibility = sub.add_parser('feasibility', help='Check a source/sample readiness judgement without computing returns')
    feasibility.add_argument('--input', type=Path, required=True); feasibility.add_argument('--out', type=Path, required=True)
    feasibility.add_argument('--workspace', type=Path, default=Path('.'))
    memory=sub.add_parser('memory',help='Search published mechanisms and failed layers across lanes')
    for option in ['query','mechanism','failure-layer','lane','formula-key','formula']:memory.add_argument('--'+option)
    memory.add_argument('--limit',type=int,default=10)
    learning=sub.add_parser('learning',help='Register, validate or inspect an append-only prediction journal')
    learning.add_argument('action',choices=['register','evaluate','status'])
    journal_target=learning.add_mutually_exclusive_group(required=True)
    journal_target.add_argument('--journal',type=Path,help='Offline historical JSONL only')
    journal_target.add_argument('--name',help='Shared journal identity, e.g. optimization-v1')
    learning.add_argument('--evidence-root',type=Path,default=Path('.'))
    learning.add_argument('--input',type=Path)
    args=p.parse_args()
    import os
    if args.offline: os.environ['QR_STORAGE_BACKEND']='offline'
    if args.command == 'backtest':
        from quant_research_backtest_service.cli import dispatch as dispatch_backtest
        from quant_research_backtest_service.protocol import ServiceError
        try:
            result = dispatch_backtest(args)
        except ServiceError as exc:
            p.exit(1, json.dumps({'error': exc.code, 'status': exc.status}) + '\n')
        if result is not None:
            print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == 'cells':
        if args.action == 'clock':
            from .continuity.cell_clock import dispatch as dispatch_clock
            print(json.dumps(dispatch_clock(args), ensure_ascii=False))
            return
        if args.action in ('spec', 'sign'):
            from .continuity.cell_spec import load_spec, pinned
            from .continuity.stage_context import StageContext
            config = load_spec(read_json(args.spec))
            if config['schema'] != 'research_cell_batch_v2' or len(config['cells']) != 1:
                p.error('one pinned src preparation cell required')
            cell = config['cells'][0]
            if cell['cell_id'] != args.cell or len(cell['stages']) != 1:
                p.error('one matching preparation stage required')
            stage = cell['stages'][0]
            expected_function = 'prepare_spec' if args.action == 'spec' else 'sign'
            if stage['function_ref']['module'] != 'quant_research.continuity.models.'+args.model or stage['function_ref']['function'] != expected_function:
                p.error('matching model preparation/signature function required')
            if args.action == 'sign' and stage['name'] != args.stage:
                p.error('signature stage differs from the frozen cell')
            context = StageContext(config, cell, stage)
            print(json.dumps(context.callable()(context, read_json(pinned(stage['request_ref']))), ensure_ascii=False))
            return
        from .continuity.cell_spec import load_spec
        from .continuity.cell_pipeline import run_cells
        reference = read_json(args.spec)
        if args.action == 'preflight':
            spec = load_spec(reference)
            print(json.dumps({'status': 'passed', 'cells': len(spec['cells']), 'financial_calls': 0}))
        else:
            if args.out is None: p.error('cells run/resume requires --out on NAS')
            print(json.dumps({'Root_owner_PID': os.getpid(), 'spec_reference': reference}), flush=True)
            print(json.dumps(run_cells(reference, args.out, resume=args.action == 'resume'), ensure_ascii=False))
    elif args.command == 'timing':
        from .adapters.storage import ResearchTiming
        timer = ResearchTiming(args.path, run_id=args.run_id, lane=args.lane)
        timer.start_task() if args.action == 'start' else timer.finish_task(args.status)
        print(json.dumps({'path': str(args.path), 'action': args.action}))
    elif args.command == 'efficiency':
        from .adapters.research_efficiency import summarize, export, efficiency_alerts
        summary = summarize(args.logs, lanes=REGISTRY)
        summary['alerts'] = efficiency_alerts(summary, expected_seconds=args.expected_seconds)
        print(export(summary, args.out))
    elif args.command == 'feasibility':
        from .adapters.admission import assess_feasibility
        result = assess_feasibility(read_json(args.input), workspace=args.workspace)
        write_json(args.out, result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command=='storage':
        from .adapters.storage_cli import dispatch
        print(json.dumps(dispatch(args),ensure_ascii=False,indent=2,default=str))
    elif args.command=='research':
        if args.offline and args.lane:p.error('shared lane cannot run offline')
        from .continuity.cli import dispatch
        print(json.dumps(dispatch(args),ensure_ascii=False,indent=2))
    elif args.command=='memory':
        from importlib.resources import files
        from .core.knowledge import search_memory
        from .adapters.central import published_memory
        bundled=published_memory()
        print(json.dumps({'source':'frozen_offline' if os.environ.get('QR_STORAGE_BACKEND')=='offline' else 'shared_mysql',
            'matches':search_memory(bundled,query=args.query or '',mechanism=args.mechanism,
            failure_layer=args.failure_layer,lane=args.lane,formula_key=args.formula_key,formula=args.formula,limit=args.limit)},ensure_ascii=False,indent=2))
    elif args.command=='learning':
        from .adapters.learning import LearningJournal
        if args.name:
            from .adapters.central_learning import CentralLearningJournal
            journal=CentralLearningJournal(args.name,evidence_root=args.evidence_root)
        else:
            if not args.offline and args.action!='status':p.error('local journal writes require --offline')
            journal=LearningJournal(args.journal,evidence_root=args.evidence_root)
        if args.action!='status' and args.input is None:p.error('register/evaluate require --input')
        result=journal.status() if args.action=='status' else journal.append(args.action,read_json(args.input))
        print(json.dumps(result,ensure_ascii=False,indent=2))
    elif args.command=='design':
        args.out.mkdir(parents=True,exist_ok=True)
        count=0
        for lane in REGISTRY:
            specs=designs_for(lane);count+=len(specs);write_json(args.out/(lane+'.json'),[e.to_dict() for e in specs])
            lines=[f'# {lane} / {specs[0].round_number}','', '每个编号计一个独立机制。控制、成本、延迟和提款情景不重复计数。','']
            for e in specs:
                lines += [f'## {e.item_id} · {e.mechanism}', '',e.hypothesis,'',f'- 公式：{e.formula}',f'- 证伪：{e.falsifier}',f'- 来源：{", ".join(e.sources)}',f'- 时点：{e.timing}',f'- 范围：{e.universe}',f'- 对照：{e.comparison}',f'- 历史差异：{e.historical_delta}',f'- 定义哈希：`{e.design_hash}`','']
            (args.out/(lane+'.md')).write_text('\n'.join(lines),encoding='utf-8')
        print(f'{count} research designs written')
    else:
        from .adapters.storage import ResearchTiming, Snapshot
        from .adapters.research_efficiency import summarize, export
        from .adapters.admission import assess_feasibility
        import re
        if args.lane != 'all' and getattr(REGISTRY[args.lane], 'engineering_entry', None):
            p.error('This lane is awaiting independent service admission. To replay its historical engineering '
                    'accounts use '+REGISTRY[args.lane].engineering_entry)
        task_id = args.task_id or uuid.uuid4().hex
        if not re.fullmatch(r'[A-Za-z0-9_-]+', task_id):
            p.error('task-id must contain only letters, digits, underscore or hyphen')
        clock_dir = args.out/'_timing'/task_id
        timer = ResearchTiming(clock_dir/'task.jsonl', run_id=task_id, lane='cross_lane')
        timer.start_task()
        status = 'failed'
        try:
            with timer.activate(), Snapshot.reuse_scope():
                cards = read_json(args.feasibility) if args.feasibility else None
                if cards is not None:
                    with timer.stage('feasibility'):
                        for value in cards.values():
                            if assess_feasibility(value)['decision'] != 'proceed_historical':
                                raise ValueError('Complete inputs required before market preparation')
                context=Context(args.snapshots,initial_cash=args.initial_cash)
                lanes=([name for name, adapter_type in REGISTRY.items()
                        if not getattr(adapter_type, 'engineering_entry', None)]
                       if args.lane=='all' else [args.lane])
                for lane in lanes:
                    from .continuity.central_ledger import MySQLResearchLedger
                    from .continuity.session import load_session, prepare_session, session_scope
                    ledger = MySQLResearchLedger(lane, workspace=Path.cwd())
                    load_session(ledger)  # Missing preparation gives the canonical recovery command.
                    lane_timer = ResearchTiming(clock_dir/(lane+'.jsonl'), run_id=task_id, lane=lane)
                    lane_timer.start_task()
                    lane_status = 'failed'
                    try:
                        with session_scope(ledger), lane_timer.activate():
                            with lane_timer.stage('input_prepare'):
                                adapter=REGISTRY[lane](lane,context)
                            lane_cards = {e.item_id:cards[e.item_id] for e in adapter.specs} if cards is not None else None
                            with lane_timer.stage('research_batch'):
                                run_campaign(adapter,args.out,limit=args.limit,
                                    reopening=read_json(args.reopening) if args.reopening else None,
                                    account_cache=args.account_cache, feasibility=lane_cards)
                            lane_status = 'completed' if args.limit is None or args.limit >= len(adapter.specs) else 'partial'
                    finally:
                        lane_timer.finish_task(lane_status)
                status = 'partial' if args.limit is not None and any(args.limit < len(designs_for(lane)) for lane in lanes) else 'completed'
        finally:
            timer.finish_task(status)
            paths = list(clock_dir.glob('*.jsonl')) + list(args.out.glob('*/events-*.jsonl'))
            export(summarize(paths, lanes=REGISTRY), clock_dir/'summary')


if __name__=='__main__':main()

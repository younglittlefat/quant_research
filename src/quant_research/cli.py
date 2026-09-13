import argparse
from pathlib import Path
import json
import sys
from .adapters.storage import write_json,read_json
from .lanes.adapters import REGISTRY,Context,designs_for
from .runner import run_campaign


def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser(description='Frozen, native-account quantitative research')
    p.add_argument('--offline',action='store_true',help='Explicit frozen projection; never a formal shared research authority')
    sub=p.add_subparsers(dest='command',required=True)
    from .continuity.cli import configure
    configure(sub)
    from .adapters.storage_cli import configure as configure_storage
    configure_storage(sub)
    design=sub.add_parser('design');design.add_argument('--out',type=Path,required=True)
    run=sub.add_parser('run');run.add_argument('--lane',choices=['all',*REGISTRY],default='all');run.add_argument('--snapshots',type=Path,required=True);run.add_argument('--out',type=Path,required=True);run.add_argument('--limit',type=int)
    run.add_argument('--initial-cash',type=float,default=None,
        help='Explicit capital for a frozen historical contract; default trend_following=100000 CNY, other lanes=50000 CNY')
    run.add_argument('--reopening',type=Path,help='Item-keyed, evidence-hashed reopening contracts; no bypass flag')
    run.add_argument('--account-cache',type=Path,help='Explicit immutable shared cache; admission and readback remain mandatory')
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
    if args.command=='storage':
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
        context=Context(args.snapshots,initial_cash=args.initial_cash)
        lanes=list(REGISTRY) if args.lane=='all' else [args.lane]
        for lane in lanes:
            print('Preparing',lane,flush=True)
            adapter=REGISTRY[lane](lane,context)
            run_campaign(adapter,args.out,limit=args.limit,reopening=read_json(args.reopening) if args.reopening else None,account_cache=args.account_cache)


if __name__=='__main__':main()

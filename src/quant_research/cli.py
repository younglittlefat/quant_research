import argparse
from pathlib import Path
import json
from .adapters.storage import write_json,read_json
from .lanes.adapters import REGISTRY,Context,designs_for
from .runner import run_campaign


def main():
    p=argparse.ArgumentParser(description='Frozen, native-account quantitative research')
    sub=p.add_subparsers(dest='command',required=True)
    design=sub.add_parser('design');design.add_argument('--out',type=Path,required=True)
    run=sub.add_parser('run');run.add_argument('--lane',choices=['all',*REGISTRY],default='all');run.add_argument('--snapshots',type=Path,required=True);run.add_argument('--out',type=Path,required=True);run.add_argument('--limit',type=int)
    run.add_argument('--initial-cash',type=float,default=50000.)
    run.add_argument('--reopening',type=Path,help='Item-keyed, evidence-hashed reopening contracts; no bypass flag')
    args=p.parse_args()
    if args.command=='design':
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
            run_campaign(adapter,args.out,limit=args.limit,reopening=read_json(args.reopening) if args.reopening else None)


if __name__=='__main__':main()

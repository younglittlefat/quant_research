"""Fresh native Base balances for one declared cohort, three execution variants."""
import argparse
from pathlib import Path

from trend_native_accounts import run
from trend_native_runtime import digest, read


def main(runtime_path, output, recovery):
    runtime = read(runtime_path)
    parent = read(runtime['parent_runtime_ref']['path'])
    assert digest(runtime['parent_runtime_ref']['path']) == runtime['parent_runtime_ref']['sha256']
    assert {k:v for k,v in runtime.items() if k not in ['dates','parent_runtime_ref']} == {k:v for k,v in parent.items() if k != 'dates'}
    assert runtime['dates'] == [d for d in parent['dates'] if runtime['dates'][0] <= d <= runtime['dates'][-1]]
    for name, expected in runtime['new_market_identity'].items():
        assert digest(Path(runtime['root'])/'new-market/etf'/name) == expected
    for variant, cost, delay in [('normal',1.,1),('cost',2.,1),('delay',1.,2)]:
        run(runtime_path, Path(output)/variant, recovery, 'new', cost, delay)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--runtime',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--recovery',type=Path,required=True)
    args=parser.parse_args();main(args.runtime,args.output,args.recovery)

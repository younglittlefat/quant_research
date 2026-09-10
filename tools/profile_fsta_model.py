"""Bounded execution profile and numerical comparison; not a new research item."""
import argparse
import cProfile
import pstats
import time
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import Snapshot,write_json
from quant_research.markets.weight_account import simulate_weight_target_portfolio

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--label',required=True);parser.add_argument('--compare')
    args=parser.parse_args()
    source=Snapshot(ROOT/'artifacts/snapshots-fsta-v4/fsta')
    prices=source.table('prices');days=sorted(prices.trade_date.unique())[:252]
    prices=prices[prices.trade_date.isin(days)]
    target=source.table('base_targets')[['formation_date','ts_code','target_weight']].copy()
    target.formation_date=pd.to_datetime(target.formation_date);target=target[target.formation_date<pd.Timestamp(days[-1])]
    out=ROOT/'artifacts/fsta-preparation/performance'/args.label;out.mkdir(parents=True,exist_ok=True)
    profile=cProfile.Profile();started=time.perf_counter();profile.enable()
    tables=simulate_weight_target_portfolio(prices,target,cost_bps=20,declared_aum=100_000_000.)
    profile.disable();elapsed=time.perf_counter()-started
    profile.dump_stats(str(out/'profile.bin'))
    for name,frame in zip(['daily_equity','holdings','trade_ledger'],tables):
        frame.to_parquet(out/(name+'.parquet'),index=False)
        if args.compare:
            prior=pd.read_parquet(out.parent/args.compare/(name+'.parquet'))
            pd.testing.assert_frame_equal(prior,frame,check_exact=True)
    write_json(out/'timing.json',{'seconds':elapsed,'sessions':len(days),'source_identity':source.identity,'compared_to':args.compare,'numeric_comparison':'exact_all_frames' if args.compare else None})
    pstats.Stats(profile).sort_stats('cumtime').print_stats(16)
    print(args.label,elapsed,flush=True)


if __name__=='__main__':main()

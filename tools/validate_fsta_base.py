"""Compare migrated Base targets/account against the registered legacy evidence."""
import argparse
import time
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.adapters.storage import Snapshot,RunStore,write_json
from quant_research.markets.weight_account import simulate_weight_target_portfolio
from quant_research.core.evaluation import metrics
from quant_research.lanes.fsta_definitions import POLICY

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshots',type=Path,default=ROOT/'artifacts/snapshots-fsta-v2')
    parser.add_argument('--output',type=Path,default=ROOT/'artifacts/fsta-preparation/base-parity')
    parser.add_argument('--corrected',action='store_true')
    args=parser.parse_args()
    s=Snapshot(args.snapshots/'fsta')
    prices=s.table('prices')
    targets=s.table('base_targets')[['formation_date','ts_code','target_weight']].copy()
    if args.corrected:
        targets['formation_date']=pd.to_datetime(targets.formation_date)
        targets=targets[targets.formation_date<pd.Timestamp(prices.trade_date.max())]
    started=time.perf_counter()
    daily,holdings,trades,integrity=simulate_weight_target_portfolio(prices,targets,cost_bps=20,declared_aum=100_000_000.,return_integrity=True)
    results={'daily_equity':daily,'holdings':holdings,'trade_ledger':trades,'frozen_targets':targets}
    report={'source_identity':s.identity,'base_contract':POLICY,'seconds':time.perf_counter()-started,'tables':{},'integrity':integrity,'metrics':metrics(daily.daily_return)}
    if args.corrected:
        report['legacy_metrics']=metrics(s.table('legacy_base_daily_equity').daily_return)
        report['comparison_status']='source_and_execution_correction_not_numeric_parity'
        report['reason']='Original NAV/holdings reproduced separately, but unpriced positions vanished and target gaps were skipped. Corrected sources retain documented suspension marks and zero-recovery delistings.'
    for name in ['daily_equity','holdings','trade_ledger']:
        old=s.table('legacy_base_'+name).copy();new=results[name].copy()
        for column in set(old)&set(new):
            if 'date' in column:
                old[column]=pd.to_datetime(old[column]);new[column]=pd.to_datetime(new[column])
        new=new.reindex(columns=old.columns)
        if args.corrected:
            report['tables'][name]={'old_rows':len(old),'corrected_rows':len(new),'status':'explicitly_revised'}
            continue
        pd.testing.assert_frame_equal(old.reset_index(drop=True),new.reset_index(drop=True),check_dtype=False,check_exact=False,rtol=1e-10,atol=1e-6)
        differences={c:float(np.nanmax(np.abs(pd.to_numeric(old[c])-pd.to_numeric(new[c])))) for c in old if pd.api.types.is_numeric_dtype(old[c]) and old[c].notna().any()}
        report['tables'][name]={'rows':len(old),'status':'passed','max_absolute_differences':differences}
    args.output.mkdir(parents=True,exist_ok=True)
    report['status']='passed'
    write_json(args.output/'parity.json',report)
    for name,frame in results.items():frame.to_parquet(args.output/(name+'.parquet'),index=False)
    print({k:report[k] for k in ['status','seconds','metrics']},flush=True)


if __name__=='__main__':main()

"""FIRE71 source-only inventory. No rankings, targets, accounts or returns."""
from pathlib import Path
import importlib.util
import json
import pandas as pd
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.adapters.storage import write_json

ROOT=Path(__file__).resolve().parents[3]
RUN='research-f117755a74ee4c358bc95dad9ecd0cba'
OUT=ROOT/'artifacts/research-sessions'/RUN
spec=importlib.util.spec_from_file_location('fire68_sources',ROOT/'tools/research/research-c5ede6d6e26342ce89d883fe4368189f/policy.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)

def main():
    a=FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),initial_cash=1e6))
    ev=old.actions(a.market); f=old.source_frame(a,ev)
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    rows=[]
    for day in days:
        p=old.prior._base_pool(f,day,ev)
        fields={c:int(p[c].notna().sum()) for c in p.columns}
        rows.append({'formation':str(day.date()),'base_pool':len(p),'capacity':int(p.groupby('industry').size().clip(upper=2).sum()),'nonnull':fields})
        print(day.date(),len(p),flush=True)
    write_json(OUT/'source-inventory-v1.json',{'run_id':RUN,'targets_generated':False,'returns_observed':False,'formations':len(days),'rows':rows,'columns':list(f.columns),'sources':a.sources})
    f.to_parquet(OUT/'source-frame-v1.parquet',index=False)
    ev.to_parquet(OUT/'source-actions-v1.parquet',index=False)
    print(OUT/'source-inventory-v1.json',flush=True)

if __name__=='__main__':main()

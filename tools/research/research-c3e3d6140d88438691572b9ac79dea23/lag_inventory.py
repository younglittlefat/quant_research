"""Pre-target report-lag source distribution; no candidate selection or returns."""
from pathlib import Path
import hashlib
import importlib.util
import json
import pandas as pd
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT=Path(__file__).resolve().parents[3]
RUN='research-c3e3d6140d88438691572b9ac79dea23'
OUT=ROOT/'artifacts/research-sessions'/RUN
PRIOR=ROOT/'tools/research/research-38381bda386d486ba71bc6c91848bf38/policy_v3.py'
spec=importlib.util.spec_from_file_location('fire65_source_lag',PRIOR)
source=importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)

def main():
    a=FIRERound6(Context(source.f64.SNAPSHOTS,initial_cash=1e6))
    ev=source.actions(a.market)
    f=source.source_frame(a,ev)
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    rows=[]
    for day in days:
        p=source.f64._common_pool(f,day)
        p=p[p.end_date.dt.month.eq(12)&p.end_date.dt.day.eq(31)].copy()
        p['lag']=(p.available_at-p.end_date).dt.days
        p['age']=(day-p.end_date).dt.days
        rows.append({'formation':str(day.date()),'rows':len(p),
                     'industry_capacity':int(p.groupby('industry').size().clip(upper=2).sum()),
                     'distinct_lag_days':int(p.lag.nunique()),
                     'lag_min':int(p.lag.min()),'lag_median':float(p.lag.median()),
                     'lag_max':int(p.lag.max()),
                     'distinct_report_ages':int(p.age.nunique()),
                     'same_formation_available_count':int(p.available_at.eq(day).sum())})
        print(day.date(),len(p),int(p.lag.nunique()),int(p.lag.median()),flush=True)
    result={'schema':'fire66_report_lag_inventory_v1','run_id':RUN,'rows':rows,
            'source_policy_sha256':hashlib.sha256(PRIOR.read_bytes()).hexdigest(),
            'targets_generated':False,'returns_observed':False,
            'interpretation':'Available_at comes from source vintage and public filing date proxy; current vendor revision does not certify first PIT, and formation recency must be controlled. This is input variation only, not efficacy.'}
    path=OUT/'report-lag-inventory-v1.json';assert not path.exists()
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(path,flush=True)

if __name__=='__main__':main()

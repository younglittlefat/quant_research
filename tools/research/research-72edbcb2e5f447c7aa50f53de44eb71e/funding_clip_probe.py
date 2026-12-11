"""Read FIRE54-04 frozen score saturation; no account replay."""
import pandas as pd
from quant_research.adapters.storage import write_json
from study_v2 import OUT, adapter

a=adapter();f=a.source_frame
days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
rows=[]
for day,g in f[f.formation_date.isin(days)].groupby('formation_date'):
    valid=g.funding_coverage.notna()&g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)
    valid&=g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)
    pool=g[valid].copy();pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)]
    rows.append({'formation_date':str(day.date()),'eligible':len(pool),'plus_five':int(pool.funding_coverage.eq(5).sum()),
                 'minus_five':int(pool.funding_coverage.eq(-5).sum()),
                 'interior':int(pool.funding_coverage.between(-5,5,inclusive='neither').sum()),
                 'unique_values':int(pool.funding_coverage.nunique())})
write_json(OUT/'analysis/FIRE54-04/funding-clipping-pool.json',{'pool':rows,
    'selected_target_ref':str(OUT/'analysis/FIRE54-04/funding-clipping-diagnostic.json'),
    'scope':'Frozen common eligible source pool, 17 formation decisions; no target or account changes'})
print(rows,flush=True)

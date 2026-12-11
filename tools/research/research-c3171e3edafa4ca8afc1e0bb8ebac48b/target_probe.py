"""Inspect source and target feasibility before freezing candidate accounts."""
from pathlib import Path
import json
import pandas as pd
from study import ROOT,RUN,MODELS,BONDS,adapter

a=adapter();f=a.source_frame
days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
g=f[f.formation_date.isin(days)]
out={'run':RUN,'returns_observed':False,'source_counts':{},'candidate_targets':{}}
for c in ('paid_price_common','momentum_price_common','payout_viable_paid','payout_common_paid',
          'payout_common_fcf','wc_release','wc_common_cfo','wc_common_payable',
          'book_common_paid','book_common_pb','discounted_book_paid'):
    out['source_counts'][c]={'nonnull':int(g[c].notna().sum()),
       'per_formation_min':int(g.groupby('formation_date')[c].count().min()),
       'per_formation_max':int(g.groupby('formation_date')[c].count().max())}
for key in MODELS:
    rows={};targets={}
    for role,d in a.target_directions.items():
        t,details=a.targets(key,d)
        targets[role]=t
        rows[role]={'dates':int(t.formation_date.nunique()),'stocks_per_date':t[~t.ts_code.isin(BONDS)].groupby('formation_date').size().tolist(),
            'weight_sum_min':float(t.groupby('formation_date').target_weight.sum().min()),
            'weight_sum_max':float(t.groupby('formation_date').target_weight.sum().max())}
    wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for role,t in targets.items()}
    rows['target_difference_days']={role:int(wide['candidate'].sub(wide[role],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
                                    for role in ('control','parent','reverse')}
    out['candidate_targets'][key]=rows
path=ROOT/'artifacts/research-sessions'/RUN/'target-probe-v2.json'
path.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False))

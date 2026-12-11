"""Source-only coverage for two new FIRE61 directions; no rankings or targets."""
from pathlib import Path
import importlib.util
import json

import pandas as pd

from quant_research.adapters.storage import write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT=Path(__file__).resolve().parents[3]
RUN='research-27d08e18221c48309bd0dd08c200825e'
spec=importlib.util.spec_from_file_location('f61old',ROOT/'tools/research'/RUN/'study_v2.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
a=FIRERound6(Context(m.SNAPSHOTS,initial_cash=1e6));f=m.f55.features(a)
first=m._proposals()
annual=first[first.end_date.dt.month.eq(12)&first.end_date.dt.day.eq(31)].copy()
prior=annual[['ts_code','end_date','cash_div_tax','ann_date']].copy()
prior.end_date+=pd.DateOffset(years=1)
days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
rows=[]
for day in days:
    g=f[f.formation_date.eq(day)]
    valid=(g.paid_price_common.notna()&g.momentum_price_common.notna()
           &g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)
           &g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0))
    common=g[valid].copy();common=common[common.groupby('industry').ts_code.transform('size').ge(4)]
    active=annual[(annual.ann_date<day)&((day-annual.end_date).dt.days.between(0,550))]
    latest=(active.sort_values(['ts_code','end_date','ann_date'],kind='stable')
            .drop_duplicates('ts_code',keep='last'))
    paired=latest.merge(prior,on=['ts_code','end_date'],how='left',suffixes=('', '_prior'))
    growth=paired[paired.cash_div_tax.gt(0)&paired.cash_div_tax_prior.gt(0)
                  &paired.ann_date_prior.lt(paired.ann_date)&paired.ann_date_prior.lt(day)]
    paid2=common[common.paid_cash_1y.gt(0)&common.paid_cash_prior_1y.gt(0)]
    rows.append({'date':str(day.date()),'common_pool':len(common),
       'positive_adjacent_annual_proposals_in_common':len(set(growth.ts_code)&set(common.ts_code)),
       'past_and_prior_paid_in_common':len(paid2),
       'paid_decline_in_common':int(paid2.paid_cash_1y.lt(paid2.paid_cash_prior_1y).sum()),
       'negative_momentum_in_paid2':int(paid2.momentum.lt(0).sum())})
out={'rows':rows,'returns_observed':False,'targets_generated':False}
write_json(ROOT/'artifacts/research-sessions'/RUN/'replacement-source-audit.json',out)
print(json.dumps(rows,ensure_ascii=False))

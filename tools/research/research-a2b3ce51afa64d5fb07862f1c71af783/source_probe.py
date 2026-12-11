"""FIRE55 source and native-interface probe; no account returns."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from quant_research.adapters.storage import write_json

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-a2b3ce51afa64d5fb07862f1c71af783'
OLD = ROOT/'tools/research/research-72edbcb2e5f447c7aa50f53de44eb71e'
sys.path.insert(0,str(OLD))
from study_v2 import FIRERound6, Context, SNAPSHOTS, features, BONDS

a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6))
f=features(a)
days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
g=f[f.formation_date.isin(days)].copy()
fields=['cash_gap_amount_pool','capex_realization','paid_yield_1y','paid_price_common','momentum','paid_cash_1y','paid_cash_prior_1y','n_cashflow_act','c_pay_acq_const_fiolta','total_assets','total_mv','close_price','debt_to_assets','adv20','circ_mv','beta120','vol120']
coverage={k:{'nonnull':int(g[k].notna().sum()),'finite':int(np.isfinite(g[k]).sum()),
             'positive':int(g[k].gt(0).sum()),'min':float(g[k].min()),'median':float(g[k].median()),'max':float(g[k].max())} for k in fields}
per_day={str(d.date()):{'rows':int(len(x)),'paid_positive':int(x.paid_yield_1y.gt(0).sum()),
                        'momentum_available':int(x.momentum.notna().sum()),
                        'combined_available':int(x.paid_price_common.notna().sum())}
         for d,x in g.groupby('formation_date')}
market={'calendar_start':str(a.market.calendar.min()),'calendar_end':str(a.market.calendar.max()),
        'required':list(a.required_instruments),'quote_samples':{c:{'first':a.market.quote(days[0],c),'last':a.market.quote(days[-1],c)} for c in BONDS}}
out={'run_id':RUN,'returns_observed':False,'sources':a.sources,'formation_days':[str(x.date()) for x in days],
     'rows':len(g),'coverage':coverage,'per_day':per_day,'market':market,
     'notes':'Formation features and native quote availability only; current annual statement vintage does not establish first-publication PIT.'}
path=ROOT/'artifacts/research-sessions'/RUN/'source-probe.json'
path.parent.mkdir(parents=True,exist_ok=True)
write_json(path,out)
print({'formation_days':len(days),'rows':len(g),'coverage':{k:v['nonnull'] for k,v in coverage.items()},
       'bond_quotes':{c:market['quote_samples'][c]['first']['close'] for c in BONDS}})

"""Inspect legal ETF price and corporate-action clocks without account returns."""
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.adapters.storage import write_json
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes.adapters import Context

ROOT=Path(__file__).resolve().parents[3]
RUN='research-a2b3ce51afa64d5fb07862f1c71af783'
a=FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),initial_cash=1e6))
codes=('511010.SH','511260.SH')
days=pd.DatetimeIndex(a.market.calendar)
forms=days[(days>='2022-01-04')&(days<='2025-12-31')][::60]
events=[x for x in a.market.actions if x.get('ts_code') in codes]
rows=[]
for day in forms:
    hist=days[days<=day][-61:]
    q={}
    for code in codes:
        close=np.array([a.market.quote(d,code)['close'] for d in hist],dtype=float)
        q[code]={'history_sessions':len(hist),'finite_positive':int((np.isfinite(close)&(close>0)).sum()),
                 'first_close':float(close[0]),'last_close':float(close[-1]),
                 'price_only_sample_vol':float(np.diff(np.log(close)).std(ddof=1))}
    rows.append({'formation':str(day.date()),'quotes':q})
out={'run_id':RUN,'returns_observed':False,'codes':codes,'formation_rows':rows,
     'bond_action_count':{c:sum(x.get('ts_code')==c for x in events) for c in codes},
     'bond_action_samples':{c:[{k:(str(v) if isinstance(v,(pd.Timestamp,)) else v) for k,v in x.items()}
                                for x in events if x.get('ts_code')==c][:3] for c in codes},
     'interpretation':'Raw close price-only volatility excludes the economic value of distribution/receivable events. Missing action history is not imputed as zero distributions.'}
p=ROOT/'artifacts/research-sessions'/RUN/'bond-source-probe.json'
write_json(p,out)
print({'formations':len(rows),'all_61_sessions':all(y['quotes'][c]['history_sessions']==61 for y in rows for c in codes),
       'all_finite':all(y['quotes'][c]['finite_positive']==61 for y in rows for c in codes),
       'bond_action_count':out['bond_action_count']})

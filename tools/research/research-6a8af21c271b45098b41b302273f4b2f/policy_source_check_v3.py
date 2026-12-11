"""Evaluate only source masks and finite raw inputs; never rankings/targets."""
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.adapters.storage import write_json,file_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
import policy_v3 as policy
a=FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),initial_cash=1e6))
f,e=policy.sources(a);amount,same=policy.amount_source(a)
days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
rows=[]
for day in days:
    row={'formation':str(day.date()),'keys':{}}
    for key in policy.KEYS:
        p,s=policy.pool(key,f,day,e,a.market,amount,same,score=False)
        assert not any(c.endswith('_score') and c.startswith(('floor_','candidate_','control_','parent_','extra_')) for c in p.columns)
        row['keys'][key]={'stocks':len(p),'industry_capacity_two':int(p.groupby('industry').size().clip(upper=2).sum()),**s}
    rows.append(row);print(row,flush=True)
write_json(policy.OUT/'policy-source-check-v3-slot-fix.json',{'run_id':policy.RUN,'policy_sha256':file_hash(Path(policy.__file__)),'formations':len(rows),'rankings_generated':False,'targets_generated':False,'returns_observed':False,'rows':rows,'positive_amount_native_conflict_cells':int(np.sum(np.isfinite(amount)&(amount>0)&~same)),'native_cells_missing_original_amount':int(np.sum(np.isfinite(a.market.arrays['close'])&~np.isfinite(amount))),'amount_source_only_dates':'2022-01-04 onward; first two formation windows cannot use this source','actual_turnover_cny':'stocks quotes.parquet amount*1000; emn52 upstream normalized instrument_daily units','hold_period_capacity_not_guaranteed':True,'v1_correction':'Excluded all-invalid source columns are masked before finite raw divisions. This removes diagnostic zero-denominator warnings without changing retained common pools or formulas; original script, policy and stdout preserved; no ranking or targets.'})

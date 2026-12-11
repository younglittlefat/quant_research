from pathlib import Path
import pandas as pd
import numpy as np
from source_rules import ROOT,RUN,OUT,old,load,price_pool
from quant_research.adapters.storage import write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),initial_cash=1e6));f,ev,A,same=load(a)
q=a.context.snapshot('stocks').table('cashflow').copy()
for c in ('ann_date','f_ann_date','end_date'):q[c]=pd.to_datetime(q[c],errors='coerce')
q=q[q.report_type.astype(str).eq('1')].copy();q['visible']=q[['ann_date','f_ann_date']].max(axis=1)
keys=['ts_code','end_date','visible','update_flag'];dups=q[q.duplicated(keys,keep=False)]
conflicts=dups.groupby(keys,dropna=False)[['n_cashflow_act','c_pay_acq_const_fiolta']].nunique(dropna=False).gt(1).any(axis=1)
assert not conflicts.any(),conflicts[conflicts].index.tolist()
days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>=a.start)&(days<=a.end)][::12]
rows=[]
for day in days:
    p=old.prior._base_pool(f,day,ev);p,idx,v,r,amo,_=price_pool(p,day,a,ev,A,same,amount_needed=True)
    if len(p):
        la=np.where(v,np.log(amo),np.nan);rr=np.where(v,np.abs(r),np.nan)
        nonzero=(np.nanstd(la,axis=0)>0)&(np.nanstd(rr,axis=0)>0)
    else:nonzero=np.zeros(0,dtype=bool)
    rows.append({'formation':str(day.date()),'amount_pool_before_zero_variance':len(p),'both_variances_positive':int(nonzero.sum()),'zero_variance_excluded':int((~nonzero).sum()),'pair_source_only_no_ranks':True})
write_json(OUT/'source-supplement.json',{'targets_generated':False,'rankings_generated':False,'returns_observed':False,'quarter_tie_keys':keys,'duplicate_samekey_rows':len(dups),'different_numeric_values_samekey_groups':int(conflicts.sum()),'source_order_tie_safe':not conflicts.any(),'pearson_zero_variance_rows':rows})
print('Quarter same-key value conflicts',int(conflicts.sum()),';05 zero-variance exclusion counts',rows,flush=True)

"""Post-return source interpretation, no target or account alteration."""
from sources import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
import argparse
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args();key=KEYS[int(x.item[-2:])-1]
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,m=load(a);rows=[];suspicious=[]
for day in a.evaluation_sessions[::60]:
    pool,z,state=eligible(f,day,ev,a,A,same,m,key)
    if key==KEYS[2]:
        diff=pool.fin_c_cash_equ_end_period-pool.p_balance_money_cap
        rows.append({'formation':str(day.date()),'pool':len(pool),'positive_CE_minus_M':int(diff.gt(0).sum()),'zero':int(diff.eq(0).sum()),'negative':int(diff.lt(0).sum()),'rawscope_difference_min':float(diff.min()),'rawscope_difference_max':float(diff.max())})
    q=pool[pool.ts_code.isin(['601601.SH','601318.SH','601628.SH'])]
    for r in q.itertuples():suspicious.append({'formation':str(day.date()),'code':r.ts_code,'industry_name':r.industry_name,'industry_id':r.industry,'legacy_source_nonfinancial_flag':r.f57_source_nonfinancial,'scope':'Actual frozen source label/availability flag is not a universal verified industry classification.'})
write_json(OUT/'analysis'/x.item/'source-diagnostic-financial.json',{'item':x.item,'rows':rows,'insurance_codes_in_actual_pool':suspicious,'target_tie_ref':reference(OUT/'target-preflight.json'),'scope':'No new ranking,target or accounts. Scope difference sign andactual financial-label limitations only; not restrictions or resourcequality proof.'})
print(x.item,rows[:2], 'insurance source labels',suspicious,flush=True)

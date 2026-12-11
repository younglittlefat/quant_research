"""FIRE70 actual sources, common pools, PIT/units/window; no ranks or targets."""
from bootstrap import ROOT,RUN,OUT,REPORT,old,module
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.adapters.storage import write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
financial_pool=module('fire69_financial_audit',ROOT/'tools/research/research-6a8af21c271b45098b41b302273f4b2f/source_audit.py').financial_pool
def main():
    a=FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),initial_cash=1e6))
    f=pd.read_parquet(OUT/'source-frame-v1.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
    q=a.context.snapshot('stocks').table('quotes');fields=list(q.columns)
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>=a.start)&(days<=a.end)][::12]
    rows=[]
    for day in days:
        p=old.prior._base_pool(f,day,ev);fin=financial_pool(p,day)
        cols=['fin_c_recp_cap_contrib','prior_fin_c_recp_cap_contrib']
        financed=fin[fin[cols].notna().all(axis=1)&fin[cols].ge(0).all(axis=1)]
        idx,js,valid,gap,intra,daily=old.prior._history(a.market,p,day,120,old.prior._exclusions(ev))
        ar={k:a.market.arrays[k][np.ix_(idx,js)] for k in ('open','high','low','close')}
        shape=(np.isfinite(ar['high'])&np.isfinite(ar['low'])&(ar['high']>=np.maximum(ar['open'],ar['close']))&(ar['low']<=np.minimum(ar['open'],ar['close']))&(ar['high']>ar['low'])&(ar['low']>0))
        v=valid&shape; pairs=v[1:]&v[:-1]
        keep=(v.sum(axis=0)>=90)&(pairs.sum(axis=0)>=60)
        priced=p[keep]
        fq=fin[fin.ts_code.isin(priced.ts_code)]
        def size(x):return {'stocks':len(x),'industry_capacity2':int(x.groupby('industry').size().clip(upper=2).sum())}
        row={'formation':str(day.date()),'financial_floor':size(fin),'capital_cash_common':size(financed),'price_shape_common':size(priced),'fcf_risk_common':size(fq),'price_warmup':str(day.date())<'2022-07-06','window_sessions':120,'start':str(a.market.calendar[idx[0]].date()),'end':str(day.date()),'valid_count_min':int(v[:,keep].sum(axis=0).min()) if keep.any() else None,'pair_count_min':int(pairs[:,keep].sum(axis=0).min()) if keep.any() else None,'capital_missing_excluded':int(len(fin)-len(financed))}
        rows.append(row);print(row,flush=True)
    write_json(OUT/'source-audit-v1.json',{'run_id':RUN,'rankings_generated':False,'targets_generated':False,'returns_observed':False,'rows':rows,'sources':a.sources,'native_fields':list(a.market.arrays),'quote_fields':fields,'units':{'quotes':'raw CNY per share; high/low/open/close same native matrix, action and suspension days excluded','capital_cash':'CNY annual consolidated capital contributions incl subsidiary/minority; NOT certified parent dilution or share issuance','financial':'CNY annual consolidated CFO/capex; exact adjacent same fiscal date; native available/visible limits and annual age <=550 days','risk':'120 trading sessions, contiguous valid pairs not natural days; early shape coverage not assumed'},'pit':'current vendor revision; first-publication PIT uncertified; exposed development only'})
if __name__=='__main__':main()

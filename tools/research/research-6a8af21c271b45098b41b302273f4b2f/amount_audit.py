"""Source-only CNY turnover coverage and native quote equality."""
from source_audit import ROOT,RUN,OUT,old,size
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.adapters.storage import write_json
a=FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),initial_cash=1e6))
q=a.context.snapshot('stocks').table('quotes');q.trade_date=pd.to_datetime(q.trade_date)
mat=q.pivot(index='trade_date',columns='ts_code',values='amount').reindex(index=a.market.calendar,columns=a.market.codes).to_numpy(float)*1000.
close=q.pivot(index='trade_date',columns='ts_code',values='close').reindex(index=a.market.calendar,columns=a.market.codes).to_numpy(float)
volume=q.pivot(index='trade_date',columns='ts_code',values='volume').reindex(index=a.market.calendar,columns=a.market.codes).to_numpy(float)
same=np.isclose(close,a.market.arrays['close'],atol=1e-6,rtol=1e-6)&np.isclose(volume,a.market.arrays['volume'],atol=1e-5,rtol=1e-6)
f=pd.read_parquet(OUT/'source-frame-v1.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet');days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
rows=[]
for day in days:
    p=old.prior._base_pool(f,day,ev);idx,js,v,g,intra,d=old.prior._history(a.market,p,day,120,old.prior._exclusions(ev))
    amo=mat[np.ix_(idx,js)];eq=same[np.ix_(idx,js)]
    good=v&np.isfinite(amo)&(amo>0)&eq
    count=good.sum(axis=0);neg=np.sum(good&(d<0),axis=0);pos=np.sum(good&(d>0),axis=0)
    p=p[(count>=90)&(neg>=20)&(pos>=20)]
    row={'formation':str(day.date()),'amount_common':size(p),'min_common_count':int(count[(count>=90)&(neg>=20)&(pos>=20)].min()) if len(p) else None,'valid_native_without_amount':int(v.sum()),'valid_common_amount':int(good.sum()),'mismatched_native_quotes':int((v&~eq).sum()),'missing_amount_valid_cells':int((v&~np.isfinite(amo)).sum())};rows.append(row);print(row,flush=True)
write_json(OUT/'amount-audit-v1.json',{'run_id':RUN,'rankings_generated':False,'targets_generated':False,'returns_observed':False,'amount_range':[str(q.trade_date.min().date()),str(q.trade_date.max().date())],'rows':rows,'amount_cny_conversion':1000,'conversion_source':'D:/git/backtesting/scripts/research/equity_market_neutral/emn52_data_native_replay.py builder instrument_daily.amount and adv20 conversion; same normalized native schema','quotes_source_identity':a.context.snapshot('stocks').identity})

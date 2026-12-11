from bootstrap import OUT
from pathlib import Path
from quant_research.lanes.adapters import Context
from quant_research.adapters.storage import write_json
import pandas as pd
snap=Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')).snapshot('stocks')
rows={}
for name in ('cashflow','cashflow_detail','balance_detail'):
    try:q=snap.table(name)
    except Exception as e:rows[name]={'error':str(e)};continue
    end=pd.to_datetime(q.end_date)
    rows[name]={'rows':len(q),'columns':list(q.columns),'fiscal_month_counts':end.dt.month.value_counts().to_dict(),'earliest':str(end.min()),'latest':str(end.max())}
    print(name,rows[name],flush=True)
write_json(OUT/'quarter-source-probe.json',{'targets_generated':False,'returns_observed':False,'tables':rows})

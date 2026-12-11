from common import *
from quant_research.lanes.adapters import Context
from quant_research.adapters.storage import write_json
c=Context(SNAPSHOTS,initial_cash=1e6);s=c.snapshot('stocks');out={}
for name in ('cashflow','income_detail','balance_detail','income'):
    t=s.table(name)
    out[name]={'columns':list(t.columns),'rows':len(t),'fiscal_min':str(t.end_date.min()),'fiscal_max':str(t.end_date.max())}
    print(name,out[name],flush=True)
write_json(OUT/'source-schema.json',out)

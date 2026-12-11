from common import *
import pandas as pd
from quant_research.adapters.storage import read_json,write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
m=read_json(OUT/'provider-cashcomponents-manifest-v2.json');assert not m['errors']
chunks=[pd.DataFrame(read_json(Path(x['path']))['data']['items'],columns=x['fields']) for x in m['pages'] if x['rows']]
r=pd.concat(chunks,ignore_index=True)
for c in ['ann_date','f_ann_date','end_date']:r[c]=pd.to_datetime(r[c],errors='coerce')
r=r[r.report_type.astype(str).eq('1')&r.end_date.dt.month.eq(12)&r.end_date.dt.day.eq(31)].copy();r['visible']=r[['ann_date','f_ann_date']].max(axis=1)
r=r.dropna(subset=['visible']).sort_values(['ts_code','end_date','visible','update_flag']).drop_duplicates(['ts_code','end_date'],keep='last')
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));ix=a.market.calendar.searchsorted(r.visible.to_numpy(),side='right');r['available']=pd.to_datetime([a.market.calendar[i] if i<len(a.market.calendar) else pd.NaT for i in ix])
fields=[c for c in r if c not in ['ts_code','ann_date','f_ann_date','end_date','comp_type','report_type','update_flag','visible','available']]
for c in fields:r[c]=pd.to_numeric(r[c],errors='coerce')
pick=r.drop(columns=['report_type','update_flag']).rename(columns={c:'cash76_'+c for c in r if c not in ['ts_code','end_date','report_type','update_flag']})
f=pd.read_parquet(OUT/'source-frame-v2.parquet').merge(pick,on=['ts_code','end_date'],how='left',validate='many_to_one')
f.to_parquet(OUT/'source-frame-v3.parquet',index=False);pick.to_parquet(OUT/'cash76-annual.parquet',index=False)
write_json(OUT/'source-components.json',{'manifest_ref':{'path':str(OUT/'provider-cashcomponents-manifest-v2.json'),'sha256':__import__('quant_research.adapters.storage',fromlist=['file_hash']).file_hash(OUT/'provider-cashcomponents-manifest-v2.json')},'company_years':len(pick),'field_counts':{c:{'nonnull':int(r[c].notna().sum()),'zero':int(r[c].eq(0).sum()),'negative':int(r[c].lt(0).sum()),'positive':int(r[c].gt(0).sum())} for c in fields},'source':'actual vendor 20261003 annualreport type1 latestcaptured notcertifiedfirstPIT;CNY sourcevalues ownann/fann max andnextsessionavailable','targets_generated':False,'returns_observed':False})
print('companyyears',len(pick),flush=True)
for c in fields:print(c,int(r[c].notna().sum()),int(r[c].eq(0).sum()),int(r[c].lt(0).sum()),flush=True)

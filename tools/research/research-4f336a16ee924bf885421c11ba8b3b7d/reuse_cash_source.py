from common import *
import pandas as pd
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
s=CentralStore()
preserved=Path('D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-06/artifacts/research-sessions/research-7afc15b58d80462b8ad047f3257504db/provider-cashcomponents-manifest.json')
sha=file_hash(preserved);mp=s.resolve(sha);assert file_hash(mp)==sha
manifest=read_json(mp);assert not manifest['errors']
chunks=[]
for page in manifest['pages']:
    path=s.resolve(page['sha256']);assert file_hash(path)==page['sha256'];body=read_json(path)
    dest=OUT/'source-readback'/page['sha256']/Path(page['path']).name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(path.read_bytes());assert file_hash(dest)==page['sha256']
    if page['rows']:chunks.append(pd.DataFrame(body['data']['items'],columns=body['data']['fields']))
raw=pd.concat(chunks,ignore_index=True)
for c in ('ann_date','f_ann_date','end_date'):raw[c]=pd.to_datetime(raw[c],errors='coerce')
raw=raw[raw.report_type.astype(str).eq('1')&raw.end_date.dt.month.eq(12)&raw.end_date.dt.day.eq(31)].copy()
raw['visible']=raw[['ann_date','f_ann_date']].max(axis=1)
raw=raw.dropna(subset=['visible']).sort_values(['ts_code','end_date','visible','update_flag']).drop_duplicates(['ts_code','end_date'],keep='last')
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));ix=a.market.calendar.searchsorted(raw.visible.to_numpy(),side='right')
raw['available']=pd.to_datetime([a.market.calendar[i] if i<len(a.market.calendar) else pd.NaT for i in ix])
cols=['n_cashflow_act','depr_fa_coga_dpba','amort_intang_assets','lt_amort_deferred_exp','im_net_cashflow_oper_act','net_profit','prov_depr_assets']
for c in cols:raw[c]=pd.to_numeric(raw[c],errors='coerce')
picked=raw[['ts_code','end_date','ann_date','f_ann_date','visible','available','comp_type',*cols]].rename(columns={c:'cash75_'+c for c in ['ann_date','f_ann_date','visible','available','comp_type',*cols]})
f=pd.read_parquet(OUT/'source-frame-v1.parquet').merge(picked,on=['ts_code','end_date'],how='left',validate='many_to_one')
f.to_parquet(OUT/'source-frame-v2.parquet',index=False);picked.to_parquet(OUT/'cashcomponents-annual.parquet',index=False)
write_json(OUT/'cashcomponents-reuse.json',{'manifest_sha256':sha,'manifest_NAS':str(mp),'preserved_hint':str(preserved),'company_years':len(picked),'nonmissing':{c:int(picked['cash75_'+c].notna().sum()) for c in cols},'source':'cashflow_vip actual20261002 capture reused by SHA; annual type1 current vendor, CNY notfirstPIT','source_calls':0,'targets_generated':False,'returns_observed':False})
print('CFO reconciliation reused',sha,len(picked),{c:int(picked['cash75_'+c].notna().sum()) for c in cols},flush=True)

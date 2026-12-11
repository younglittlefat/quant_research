from common import *
import json,numpy as np,pandas as pd
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
manifest=read_json(OUT/'provider-cashcomponents-manifest.json');assert not manifest['errors']
chunks=[]
for page in manifest['pages']:
    path=Path(page['path']);assert file_hash(path)==page['sha256'];body=read_json(path)
    assert body['code']==0 and body['data']['fields']==page['fields'] and len(body['data']['items'])==page['rows']
    if page['rows']:chunks.append(pd.DataFrame(body['data']['items'],columns=page['fields']))
raw=pd.concat(chunks,ignore_index=True)
for c in ('ann_date','f_ann_date','end_date'):raw[c]=pd.to_datetime(raw[c],errors='coerce')
raw=raw[raw.report_type.astype(str).eq('1')&raw.end_date.dt.month.eq(12)&raw.end_date.dt.day.eq(31)].copy()
raw['visible']=raw[['ann_date','f_ann_date']].max(axis=1);raw=raw.dropna(subset=['visible'])
raw=raw.sort_values(['ts_code','end_date','visible','update_flag']).drop_duplicates(['ts_code','end_date'],keep='last').copy()
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));ix=a.market.calendar.searchsorted(raw.visible.to_numpy(),side='right')
raw['available']=pd.to_datetime([a.market.calendar[i] if i<len(a.market.calendar) else pd.NaT for i in ix])
cols=['recp_tax_rends','n_cashflow_act','depr_fa_coga_dpba','amort_intang_assets','lt_amort_deferred_exp','im_net_cashflow_oper_act','net_profit','prov_depr_assets']
for c in cols:raw[c]=pd.to_numeric(raw[c],errors='coerce')
picked=raw[['ts_code','end_date','ann_date','f_ann_date','visible','available',*cols]].rename(columns={c:'cash74_'+c for c in ['ann_date','f_ann_date','visible','available',*cols]})
f=pd.read_parquet(OUT/'source-frame-v1.parquet').merge(picked,on=['ts_code','end_date'],how='left',validate='many_to_one')
assert not f.duplicated(['ts_code','formation_date']).any()
f.to_parquet(OUT/'source-frame-v2.parquet',index=False);picked.to_parquet(OUT/'cashcomponents-annual.parquet',index=False)
g=f[f.formation_date.isin(a.evaluation_sessions[::60])];common=g.cash74_visible.eq(g.fin_visible)&g.cash74_available.le(g.formation_date)&g.fin_available.le(g.formation_date)&g.cash74_n_cashflow_act.notna()&g.fin_n_cashflow_act.notna()
write_json(OUT/'cashcomponents-frame-audit.json',{'manifest_ref':{'path':str(OUT/'provider-cashcomponents-manifest.json'),'sha256':file_hash(OUT/'provider-cashcomponents-manifest.json')},'new_company_years':len(picked),'source_fields':cols,'nonmissing':{c:int(picked['cash74_'+c].notna().sum()) for c in cols},'positive':{c:int(picked['cash74_'+c].gt(0).sum()) for c in cols},'samevisible_formed_CFO_rows':int(common.sum()),'CFO_different_at_samevisible':int((common&~g.cash74_n_cashflow_act.eq(g.fin_n_cashflow_act)).sum()),'targets_generated':False,'returns_observed':False,'unit':'CNY annual cash amounts; independently captured current vendor, not first-PIT'})
print('cashcomponents actual source joined',len(picked),'samevisible CFO',int(common.sum()),'different',int((common&~g.cash74_n_cashflow_act.eq(g.fin_n_cashflow_act)).sum()),flush=True)

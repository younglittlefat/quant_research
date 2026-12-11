from common import *
import pandas as pd,numpy as np,re,html
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
from quant_research.adapters.central import CentralStore
s=CentralStore();p=Path('D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-08/artifacts/research-sessions/research-31231ff314a84afaa4bb40fb610b9a4b/cash76-annual.parquet');sha=file_hash(p);raw=s.resolve(sha);assert file_hash(raw)==sha
annual=pd.read_parquet(raw);annual.to_parquet(OUT/'cash76-annual.parquet',index=False)
prev=annual[['ts_code','end_date','cash76_ann_date','cash76_f_ann_date','cash76_visible','cash76_available','cash76_comp_type','cash76_loss_fv_chg','cash76_invest_loss']].copy()
prev=prev.rename(columns={c:'prior77_'+c for c in prev if c not in ['ts_code','end_date']});prev['prior77_fiscal_end']=prev.end_date;prev.end_date+=pd.DateOffset(years=1)
f=pd.read_parquet(OUT/'source-frame-v3.parquet').merge(prev,on=['ts_code','end_date'],how='left',validate='many_to_one');f.to_parquet(OUT/'source-frame-v4.parquet',index=False)
body=(OUT/'documentation/cashflow44.html').read_text(encoding='utf-8');table={}
for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',body,flags=re.S|re.I):
    cells=[html.unescape(re.sub('<[^>]*>','',v)).strip()for v in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',tr,flags=re.S|re.I)]
    if cells:table[cells[0]]=cells
fields=['invest_loss','loss_fv_chg','c_recp_return_invest','fa_fnc_leases','c_paid_for_taxes']
assert all(x in table for x in fields)
write_json(OUT/'source-supplement-v1.json',{'annual_original_ref':{'path':str(p),'sha256':sha},'annual_reused_ref':reference(OUT/'cash76-annual.parquet'),'new_frame_ref':reference(OUT/'source-frame-v4.parquet'),'exact_official_rows':{k:table[k]for k in fields},'official_raw_ref':reference(OUT/'documentation/cashflow44.html'),'correction':'prior77 exact previous fiscalyear with its own ann/fann/visible/available; substring invest_loss erroneouslyfound uncon_invest_loss inearlier sourceaudit-v1. Exacttable rows supersede semantics only, targets/returns0.','source_calls':0})
print('EXACT OFFICIAL', {k:table[k]for k in fields},flush=True)
for q in ['loss_fv_chg','invest_loss']:print(q,int(annual['cash76_'+q].notna().sum()),int(annual['cash76_'+q].eq(0).sum()),flush=True)

"""Bounded, source-only Tushare permission and field probe; never print credentials."""
from pathlib import Path
import json
import os
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'artifacts/research-sessions/research-eb07bfd254b7436fac6c1fef342cef2d/provider-probe.json'
token = os.environ.get('TUSHARE_TOKEN', '').strip()
if not token:
    token = Path('D:/git/backtesting/doc/tushare_token.txt').read_text(encoding='utf-8').strip()
jobs = [
    ('cashflow_vip', 'ts_code,ann_date,f_ann_date,end_date,report_type,update_flag,c_fr_sale_sg,c_paid_to_for_empl,c_paid_for_taxes,n_cashflow_act', '20231231'),
    ('balancesheet_vip', 'ts_code,ann_date,f_ann_date,end_date,report_type,update_flag,money_cap,st_borr,non_cur_liab_due_1y,total_assets,accounts_receiv', '20231231'),
]
output = {'kind':'source_only','target_generation_called':False,'account_called':False,'returns_observed':False,
          'permission_ceiling_points':8000,'calls':[]}
for endpoint,fields,period in jobs:
    row={'endpoint':endpoint,'period':period,'fields':fields}
    try:
        body=json.dumps({'api_name':endpoint,'token':token,'params':{'period':period,'report_type':'1','limit':2000,'offset':0},'fields':fields}).encode()
        request=Request('https://api.tushare.pro',data=body,headers={'Content-Type':'application/json'},method='POST')
        with urlopen(request,timeout=30) as response:
            payload=json.load(response)
        names=payload.get('data',{}).get('fields',[]) if payload.get('data') else []
        items=payload.get('data',{}).get('items',[]) if payload.get('data') else []
        columns={name:[item[i] for item in items] for i,name in enumerate(names)}
        row.update(status='ok' if payload.get('code')==0 else 'error',code=payload.get('code'),message=payload.get('msg'),rows=len(items),columns=names,nonnull={c:sum(v is not None for v in columns[c]) for c in names if c not in ('ts_code','ann_date','f_ann_date','end_date','report_type','update_flag')},first_announcement=min(columns.get('ann_date',[]),default=None),last_announcement=max(columns.get('ann_date',[]),default=None))
    except Exception as exc:
        row.update(status='error',error=repr(exc))
    output['calls'].append(row)
OUT.parent.mkdir(parents=True,exist_ok=True)
assert not OUT.exists()
OUT.write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(output,ensure_ascii=False,indent=2))

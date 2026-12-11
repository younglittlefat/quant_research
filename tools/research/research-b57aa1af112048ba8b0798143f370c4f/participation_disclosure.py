from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from study import OUT,REPORT
cache=RunStore(OUT/'campaign/_accounts');rows=[]
for i in range(1,5):
 rp=OUT/'campaign/bank_fire_cashflow/items'/f'FIRE48-{i:02}'/'result.json';r=read_json(rp)
 for role in ['candidate','control','parent','reverse']:
  ref=r['accounts'][role];book,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
  t=book['frozen_targets'];stocks=t[~t.ts_code.isin(['511010.SH','511260.SH'])];orders=book['orders'];filled=orders[orders.fill_quantity.ne(0)]
  active=stocks[stocks.target_weight.gt(0)]
  names=active.groupby('formation_date').ts_code.apply(set);changes=sum(x!=y for x,y in zip(names.iloc[1:],names.iloc[:-1]))
  rows.append({'item':f'FIRE48-{i:02}','role':role,'source_beta_target_mean':float(active.beta120.mean()),'mean_stock_target':float(stocks.groupby('formation_date').target_weight.sum().mean()),'stock_name_switches':changes,'actual_stock_fill_count':int((~filled.ts_code.isin(['511010.SH','511260.SH'])).sum()),'first_actual_fill':str(pd.to_datetime(filled.trade_date).min().date()),'first_formation':str(pd.to_datetime(t.formation_date).min().date())})
p=REPORT/'receipts/actual-participation-disclosure-01-04.json';assert not p.exists();write_json(p,{'scope':'target beta is ex ante, not realized beta; switching count consecutive target sets, not independent events','rows':rows})
print(json.dumps([x for x in rows if x['item']=='FIRE48-04'],ensure_ascii=False))

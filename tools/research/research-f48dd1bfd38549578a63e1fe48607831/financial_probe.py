"""Validate actual as-of current/prior-year earnings inputs used by FIRE45."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import write_json,file_hash
from quant_research.lanes.adapters import Context
from study import OUT,SNAPSHOTS

root=Path('D:/bt_shared_data/research_cache/equity_market_neutral/emn52_data_native_v2')
refs=json.loads((root/'source_snapshots.json').read_text(encoding='utf-8'));files={}
def read(name):
    p=Path(refs[name]['cache_info']['data_path']);files[name]={'path':str(p),'sha256':file_hash(p)}
    f=pd.read_pickle(p) if p.suffix=='.pkl' else pd.read_parquet(p)
    f=f.copy();f['visible']=pd.concat([pd.to_datetime(f.ann_date,errors='coerce'),pd.to_datetime(f.f_ann_date,errors='coerce')],axis=1).max(axis=1)
    f['period']=pd.PeriodIndex(pd.to_datetime(f.end_date),freq='Q').asi8
    return f
income=pd.concat([read('income'),read('income_supplement')],ignore_index=True)
versions=read('income_versions');balance=read('balance');cashflow=read('cashflow')
identity=['ts_code','period','visible']
bad=versions.groupby(identity)[['n_income_attr_p','revenue','operate_profit']].nunique(dropna=False).gt(1).any(axis=1)
income=income.merge(bad[bad].reset_index()[identity].assign(bad=True),on=identity,how='left');income=income[~income.bad.eq(True)].drop(columns='bad')
clean={}
for name,f in [('income',income),('balance',balance),('cashflow',cashflow)]:
    fields=[c for c in f if c not in ['ts_code','ann_date','f_ann_date','end_date','report_type','update_flag','visible','period']]
    bad=f.groupby(identity,dropna=False)[fields].nunique(dropna=False).gt(1).any(axis=1)
    f=f.merge(bad[bad].reset_index()[identity].assign(bad=True),on=identity,how='left');f=f[~f.bad.eq(True)].drop(columns='bad')
    clean[name]=f.drop_duplicates(identity).dropna(subset=['visible']).loc[lambda x:x.visible>pd.to_datetime(x.end_date)]
target=pd.concat([pd.read_parquet(p) for p in OUT.glob('earnings_change-*-targets.parquet')]).drop_duplicates(['formation_date','ts_code'])
target=target[~target.ts_code.isin(['511010.SH','511260.SH'])]
raw=Context(SNAPSHOTS,initial_cash=1e6).snapshot('stocks').table('formation_features').copy();raw.formation_date=pd.to_datetime(raw.formation_date)
target=target[['formation_date','ts_code']].merge(raw[['formation_date','ts_code','sue','sue_visible']],on=['formation_date','ts_code'],validate='one_to_one')
rows=[]
for day,g in target.groupby('formation_date'):
    tables={}
    for name,f in clean.items():
        v=f[f.visible.lt(day)&f.ts_code.isin(g.ts_code)].sort_values('visible').drop_duplicates(['ts_code','period'],keep='last')
        tables[name]=v.set_index(['ts_code','period'])
    for row in g.itertuples():
        inc=tables['income'].loc[row.ts_code].sort_index();bal=tables['balance'].loc[row.ts_code]
        found=[]
        for period,q in inc.iterrows():
            if period-4 not in inc.index or period-4 not in bal.index:continue
            prev=inc.loc[period-4];asset=bal.loc[period-4,'total_assets']
            if not all(pd.notna(x) for x in [q.n_income_attr_p,prev.n_income_attr_p,asset]) or asset==0:continue
            value=(q.n_income_attr_p-prev.n_income_attr_p)/asset
            visible=[q.visible]
            for name in ['balance','cashflow']:
                if (row.ts_code,period) in tables[name].index:visible.append(tables[name].loc[(row.ts_code,period),'visible'])
            found.append((period,value,max(visible),q.n_income_attr_p,prev.n_income_attr_p,asset))
        assert found,(day,row.ts_code)
        latest=found[-1];assert np.isclose(latest[1],row.sue,rtol=1e-10,atol=1e-12),(day,row.ts_code,latest,row.sue)
        assert pd.Timestamp(latest[2])==pd.Timestamp(row.sue_visible) and latest[2]<day
        rows.append({'formation_date':day,'ts_code':row.ts_code,'fiscal_period':int(latest[0]),'current_cumulative_parent_profit':float(latest[3]),'prior_year_same_quarter_parent_profit':float(latest[4]),'prior_year_assets':float(latest[5]),'visible':latest[2],'sue':latest[1]})
write_json(OUT/'financial-source-proof.json',{'rows':rows,'source_files':files,'checked':len(rows),'status':'passed','scope':'same fiscal quarter year-on-year cumulative parent profit over lagged total assets; actual known-before-day rows, not analyst surprise or first-release certification'})
print('financial input proof passed',len(rows),flush=True)

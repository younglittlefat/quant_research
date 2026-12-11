from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import RunStore
p=Path('artifacts/research-sessions/research-47c857de41fc4649acc0af245b2c6426/candidates/AER222-05/evaluation')
a=json.loads((p/'accounts.json').read_text(encoding='utf-8'));s=RunStore(p/'run')
r=pd.read_parquet(p/'receipt-information.parquet');r['breakout']=r['breakout'].fillna(False).astype(bool)
print('breakout_count',int(r.breakout.sum()),'first',r.loc[r.breakout,'formation_date'].min())
print('breakout_by_year',{str(k):int(v) for k,v in r.groupby(r.formation_date.dt.year).breakout.sum().items()})
data={}
for role in ['information','matched']:
 t,_=s.load_account(a[role+':normal']['account_id'],required=True);data[role]=t
target={role:t['frozen_targets'].set_index('formation_date') for role,t in data.items()}
dif=(target['information']-target['matched']).abs().sum(axis=1)
print('target_l1_days',int(dif.gt(1e-10).sum()),'first',dif[dif.gt(1e-10)].index.min(),'by_year',{str(k):int(v) for k,v in dif.gt(1e-10).groupby(dif.index.year).sum().items()})
print('first_target_rows',target['information'].loc[dif.gt(1e-10)].head(3).loc[:,['159915.SZ','511260.SH']].to_string(),target['matched'].loc[dif.gt(1e-10)].head(3).loc[:,['159915.SZ','511260.SH']].to_string())
eq={role:t['daily_equity'].set_index('trade_date') for role,t in data.items()}
nav=(eq['information'].nav_cny-eq['matched'].nav_cny)
print('nav_first_diff',nav[nav.abs()>0.01].index.min(),'first_val',nav[nav.abs()>0.01].iloc[0],'2022end',nav.loc['2022-12-30'])
hold={}
for role,t in data.items():
 h=t['holding_ledger']
 hold[role]=h.pivot_table(index='trade_date',columns='ts_code',values='shares',aggfunc='sum').fillna(0)
hgap=hold['information'].reindex_like(hold['matched']).fillna(0)-hold['matched'].fillna(0)
gap=hgap.abs().sum(axis=1)
print('holding_first_diff',gap[gap.gt(0)].index.min(),'by_year',{str(k):int(v) for k,v in gap.gt(0).groupby(gap.index.year).sum().items()})
print('first_holding_gap',hgap.loc[gap.gt(0)].head(3).loc[:,['159915.SZ','511260.SH']].to_string())
print('first_breakout_receipts',r.loc[r.breakout,['formation_date','information_gross','matched_gross','information_scale','matched_scale','information_raw_159915.SZ','matched_raw_159915.SZ']].head(10).to_string(index=False))

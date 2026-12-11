from pathlib import Path
import sys,json
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,RunStore
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
d=read_json(ART/'active-designs.json')['definitions'][int(sys.argv[1])-1];folder=ART/'candidates'/d['item_id'];out=folder/'evaluation';accounts=read_json(out/'accounts.json');result=read_json(out/'result.json');review=read_json(out/'development-review.json')
receipt=pd.read_parquet(out/'receipt-information.parquet');receipt=receipt.loc[receipt.risk_ready].copy();rows={}
for role in ['information','matched']:
 account=accounts[role+':normal'];tables,_=RunStore(out/'run').load_account(account['account_id'],required=True)
 equity=tables['daily_equity'];start=review['account_summary']['roles'][role+':normal']['periods']['new_rule']['start']
 pos=tables.get('holding_ledger',tables.get('positions'))
 if pos is None:
  rows[role]={'table_schemas':{k:list(v.columns) for k,v in tables.items()}};continue
 date='trade_date';code='ts_code';value=next(c for c in ['market_value','market_value_cny'] if c in pos.columns)
 x=pos.copy();x[date]=pd.to_datetime(x[date]);x=x.loc[x[date]>=pd.Timestamp(start)]
 x=x.loc[x[value]>1e-8];groups=x.groupby(date)
 dominant=groups[[code,value]].apply(lambda a:a.loc[a[value].idxmax(),code])
 sets=groups[code].apply(lambda a:'|'.join(sorted(a.tolist())))
 rows[role]={'native_table':next(k for k in ['holding_ledger','positions'] if k in tables),'new_rule_start':start,'positive_holding_dates':len(dominant),'dominant_holding_changes':int(dominant.ne(dominant.shift()).sum()-1),'holding_basket_changes':int(sets.ne(sets.shift()).sum()-1),'dominant_days':dominant.value_counts().to_dict(),'participation':result['required_sleeve_participation'][role+':normal']}
raw={}
for key in ['selected','parent','quiet','diversifying']:
 if key in receipt:
  raw[key]={'counts':{str(k):int(v) for k,v in receipt[key].value_counts().items()},'transitions':int(receipt[key].ne(receipt[key].shift()).sum()-1)}
if 'selected' in receipt and 'parent' in receipt:raw['candidate_parent_different_raw_days']=int(receipt.selected.ne(receipt.parent).sum())
write_json(REPORT/'candidates'/d['item_id']/'mechanism-audit.json',{'raw_formation':raw,'native_normal':rows,'source_refs':[session.reference(out/'receipt-information.parquet'),session.reference(out/'accounts.json')],'note':'Actual native holdings after signal delay. Basket and dominance transitions are descriptive path counts, not event_blocks_v2 effective interventions or statistical independent samples.'})
print(json.dumps({'item':d['item_id'],'raw':raw,'native':{k:{n:v for n,v in x.items() if n!='participation'} for k,x in rows.items()}},ensure_ascii=False))

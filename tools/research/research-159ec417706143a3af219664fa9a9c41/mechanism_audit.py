from pathlib import Path
import sys,json
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,RunStore
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-159ec417706143a3af219664fa9a9c41';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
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
kind=d['kind']
for key in ['selected','parent','gold_tail_active']:
 if key in receipt:
  raw[key]={'counts':{str(k):int(v) for k,v in receipt[key].value_counts().items()},
            'transitions':int(receipt[key].ne(receipt[key].shift()).sum()-1)}
if kind == 'style_risk_budget':
 w=receipt['growth_minvar_weight'].astype(float)
 raw['growth_minvar_weight']={'min':float(w.min()),'mean':float(w.mean()),
                              'max':float(w.max()),'at_lower_bound_days':int(w.le(.1000001).sum()),
                              'at_upper_bound_days':int(w.ge(.8999999).sum())}
elif kind == 'downside_gold_reserve':
 raw['candidate_parent_different_raw_days']=int((~receipt['gold_tail_active'].astype(bool)).sum())
elif kind == 'regional_spillover':
 a=receipt['early_shock'].astype(bool); b=receipt['cn_return20'].lt(0)
 raw['early_shock_days']=int(a.sum());raw['domestic_stress_days']=int(b.sum())
 raw['candidate_parent_different_raw_days']=int(a.ne(b).sum())
elif kind == 'liquidity_drought':
 a=receipt['amount_ratio20'].lt(1);b=receipt['cn_vol20'].gt(receipt['cn_vol63'])
 raw['amount_contraction_days']=int(a.sum());raw['price_vol_stress_days']=int(b.sum())
 raw['candidate_parent_different_raw_days']=int(a.ne(b).sum())
elif kind == 'failed_open_gap':
 a=receipt['open_gap'].gt(.005)&receipt['intraday_return'].lt(0)
 b=receipt['full_day_return'].gt(.005)
 raw['failed_open_gap_days']=int(a.sum());raw['simple_rally_days']=int(b.sum())
 raw['candidate_parent_different_raw_days']=int(a.ne(b).sum())
probe=read_json(folder/'target-probe.json')
write_json(REPORT/'candidates'/d['item_id']/'mechanism-audit.json',{
 'raw_formation':raw,'native_normal':rows,
 'final_target':{'maximum_candidate_control_weight_gap':probe['maximum_candidate_control_gap'],
                 'target_activity':probe['target_activity'],
                 'mean_target_gross':{role:probe['roles'][role]['mean_target_gross'] for role in ['information','matched']}},
 'source_refs':[session.reference(out/'receipt-information.parquet'),session.reference(out/'accounts.json'),session.reference(folder/'target-probe.json')],
 'note':'Raw states, covariance-capped final targets and native holdings/fills are distinct. Raw trigger days and dominance transitions are not event_blocks_v2 effective interventions or independent samples.'})
print(json.dumps({'item':d['item_id'],'raw':raw,'native':{k:{n:v for n,v in x.items() if n!='participation'} for k,x in rows.items()},'target_events':probe['target_activity']},ensure_ascii=False))
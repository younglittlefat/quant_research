"""Explain sector target-day versus native holding-day difference without new accounts."""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, RunStore
from quant_research.continuity import session

ROOT=Path.cwd().resolve()
RUN='research-030dcc16d5c24af19113c098cff714ab'
OUT=ROOT/'artifacts/research-sessions'/RUN/'candidates/AER238-01/evaluation'
REPORT=ROOT/'reports'/RUN/'candidates/AER238-01'
sectors={'512480.SH','512880.SH','512800.SH','512660.SH','159928.SZ','512170.SH'}
accounts=read_json(OUT/'accounts.json')
receipt=pd.read_parquet(OUT/'receipt-information.parquet')
receipt['formation_date']=pd.to_datetime(receipt['formation_date'])
selected=receipt.loc[receipt.selected.eq('sector_equal'),'formation_date']
store=RunStore(OUT/'run')
rows={}
for scenario in ('normal','cost','delay'):
    account=accounts['information:'+scenario]
    tables,_=store.load_account(account['account_id'],required=True)
    orders=tables['order_ledger'].copy()
    orders['signal_date']=pd.to_datetime(orders['signal_date'])
    pos=tables.get('holding_ledger',tables.get('positions')).copy()
    pos['trade_date']=pd.to_datetime(pos['trade_date'])
    val='market_value' if 'market_value' in pos else 'market_value_cny'
    held=set(pos.loc[pos.ts_code.isin(sectors)&pos[val].gt(1e-8),'trade_date'])
    sessions=sorted(pd.to_datetime(receipt.formation_date.unique()))
    lag=1 if scenario!='delay' else 2
    aligned={}
    for date in selected:
        idx=sessions.index(date)
        if idx+lag<len(sessions):
            aligned[str(date.date())]=sessions[idx+lag]
    missing=[date for date,later in aligned.items() if later not in held]
    samples=[]
    for date in missing:
        o=orders.loc[orders.signal_date.eq(pd.Timestamp(date))&orders.ts_code.isin(sectors)]
        samples.append({'formation_date':date,'aligned_holding_date':str(aligned[date].date()),
                        'orders':o.to_dict(orient='records')})
    rows[scenario]={'selected_signal_days':len(selected),'aligned_days':len(aligned),
                    'positive_holding_days':len(held),'aligned_missing_days':len(missing),
                    'missing_dates':missing,'missing_orders':samples,
                    'order_columns':list(orders.columns),'tables':list(tables)}
write_json(REPORT/'sector-fill-audit.json',{'scenarios':rows,
    'receipt_ref':session.reference(OUT/'receipt-information.parquet'),
    'accounts_ref':session.reference(OUT/'accounts.json'),
    'scope':'Signal T aligned to T+1 or T+2 native holding day; missing days need order/reject inspection, not guessed.'})
print(json.dumps({s:{k:v for k,v in row.items() if k not in ('missing_orders','missing_dates')}
                  for s,row in rows.items()},ensure_ascii=False))
print('normal_missing_sample',json.dumps(rows['normal']['missing_orders'][:3],ensure_ascii=False,default=str))
"""Inspect only actual settled cash, separated by calendar quarter."""
from pathlib import Path
import argparse
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, RunStore
from study import OUT

parser=argparse.ArgumentParser();parser.add_argument('item');args=parser.parse_args()
result=read_json(OUT/'campaign/bank_fire_cashflow/items'/args.item/'result.json')
cache=RunStore(OUT/'campaign/_accounts')
summary={}
for role in ['candidate_withdrawal','control_withdrawal','parent_withdrawal','base:candidate_withdrawal']:
    ref=({**result['accounts'],**result['base_accounts']})[role]
    tables,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
    a=tables['corporate_actions']
    a=a[a.phase.isin(['pay_close','weekend_pay_open']) & a.cash.gt(0)].copy()
    a['year']=pd.to_datetime(a.trade_date).dt.year
    a['quarter']=pd.to_datetime(a.trade_date).dt.quarter
    by=a.groupby(['year','quarter']).cash.sum()
    summary[role]={'cash_by_paid_quarter':{f'{int(y)}Q{int(q)}':float(v) for (y,q),v in by.items()},
                   'positive_paid_quarters_by_year':{str(y):int(sum(k[0]==y for k in by.index)) for y in range(2022,2026)},
                   'cash_total_cny':float(a.cash.sum())}
path=OUT/'analysis'/args.item/'paid-quarter-diagnostic.json'
write_json(path,{'item_id':args.item,'source':'actual native corporate_actions settlement rows, not entitlement or future schedule',
                 'roles':summary})
print(path)

"""Read-only target concentration and realized payment timing diagnostics."""
from collections import defaultdict
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import RunStore, read_json, write_json
from study_v2 import OUT

cache=RunStore(OUT/'campaign/_accounts')
result={}
r=read_json(OUT/'campaign/bank_fire_cashflow/items/FIRE50-02/result.json')
for role in ('candidate','control','parent'):
    ref=r['accounts'][role]
    tables,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
    t=tables['frozen_targets']
    t=t[~t.ts_code.isin(['511010.SH','511260.SH'])].copy()
    days=[]
    for day,g in t.groupby('formation_date'):
        iw=g.groupby('industry').target_weight.sum()
        days.append({'day':str(pd.Timestamp(day).date()),
                     'industries':int(len(iw)),
                     'max_individual_weight':float(g.target_weight.max()),
                     'stock_weight_hhi':float((g.target_weight/.75).pow(2).sum()),
                     'industry_weight_hhi':float((iw/.75).pow(2).sum()),
                     'max_industry_weight':float(iw.max())})
    result['FIRE50-02:'+role]={'daily':days,
        'mean_max_individual_weight':sum(x['max_individual_weight'] for x in days)/len(days),
        'mean_stock_weight_hhi':sum(x['stock_weight_hhi'] for x in days)/len(days),
        'mean_industry_weight_hhi':sum(x['industry_weight_hhi'] for x in days)/len(days)}
r=read_json(OUT/'campaign/bank_fire_cashflow/items/FIRE50-03/result.json')
for role in ('candidate_withdrawal','candidate_withdrawal_cost','control_withdrawal','parent_withdrawal','base:candidate_withdrawal'):
    ref=(r['base_accounts'] if role.startswith('base:') else r['accounts'])[role]
    tables,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
    ca=tables['corporate_actions'];ca=ca[ca.phase.isin(['pay_close','weekend_pay_open'])].copy()
    ca.trade_date=pd.to_datetime(ca.trade_date)
    ca['year']=ca.trade_date.dt.year;ca['quarter']=ca.trade_date.dt.quarter
    q=ca.groupby(['year','quarter']).cash.agg(['sum','count']).reset_index()
    result['FIRE50-03:'+role]={'cash_by_year_quarter':[
        {'year':int(x.year),'quarter':int(x.quarter),'cash_cny':float(x['sum']),
         'events':int(x['count'])} for _,x in q.iterrows()],
         'total_paid_cny':float(ca.cash.sum()),'payment_events':int(len(ca))}
write_json(OUT/'target-diagnostics.json',result)
print('target and actual payment diagnostics written')

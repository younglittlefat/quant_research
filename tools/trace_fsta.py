"""Inspect a frozen FSTA decision through quotes, fills, positions and cash."""
import argparse
import json
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import Snapshot, RunStore, read_json, write_json, file_hash, json_value
from quant_research.lanes.fsta_definitions import LANE, POLICY

ROOT=Path(__file__).resolve().parents[1]


def trace(item,day,symbol,role='candidate',root=ROOT):
    date=pd.Timestamp(day)
    result_path=root/'artifacts/runs/fsta-round02'/LANE/'items'/item/'result.json'
    result=read_json(result_path)
    if role not in result['accounts']:raise ValueError('Unknown account role')
    account=result['accounts'][role]['account_id']
    store=RunStore(root/'artifacts/runs/fsta-round02/_accounts')
    if file_hash(store.root/'accounts'/account/'manifest.json')!=result['accounts'][role]['manifest_sha256']:
        raise ValueError('Account manifest differs from completed result')
    tables,_=store.load_account(account,result['accounts'][role]['identity'],required=True)
    snapshot=Snapshot(root/'artifacts/snapshots-fsta-v4/fsta')
    quotes=snapshot.table('prices');quotes=quotes[quotes.ts_code.eq(symbol)].copy()
    quotes.trade_date=pd.to_datetime(quotes.trade_date)
    q=quotes[quotes.trade_date.eq(date)]
    if len(q)!=1:raise ValueError('Expected one admitted instrument quote on requested session')
    repairs=snapshot.table('quote_repairs');suspensions=snapshot.table('suspensions');lifecycle=snapshot.table('lifecycle')
    daily=tables['daily_equity'];daily=daily.sort_values('trade_date')
    if not daily.trade_date.eq(date).any():raise ValueError('Date outside the account')
    orders=tables['trade_ledger'];holding=tables['holdings'];targets=tables['frozen_targets']
    symbol_orders=orders[orders.ts_code.eq(symbol)&orders.trade_date.le(date)]
    todays=symbol_orders[symbol_orders.trade_date.eq(date)]
    formation=(todays if len(todays) else symbol_orders).formation_date.max() if len(symbol_orders) else pd.NaT
    formation_rows=[]
    if pd.notna(formation):
        features=pd.read_parquet(root/'artifacts/fsta-preparation/design-preflight/formation_features.parquet')
        selected=features[features.ts_code.eq(symbol)&pd.to_datetime(features.formation_date).eq(formation)]
        formation_rows=selected.to_dict('records')
    target=targets[targets.ts_code.eq(symbol)&pd.to_datetime(targets.formation_date).eq(formation)]
    current=daily[daily.trade_date.eq(date)].iloc[0]
    previous=daily[daily.trade_date.lt(date)].tail(1)
    prior_cash=float(previous.cash_weight.iloc[0]*previous.nav.iloc[0]*POLICY['initial_cash']) if len(previous) else POLICY['initial_cash']
    cash=float(current.cash_weight*current.nav*POLICY['initial_cash'])
    day_orders=orders[orders.trade_date.eq(date)]
    flow=float(day_orders.fill_notional.sum()+day_orders.cost.sum())
    day_h=holding[holding.trade_date.eq(date)]
    receipt={'item':item,'role':role,'date':str(date.date()),'symbol':symbol,'account_id':account,
             'result_sha256':file_hash(result_path),'source_identity':snapshot.identity,
             'source_quote':q.to_dict('records'),
             'source_repair':repairs[repairs.ts_code.eq(symbol)&pd.to_datetime(repairs.trade_date).eq(date)].to_dict('records'),
             'source_suspension':suspensions[suspensions.ts_code.eq(symbol)&pd.to_datetime(suspensions.trade_date).eq(date)].to_dict('records'),
             'source_lifecycle':lifecycle[lifecycle.ts_code.eq(symbol)].to_dict('records'),'formation_date':formation,
             'formation_features':formation_rows,'frozen_target':target.to_dict('records'),
             'orders_on_day':todays.to_dict('records'),'latest_prior_order':symbol_orders.tail(1).to_dict('records'),
             'previous_instrument_holding':holding[holding.ts_code.eq(symbol)&holding.trade_date.lt(date)].tail(1).to_dict('records'),
             'instrument_holding':day_h[day_h.ts_code.eq(symbol)].to_dict('records'),
             'portfolio':current.to_dict(),'cash_trace':{'previous_cash_cny':prior_cash,'filled_notional_plus_cost_cny':flow,
                 'current_cash_cny':cash,'cash_residual_cny':cash-(prior_cash-flow),
                 'nav_residual_cny':cash+float(day_h.market_value.sum())-float(current.nav*POLICY['initial_cash'])},
             'interpretation':'Latest order formation is reported explicitly; a suspended mark is valuation only. Continuous adjusted units, not raw shares.'}
    if max(abs(receipt['cash_trace'][k]) for k in ['cash_residual_cny','nav_residual_cny'])>1e-5:
        raise ValueError('Trace failed accounting reconciliation')
    return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--item',required=True);p.add_argument('--date',required=True);p.add_argument('--symbol',required=True)
    p.add_argument('--role',default='candidate');p.add_argument('--output',type=Path)
    a=p.parse_args();value=trace(a.item,a.date,a.symbol,a.role)
    if a.output:write_json(a.output,value)
    print(json.dumps(json_value(value),ensure_ascii=False,indent=2))

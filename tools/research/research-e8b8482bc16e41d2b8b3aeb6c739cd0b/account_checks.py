"""Reconcile the tables returned by client.ps1 verify --tables and measure the funded accounts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.continuity.account_summary import trend_pnl
from quant_research.core.lookahead_diagnostics import c2_concentration, c3_margin_and_stress


def exposure_keys(root, eligible=None, packet_sha=None):
    events=json.loads((root/'split-rights/events.json').read_bytes())
    cash_symbols=['511660.SH','511770.SH','511800.SH']
    masks = (eligible[cash_symbols] if eligible is not None and packet_sha == events['parent_source_sha256']
             else pd.read_parquet(root/'eligible.parquet',columns=cash_symbols))
    with ZipFile(CentralStore().resolve(events['parent_source_sha256'])) as source:
        funds=json.loads(source.read('directory.json'))
    delisted={x['ts_code'] for x in funds if x.get('delist_date') and x['delist_date']<='20261207'}
    def key(s,d):
        return s,str(pd.Timestamp(d).date())
    groups={'missing_limit':{key('159657.SZ',d) for d in pd.date_range('2023-03-13','2023-03-17')},
            'unexplained_factor':{key(*v.rsplit('-',1)) for v in events['no_matched_notice']},
            'split_record':{key(r['symbol'],r['record_date']) for r in events['events']},
            'split_effective':{key(r['symbol'],r['first_observed_post_record_open']) for r in events['events']},
            'money_name_eligible':{key(s,d) for s in cash_symbols for d in masks.index[masks[s]]}}
    return delisted,groups


def measure(receipt,root=None, *, table_reader=None, exposure=None, direct_comparisons=True):
    result, returns = {}, {}
    delisted,groups = exposure if exposure is not None else (exposure_keys(root) if root is not None else (set(),{}))
    for account in receipt['accounts']:
        refs = {row['name']:row for row in account['tables']}
        def read(name):
            if table_reader is not None:
                return table_reader(account, name)
            ref = refs[name+'.parquet']
            path = Path(ref['path'])
            if sha256(path.read_bytes()).hexdigest() != ref['sha256']:
                raise ValueError(f'changed service table {name}')
            return pd.read_parquet(path)

        ledger, fills, positions = read('daily_account'), read('fills'), read('positions')
        equity = read('daily_equity')
        dates = pd.DatetimeIndex(ledger.trade_date)
        nav = ledger.reported_nav.to_numpy()
        series = pd.Series(equity.daily_return.to_numpy(dtype=float),index=dates)
        if nav[0] != 100000. or not dates.is_monotonic_increasing or not dates.is_unique:
            raise ValueError('independent opening balance or calendar differs')
        if not dates.equals(pd.DatetimeIndex(equity.trade_date)) or not np.allclose(
                nav/np.r_[100000.,nav[:-1]]-1,series,rtol=0,atol=1e-12):
            raise ValueError('funded return table differs')
        traded = fills[fills.fill_quantity.ne(0)]
        notional = traded.groupby('trade_date').fill_notional.sum().reindex(ledger.trade_date,fill_value=0)
        fees = traded.groupby('trade_date').cost.sum().reindex(ledger.trade_date,fill_value=0)
        marks = positions.groupby('trade_date').market_value.sum().reindex(ledger.trade_date,fill_value=0)
        for actual,expected in ((ledger.cash_after,ledger.cash_before-ledger.signed_fill_notional-ledger.cost+ledger.settlement_cashflow),
                                (ledger.reported_nav,ledger.cash_after+ledger.market_value+ledger.receivables),
                                (ledger.signed_fill_notional,notional),(ledger.cost,fees),(ledger.market_value,marks)):
            if not np.allclose(np.asarray(actual,dtype=float),np.asarray(expected,dtype=float),rtol=0,atol=1e-6):
                raise ValueError('cash, fills or marked holdings differ')
        role,scenario = account['role'],account['scenario']
        returns[role,scenario] = series
        drawdown = nav/np.maximum.accumulate(nav)-1
        cal_years = (dates[-1]-dates[0]).days / 365.25
        volatility = float(series.std(ddof=1)*np.sqrt(252))
        amounts = traded.groupby('trade_date').fill_notional.apply(lambda x:x.abs().sum())
        turnover = float((amounts.reindex(ledger.trade_date,fill_value=0).to_numpy()/np.r_[100000.,nav[:-1]]).sum())
        result[role+'/'+scenario] = dict(sessions=len(dates),start=str(dates[0].date()),end=str(dates[-1].date()),
            initial_cash=100000.,last_nav=float(nav[-1]),total_return=float(nav[-1]/100000.-1),
            calendar_cagr=float((nav[-1]/100000.)**(1/cal_years)-1),
            session_annual=float((nav[-1]/100000.)**(252/len(dates))-1),
            max_drawdown=float(drawdown.min()),volatility=volatility,
            sharpe=float(series.mean()*252/volatility) if volatility else None,
            gross_two_way_turnover_per_calendar_year=turnover/cal_years,
            fees=float(traded.cost.sum()),slippage=float(traded.slippage_cost.sum()),
            filled=len(traded),submitted=len(fills),reasons=fills.reason.value_counts().to_dict())
        entry=result[role+'/'+scenario]
        held=positions[positions.position_before.ne(0) | positions.position_after.ne(0)]
        def keys(frame):
            return set(zip(frame.ts_code,frame.trade_date.astype(str)))
        held_at,filled_at=keys(held),keys(traded)
        entry['exceptions']={name:dict(held=sorted(held_at & matches),filled=sorted(filled_at & matches))
                             for name,matches in groups.items()}
        entry['delisted_ever']=dict(held=sorted(set(held.ts_code)&delisted),
                                    filled=sorted(set(traded.ts_code)&delisted))
        if scenario=='normal':
            pnl=trend_pnl(dict(daily_account=ledger,fills=fills,positions=positions,
                               corporate_actions=read('corporate_actions'),execution_contract=read('execution_contract')))
            yearly=pnl.sum(axis=1).groupby(dates.year).sum()
            entry['asset_pnl']=pnl.sum().to_dict()
            entry['year_pnl']={str(y):v for y,v in yearly.items()}
            entry['C2']=c2_concentration(entry['asset_pnl'],entry['year_pnl'])
            entry['mean_gross_exposure']=float((ledger.market_value/ledger.reported_nav).mean())
    contrasts = {}
    for role,scenario in returns:
        if direct_comparisons and scenario == 'normal' and (role+'-control', scenario) in returns:
            contrasts[role] = c3_margin_and_stress(returns[role,scenario],returns[role+'-control',scenario],
                                                   block_length=20,resamples=1000,seed=1964053)
    return dict(run_id=receipt['run_id'],artifact=receipt['artifact'],metrics=result,direct_c3=contrasts)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('receipt',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--task-root',type=Path)
    args = cli.parse_args()
    result = measure(json.loads(args.receipt.read_bytes()),args.task_root)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf8')

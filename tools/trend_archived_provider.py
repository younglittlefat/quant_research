"""Pinned v2 Base recovery adapter, restricted to its two original cost paths.

This adapter restores original orders and balances, not a target-weight proxy.
It deliberately refuses T+2: that requires rerunning the stateful production
rule with changed fills, and cannot be obtained by shifting an archived NAV.
"""
from pathlib import Path
import math

import pandas as pd

from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require, verify_ref


class ArchivedTrendAccount:
    lane = 'trend_following'
    is_fire = False
    initial_cash = 10000.
    computation_dependencies = ()

    def __init__(self, config, workspace):
        self.workspace = workspace
        self.config = config
        self.sources = {'deployed_trend_v2': config['source_identity']}
        self.events = read_json(verify_ref(config['events_ref'], workspace))

    def tables(self, variant):
        return {name: pd.read_parquet(verify_ref(ref, self.workspace))
                for name, ref in self.config['accounts'][variant].items()}

    def preflight(self, targets, details):
        require(targets.index.is_unique and targets.index.is_monotonic_increasing,
                'archived Base calendar changed')
        return {'status': 'passed', 'scope': 'original v2 Base normal and double-slippage recovery only',
                'candidate_data_admitted': False, 'delay_stress_admitted': False}

    def audit(self, tables, targets, cost=1.):
        daily, fills, positions = (tables[n] for n in ['daily_account', 'fills', 'positions'])
        require(cost in [1., 2.], 'unsupported archived cost path')
        require(daily.trade_date.is_unique and daily.trade_date.is_monotonic_increasing,
                'invalid archived account calendar')
        days = daily.trade_date.astype(str).tolist()
        following = dict(zip(days[:-1], days[1:]))
        units, history, entitlements = {}, {}, {}
        cash = self.initial_cash
        max_error = 0.
        slippage = 5.*cost/10000
        by_day = {str(d): f for d, f in fills.groupby('trade_date')}
        marked = {str(d): f for d, f in positions.groupby('trade_date')}
        for row in daily.itertuples():
            day = str(row.trade_date)
            for event in self.events:
                symbol = event['symbol']
                key = symbol+'_'+event['ex_date']
                if event['kind'] == 'split' and event['ex_date'] == day and day != days[0]:
                    q = units.get(symbol, 0)*event['share_ratio']
                    units[symbol] = math.ceil(q) if event['rounding'] == 'ceil' else math.floor(q)
                if event['kind'] == 'cash_dividend' and event['ex_date'] == day:
                    entitlements[key] = history.get(event['record_date'], {}).get(symbol, 0)*event['cash_per_share']
                if event['kind'] == 'cash_dividend' and event['pay_date'] == day:
                    cash += entitlements.get(key, 0.)
            for fill in by_day.get(day, pd.DataFrame()).itertuples():
                require(following.get(str(fill.formation_date)) == day, 'archived execution lag changed')
                require(fill.requested_quantity == fill.fill_quantity+fill.cancelled_quantity,
                        'archived order quantities do not reconcile')
                sign = 1 if fill.side == 'buy' else -1
                require(abs(fill.execution_price-fill.open*(1+sign*slippage)) <= 1e-9,
                        'archived slippage changed')
                fee = max(5., abs(fill.fill_quantity*fill.execution_price)*.0003) if fill.fill_quantity else 0.
                require(abs(fill.cost-fee) <= 1e-9, 'archived minimum commission changed')
                require(abs(fill.fill_notional-fill.fill_quantity*fill.execution_price) <= 1e-8,
                        'archived fill notional changed')
                if fill.fill_quantity > 0:
                    require(fill.fill_quantity % 100 == 0, 'archived buy is not an integer lot')
                cash -= fill.fill_notional+fee
                units[fill.ts_code] = units.get(fill.ts_code, 0)+int(fill.fill_quantity)
            day_positions = marked.get(day, pd.DataFrame())
            actual = {r.ts_code: int(r.position_after) for r in day_positions.itertuples() if r.position_after}
            require({s: q for s, q in units.items() if q} == actual, 'archived positions changed')
            mv = sum(units.get(r.ts_code, 0)*r.close for r in day_positions.itertuples())
            due = sum(entitlements.get(e['symbol']+'_'+e['ex_date'], 0.) for e in self.events
                      if e['kind'] == 'cash_dividend' and e['ex_date'] <= day < e['pay_date'])
            max_error = max(max_error, abs(cash-row.cash_after), abs(due-row.receivables),
                            abs(cash+mv+due-row.reported_nav))
            require(cash >= -1e-8 and all(q >= 0 for q in units.values()), 'archived borrowing or short position')
            history[day] = dict(units)
        require(max_error <= .01, 'archived cash/NAV reconciliation failed', max_error=max_error)
        derived = daily.reported_nav.pct_change().fillna(0).to_numpy()
        require((abs(derived-tables['daily_equity'].daily_return.to_numpy()) <= 1e-12).all(),
                'archived return projection changed')
        return {'status': 'passed', 'scope': 'original Base account recovery',
                'rows': len(daily), 'orders': len(fills), 'max_cash_nav_error': max_error,
                'candidate_qualification': False}

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        require(delay == 1 and not withdrawal, 'archived Base requires original T+1 and no withdrawals; rerun production rule for T+2')
        require(cost in [1., 2.], 'unsupported archived cost path')
        tables = self.tables('normal' if cost == 1 else 'cost')
        daily = tables['daily_account']
        tables['daily_equity'] = pd.DataFrame({'trade_date': pd.to_datetime(daily.trade_date),
            'equity': daily.reported_nav, 'daily_return': daily.reported_nav.pct_change().fillna(0)})
        return tables, self.audit(tables, targets, cost)


def prepare(request):
    config = request['config']
    require(request['lane'] == 'trend_following' and request['execution']['initial_cash'] == 10000.,
            'archived Base lane or capital changed')
    require(request['window'] == {'start': '2020-08-13', 'end': '2026-09-08'},
            'archived bridge only supports original continuous cohort and empty start')
    adapter = ArchivedTrendAccount(config, request['workspace'])
    tables = adapter.tables('normal')
    sessions = pd.DatetimeIndex(pd.to_datetime(tables['daily_account'].trade_date))
    target = tables['targets'].pivot(index='formation_date', columns='ts_code', values='target_weight')
    target.index = pd.to_datetime(target.index)
    target = target.reindex(sessions).fillna(0)
    require(set(target.columns) <= set(request['constraints']['assets']), 'Base assets leave mandate')
    receipt = pd.DataFrame({'formation_date': sessions, 'origin': 'original_production_account_path'})
    return {'adapter': adapter, 'targets': target, 'details': {'receipt': receipt, 'decisions': sessions[:-1]},
            'sessions': sessions}


def qualify(request):
    return {'checks': {k: False for k in ['point_in_time', 'execution', 'capacity', 'risk_exposure',
                                        'negative_controls', 'switching']},
            'limitations': ['Original Base recovery is not candidate qualification.',
                'Current deployment parity, all execution variants, candidate source availability, future confirmation and shadow evidence require separate verification.']}

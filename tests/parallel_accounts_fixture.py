"""A tiny account adapter for parallel account tests; spawned workers import this module."""
import pandas as pd


class TinyAdapter:
    lane = 'fixture'
    is_fire = False

    def __init__(self, initial_cash=100.0):
        self.initial_cash = initial_cash
        self.sources = {'prices': 'fixture-prices-v1'}

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        days = pd.date_range('2024-01-01', periods=6, freq='D')
        nav = [self.initial_cash*(1+0.01*cost*i)+0.1*delay for i in range(6)]
        frame = pd.DataFrame({'trade_date': days, 'nav': nav})
        frame['daily_return'] = frame.nav.pct_change().fillna(0.0)
        return {'daily_equity': frame}, {'status': 'passed', 'rows': len(frame)}

    def audit(self, tables, targets, cost):
        return {'status': 'passed', 'rows': len(tables['daily_equity'])}


def init(initial_cash):
    from quant_research import runner
    runner._ACCOUNT_WORKER['adapter'] = TinyAdapter(initial_cash)

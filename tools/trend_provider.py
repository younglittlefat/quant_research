"""Frozen trend account bridge for stateful Base and declared target policies.

The native Base's planning frame is deliberately empty: its actual targets,
orders and portfolio inputs are in the audited account, not known beforehand.
"""
import json
from pathlib import Path
from types import ModuleType

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.core.experiment import canonical_hash
from quant_research.lanes.capital import initial_cash_for


def load_account_engine(reference, workspace):
    path = verify_ref(reference, workspace)
    module = ModuleType('_trend_account_'+reference['sha256'])
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module


class TrendAccount:
    lane = 'trend_following'
    is_fire = False
    computation_dependencies = ()

    def __init__(self, request):
        self.workspace = request['workspace']
        self.config = request['config']
        self.request = request
        self.initial_cash = initial_cash_for('trend_following',request['execution']['initial_cash'])
        gate = read_json(verify_ref(self.config['admission_ref'], self.workspace))
        require(gate['status'] == 'passed' and gate['source_gate_before_candidate_design'],
                'source and executable-data admission must precede strategy design')
        require(gate.get('initial_cash')==self.initial_cash, 'capital differs from the execution admission')
        self.runtime = read_json(verify_ref(gate['runtime_ref'], self.workspace))
        self.sources = {name: ref['sha256'] for name, ref in self.runtime['sources'].items()}
        self.sources['native_runtime'] = gate['runtime_ref']['sha256']
        self.quotes = pd.read_parquet(verify_ref(self.runtime['sources']['quotes'], self.workspace))
        self.quotes = self.quotes[self.quotes.source_admitted].copy()
        self.quotes['trade_date'] = pd.to_datetime(self.quotes.trade_date)
        self.assets = list(request['constraints']['assets'])
        require(set(self.assets) <= set(gate['ready_symbols']), 'requested assets were not admitted')
        self.quotes = self.quotes[self.quotes.ts_code.isin(self.assets)]
        self.events = read_json(verify_ref(self.runtime['sources']['events'], self.workspace))
        self.events = [e for e in self.events if e['symbol'] in set(self.assets)]
        self.sessions = pd.DatetimeIndex(pd.to_datetime(self.runtime['dates']))
        require(request['window'] == {'start': str(self.sessions[0].date()), 'end': str(self.sessions[-1].date())},
                'this frozen historical bridge requires its complete empty-start window; no account slicing')
        self.engine = load_account_engine(self.config['account_code_ref'], self.workspace)
        require(self.config['account_code_ref'] in gate['account_code_refs'], 'account code was not execution-admitted')
        self.session = {'calendar': pd.DataFrame({'trade_date': self.sessions}),
            'quotes': self.sources['quotes'], 'events': self.sources['events'],
            'initial_positions': {}, 'initial_cash': self.initial_cash}
        self.mode = self.config.get('mode', 'native')
        require(self.mode in ('native', 'weights'), 'unknown trend decision mode')

    def preflight(self, targets, details):
        require(targets.index.equals(self.sessions), 'target calendar differs from admitted sessions')
        if self.mode == 'native':
            require(len(targets.columns) == 0 and details.get('decision_mode') == 'stateful_native',
                    'native Base cannot pretend to have predetermined target weights')
        else:
            require(set(targets.columns) <= set(self.assets), 'target assets leave admitted scope')
            values = targets.to_numpy(float)
            require(np.isfinite(values).all() and (values >= 0).all(), 'invalid target weights')
            require((values.sum(axis=1) <= 1.+1e-9).all(), 'target gross exceeds cash account')
            active = targets.stack()
            active = active[active > 0]
            available = set(zip(self.quotes.trade_date, self.quotes.ts_code))
            require(set(active.index) <= available, 'positive target lacks actual formation price')
        return {'status': 'passed', 'decision_mode': details['decision_mode'],
            'source_gate': self.config['admission_ref']['sha256'], 'native_full_account_constraints_audited': True}

    def audit(self, tables, targets, cost=1.):
        require(set(tables['targets'].ts_code) <= set(self.assets), 'realized targets leave mandate')
        require(pd.DatetimeIndex(pd.to_datetime(tables['daily_account'].trade_date)).equals(self.sessions),
                'account calendar differs from admitted request')
        if len(targets.columns):
            expected = targets.iloc[:-1].stack()
            actual = tables['targets'].copy()
            actual['formation_date'] = pd.to_datetime(actual.formation_date)
            actual = actual.set_index(['formation_date', 'ts_code']).target_weight
            require(set(actual.index) == set(expected.index), 'account targets differ from frozen policy')
            np.testing.assert_allclose(actual.sort_index().to_numpy(float), expected.sort_index().to_numpy(float), rtol=0, atol=1e-12)
        return self.engine.audit(tables, self.quotes, self.events, cost=cost, initial_cash=self.initial_cash)

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        require(not withdrawal and delay in (1, 2) and cost in (1., 2.), 'execution leaves admitted variants')
        if self.mode == 'native':
            name = 'delay' if delay == 2 else ('cost' if cost == 2. else 'normal')
            require(not (delay == 2 and cost == 2.), 'combined untested stress path is unavailable')
            tables = {name: pd.read_parquet(verify_ref(reference, self.workspace))
                      for name, reference in self.config['base_accounts'][name].items()}
            require(tables['execution_contract'].iloc[0].delay == delay and
                    tables['execution_contract'].iloc[0].cost == cost, 'cached native execution variant differs')
            return tables, self.audit(tables, targets, cost)
        lookup = self.quotes.set_index(['trade_date', 'ts_code'])
        rebalance = set(pd.DatetimeIndex(details['decisions']))
        def decide(day, portfolio):
            timestamp = pd.Timestamp(day)
            weights = targets.loc[timestamp]
            # Preserve every declared numerical weight, including cash-policy
            # zeros. The complete target grid makes the independent comparison
            # exact and avoids an untyped, empty target column.
            target_positions = {s: {'target_weight': float(w)} for s, w in weights.items()}
            orders = []
            if timestamp in rebalance:
                for symbol in sorted(set(target_positions) | set(portfolio['holdings'])):
                    old = int(portfolio['holdings'].get(symbol, {}).get('shares', 0))
                    weight = float(weights.get(symbol, 0.))
                    if weight == 0. and old == 0:
                        continue
                    quote = lookup.loc[(timestamp, symbol)]
                    raw_close = float(quote.close)
                    wanted = int(weight*portfolio['total_value']/raw_close//100)*100
                    delta = wanted-old
                    forced_exit = weight == 0. and old > 0
                    if delta and (forced_exit or abs(delta)*raw_close >= 500.):
                        orders.append({'symbol': symbol, 'action': 'buy' if delta > 0 else 'sell',
                                       'shares': abs(delta), 'reason': 'target_exit' if forced_exit else 'declared_rebalance'})
            return {'orders': orders, 'target_portfolio': {'target_positions': target_positions},
                    'decision_model': 'declared_close_target_policy', 'decision_date': day}
        tables, _ = self.engine.replay(self.quotes, self.events,
            self.sessions.strftime('%Y-%m-%d').tolist(), decide, cost=cost, delay=delay, initial_cash=self.initial_cash)
        return tables, self.audit(tables, targets, cost)


def assemble(request, targets=None, decision_dates=None):
    adapter = TrendAccount(request)
    if adapter.mode == 'native':
        require(targets is None and decision_dates is None, 'native Base must retain actual stateful decisions')
        targets = pd.DataFrame(index=adapter.sessions)
        decisions = adapter.sessions[:-1]
        mode = 'stateful_native'
    else:
        require(targets is not None and decision_dates is not None, 'target policy lacks frozen formations')
        targets = targets.reindex(adapter.sessions)
        decisions = pd.DatetimeIndex(decision_dates)
        require(set(decisions) <= set(adapter.sessions[:-1]), 'formation dates leave evaluation window')
        mode = 'declared_target_policy'
    details = {'decisions': decisions, 'decision_mode': mode,
        'receipt': pd.DataFrame({'formation_date': adapter.sessions,
            'decision_mode': mode, 'policy_config_sha256': canonical_hash(request['config']),
            'source_gate_sha256': request['config']['admission_ref']['sha256']})}
    return {'adapter': adapter, 'targets': targets, 'details': details, 'sessions': adapter.sessions}


def prepare(request):
    return assemble(request)

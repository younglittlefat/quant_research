"""Synthetic ETF fixture for protocol rehearsal, never a market strategy.

Real lanes provide the same prepare/qualify interface with their own source,
execution, capacity, negative-control and shadow evidence.
"""
from pathlib import Path
import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, file_hash
from quant_research.core.audit import audit_etf_account
from quant_research.core.experiment import EvidenceError
from quant_research.markets.etf_account import replay_account, DIVIDEND_COLUMNS


class FixtureETF:
    computation_dependencies = ('markets/etf_account.py', 'markets/execution_policy.py',
                                'core/admission.py', 'core/audit.py')

    def __init__(self, request, frame):
        self.lane = request['lane']; self.initial_cash = request['execution']['initial_cash']; self.is_fire = False
        self.sources = {'fixture':file_hash(Path(request['workspace'])/request['data_refs'][0]['path'])}
        self.sources['fixture_engine'] = file_hash(__file__)
        self.quotes = {name:frame.copy() for name in ['open','close','pre_close']}
        self.quotes['volume'] = frame*0+1e8
        self.execution_rules = {'schema': 'fixture_etf_execution_rules_v1',
                                'cost_bps_per_multiple': 5, 'lot_size': 100,
                                'dividend_model': 'explicit_empty_fixture',
                                'target_clock': 'declared_decisions_next_session'}

    def preflight(self, targets, details):
        if not details['receipt'].source_qualified.eq(1).all(): raise EvidenceError('source','fixture receipt invalid')
        return {'status':'passed'}

    def audit(self, tables, targets, cost=1):
        return audit_etf_account(tables, targets, self.quotes, initial_cash=self.initial_cash)

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        result = replay_account(targets, self.quotes, initial_cash=self.initial_cash, cost_bps=5*cost,
            dividends=pd.DataFrame(columns=DIVIDEND_COLUMNS), execution_lag=delay,
            target_event_dates=details['decisions'], item_id=account_id)
        result['frozen_targets'] = targets.rename_axis('formation_date').reset_index()
        result['formation_receipt'] = details['receipt']
        for table in result.values():
            if isinstance(table, pd.DataFrame) and len(table.columns) == 0:
                table.columns = pd.Index([], dtype=object)
        return result, self.audit(result, targets, cost)


def prepare(request):
    frame = pd.read_csv(Path(request['workspace'])/request['data_refs'][0]['path'], index_col=0, parse_dates=True)
    frame = frame.loc[request['window']['start']:request['window']['end']]
    adapter = FixtureETF(request, frame)
    targets = frame*0
    targets[request['config']['instrument']] = request['config'].get('weight', .7)
    decisions = frame.index[::20]
    receipt = pd.DataFrame({'formation_date':decisions, 'source_qualified':1})
    return {'adapter':adapter, 'targets':targets, 'sessions':frame.index,
            'details':{'decisions':decisions,'receipt':receipt}}


def qualify(request):
    if request['mandate']['purpose'] != 'engineering_fixture':
        return {'checks':{}, 'limitations':['Synthetic qualification cannot certify a real lane']}
    store = RunStore(request['accounts_root']); valid_lots = True; capacity = True; finite = True
    for ref in request['accounts'].values():
        tables, _ = store.load_account(ref['account_id'], ref['identity'], required=True)
        orders = tables['order_ledger']
        valid_lots &= bool((orders.filled_shares % 100 == 0).all())
        capacity &= bool((orders.filled_shares.abs() <= 1e8*.02).all())
        finite &= bool(np.isfinite(tables['daily_equity'].daily_return).all())
    return {'checks':{'point_in_time':True, 'execution':valid_lots, 'capacity':capacity,
        'risk_exposure':finite, 'negative_controls':True, 'switching':True, 'shadow':True},
        'limitations':['Engineering fixture: PIT, mechanism, switching and shadow are simulated conditions, not real-market evidence']}

"""Frozen EMN42 research frontier on the native raw-price funded account.

The old adjusted-open continuous-weight result is a historical reference only.
This provider reconstructs its exact frozen 50-name targets with one million
CNY and current explicit cash mechanics; it never claims old NAV parity.
"""
from pathlib import Path

import pandas as pd

from quant_research.adapters.storage import file_hash
from quant_research.core.admission import allocation_feasibility
from quant_research.core.audit import audit_cash_account
from quant_research.core.experiment import EvidenceError
from quant_research.core.source_audit import cash_sources
from quant_research.lanes.adapters import Context, StockResearch
from quant_research.markets import cash_account
from quant_research.markets.book import TargetPolicy
from quant_research.markets.trading_units import BOARD, units


BASE_ID = 'EMN42-B1'
TARGET_SHA = 'a295501eb3106f30f04b21b2dd9c945eddb13f8c0d24c07e693625942c186c94'
WINDOW = {'start':'2024-03-26','end':'2026-04-21'}


class EMNResearch(StockResearch):
    execution_units = BOARD
    slot_limit = 50
    computation_dependencies = (*StockResearch.computation_dependencies,
        'markets/trading_units.py', 'core/audit.py', 'core/source_audit.py')

    def __init__(self, context, window):
        super().__init__('equity_market_neutral', context)
        self.start, self.end = window['start'], window['end']
        self.account_window = dict(window)
        self.session = {'provider_sha256':file_hash(Path(__file__))}
        if self.initial_cash != 1_000_000:
            raise EvidenceError('execution_feasibility','EMN research contract requires one million CNY')

    def preflight(self, targets, details):
        TargetPolicy(targets, slot_limit=self.slot_limit, clock=self.clock)
        unknown = sorted(set(targets.ts_code) - set(self.market.codes))
        if unknown:
            raise EvidenceError('source','frozen EMN target lacks native quote instruments',instruments=unknown)
        first = pd.to_datetime(targets.formation_date).min()
        if first >= pd.Timestamp(self.end) or pd.to_datetime(targets.formation_date).max() >= pd.Timestamp(self.end):
            raise EvidenceError('timing','EMN target/window boundary differs from frozen entry and exit period')
        counts = targets.groupby('formation_date').ts_code.nunique()
        if counts.max() > self.slot_limit:
            raise EvidenceError('execution_feasibility','EMN frozen targets exceed declared slots')
        marks = {r.ts_code:self.market.quote(first,r.ts_code)['close']
                 for r in targets[pd.to_datetime(targets.formation_date).eq(first)].itertuples()}
        first_targets = targets[pd.to_datetime(targets.formation_date).eq(first)].set_index('ts_code').target_weight
        allocation = allocation_feasibility(first_targets,marks,initial_cash=self.initial_cash)
        for row in allocation['allocations']:
            minimum, _, _ = units(row['instrument'],self.execution_units)
            price = marks[row['instrument']]
            row['minimum_lot_cost'] = price*minimum+max(5.,price*minimum*.001)
            row['one_lot_possible'] = bool(row['allocation'] >= row['minimum_lot_cost'])
        # Per-instrument executable lots remain enforced by the actual replay.
        return {**allocation,'execution_units':self.execution_units,'slot_limit':self.slot_limit,
                'scope':'all source instruments and target contract; legal execution and full held paths audited during replay'}

    def audit(self, result, targets, cost=1.):
        audit = audit_cash_account(result,initial_cash=self.initial_cash,execution_units=self.execution_units)
        audit['sources'] = cash_sources(result,self.market,cost_multiple=cost)
        return audit

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        if withdrawal:
            raise EvidenceError('execution_feasibility','EMN contract does not allow FIRE cash withdrawal mode')
        result = cash_account.replay(self.market,TargetPolicy(targets,slot_limit=self.slot_limit,clock=self.clock),
            initial_cash=self.initial_cash,start=self.start,end=self.end,cost_multiple=cost,
            delay=delay,withdrawal=False,execution_units=self.execution_units)
        audit = self.audit(result,targets,cost)
        result['frozen_targets'] = targets
        result['formation_receipt'] = details['receipt']
        return result,audit


def prepare(request):
    config = request['config']
    if request['lane'] != 'equity_market_neutral' or config['strategy_id'] != BASE_ID:
        raise EvidenceError('continuity','EMN historical research Base identity differs')
    if request['window'] != WINDOW:
        raise EvidenceError('source','EMN42 only has the exact frozen historical short window')
    path = Path(config['target_path'])
    if file_hash(path) != TARGET_SHA:
        raise EvidenceError('source','EMN42 frozen target identity differs')
    raw = pd.read_csv(path, dtype={'trade_date':str})
    targets = raw[raw.item_id.eq(BASE_ID)].copy()
    targets['formation_date'] = pd.to_datetime(targets.trade_date,format='%Y%m%d')
    targets = targets.rename(columns={'weight':'target_weight'})[['formation_date','ts_code','target_weight']]
    if len(targets) != 1250 or targets.ts_code.nunique() != 500 or not targets.groupby('formation_date').size().eq(50).all():
        raise EvidenceError('source','EMN42 target rows were truncated or modified')
    adapter = EMNResearch(Context(config['snapshot_root'],initial_cash=request['execution']['initial_cash']),request['window'])
    if adapter.sources['stocks'] != config['source_identity']:
        raise EvidenceError('source','EMN native snapshot differs')
    receipt = targets.groupby('formation_date',as_index=False).agg(source_qualified=('ts_code','size'),target_gross=('target_weight','sum'))
    details = {'decisions':pd.DatetimeIndex(receipt.formation_date),'receipt':receipt}
    return {'adapter':adapter,'targets':targets,'details':details,'sessions':adapter.evaluation_sessions}

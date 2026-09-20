"""Explicit theoretical initial Treasury buy/hold; never an executable Base."""
import math

import pandas as pd

from .fire_reference import FIREReference
from ..core.audit import audit_cash_account
from ..core.experiment import EvidenceError
from ..core.source_audit import cash_sources
from ..markets import cash_account


CODE = '511010.SH'
STRATEGY_ID = '511010_theoretical_initial_buy_hold_v1'
LIQUIDITY_MODE = 'theoretical_treasury'


class EntryHold:
    slot_limit = 1

    def __init__(self, clock):
        self.clock, self.started = clock, False

    def requests(self, formation, day, quantities):
        self.clock.check_execution(formation, day)
        if self.started:
            return {}
        self.started = True
        return {CODE: {'target_weight': 1., 'reason': 'theoretical_initial_buy_hold', 'priority': 0}}

    def on_fill(self, *_):
        pass


class TheoreticalTreasuryReference(FIREReference):
    computation_dependencies = FIREReference.computation_dependencies + (
        'lanes/treasury_reference.py', 'core/source_audit.py')

    def __init__(self, context, *, start, end, definition_sha256):
        super().__init__(context, start=start, end=end, required_instruments=(CODE,))
        if not isinstance(definition_sha256, str) or len(definition_sha256) != 64:
            raise ValueError('frozen theoretical Treasury definition SHA required')
        self.session.update(strategy_id=STRATEGY_ID, definition_sha256=definition_sha256,
                            policy='theoretical_initial_buy_hold_dividends_cash_v1',
                            liquidity_mode=LIQUIDITY_MODE, executable=False)

    def base_targets(self):
        day = self.market.prior_session(self.evaluation_sessions[0], delay=2)
        targets = pd.DataFrame([{'formation_date': day, 'ts_code': CODE, 'target_weight': 1.}])
        receipt = pd.DataFrame([{'formation_date': day, 'source_qualified': 1, 'target_gross': 1.,
                                 'policy': 'theoretical_initial_buy_hold_no_dividend_reinvestment'}])
        return targets, {'decisions': pd.DatetimeIndex([day]), 'receipt': receipt}

    def entry_quantity(self, cost, withdrawal):
        day = self.evaluation_sessions[0]
        quote = self.market.quote(day, CODE)
        reason = self.market.execution_block(day, CODE, quote)
        if reason:
            raise EvidenceError('execution', 'theoretical Treasury first session unavailable', reason=reason)
        price = quote['open']
        budget = self.initial_cash * (.92 if withdrawal else 1.)
        target = math.floor(budget / price / 100) * 100
        while target and target * price + cash_account.transaction_cost(target * price, day, False, False, cost) > budget + 1e-8:
            target -= 100
        return target

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        required = self.entry_quantity(cost, withdrawal)
        result = cash_account.replay(self.market, EntryHold(self.clock), initial_cash=self.initial_cash,
            start=self.start, end=self.end, cost_multiple=cost, delay=delay, withdrawal=withdrawal,
            execution_units=self.execution_units, liquidity_mode=LIQUIDITY_MODE)
        first = result['orders'].iloc[0]
        if required <= 0 or first.fill_quantity != required:
            raise EvidenceError('execution', 'theoretical Treasury initial fill differs from full affordable entry',
                                expected=required, actual=first.fill_quantity)
        audit = self.audit(result, targets, cost)
        for table in result.values():
            if isinstance(table, pd.DataFrame) and not len(table.columns):
                table.columns = pd.Index([], dtype='object')
        result['frozen_targets'], result['formation_receipt'] = targets, details['receipt']
        return result, audit

    def audit(self, result, targets, cost=1.):
        audit = audit_cash_account(result, initial_cash=self.initial_cash, execution_units=self.execution_units)
        audit['sources'] = cash_sources(result, self.market, cost_multiple=cost, liquidity_mode=LIQUIDITY_MODE)
        if not result['positions'].position_after.gt(0).any():
            raise EvidenceError('execution', 'theoretical Treasury reference never held its ETF')
        return audit

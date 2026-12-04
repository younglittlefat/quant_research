"""FIRE frozen daily targets on the original raw-price cash market.

This adapter recovers the deployed Base's carry and daily drift semantics. It
does not substitute the stock-feature campaign's formation-only policy.
"""
from bisect import bisect_right

import pandas as pd

from quant_research.adapters.market_inputs import load_fire_market
from quant_research.core.admission import DecisionClock, allocation_feasibility
from quant_research.core.audit import audit_cash_account
from quant_research.core.experiment import EvidenceError
from quant_research.core.source_audit import cash_sources
from quant_research.markets import cash_account
from quant_research.markets.book import TargetPolicy


class DailyCarryPolicy(TargetPolicy):
    """Original DeployedBasePolicy: latest known target, rebalanced each day."""
    def __init__(self, targets, *, clock=None):
        super().__init__(targets, clock=clock)
        self.dates = sorted(self.groups)
        self._weights = {}

    def requests(self, formation, day, quantities):
        next_date = bisect_right(self.dates, formation)
        if not next_date:
            raise EvidenceError('timing', 'FIRE Base lacks a target known before cohort entry', day=str(day))
        self.clock.check_execution(formation, day)
        source_day = self.dates[next_date-1]
        if source_day not in self._weights:
            group = self.groups[source_day]
            self._weights[source_day] = dict(zip(group.ts_code, group.target_weight))
        targets = self._weights[source_day]
        return {code: {'target_weight': targets.get(code, 0.),
                       'reason': 'exact_base_daily_target', 'priority': -targets.get(code, 0.)}
                for code in set(quantities) | set(targets)}


class FIREReference:
    account_tables = ('daily_equity', 'orders', 'positions', 'corporate_actions',
                      'tax_ledger', 'accounting', 'targets', 'frozen_targets', 'formation_receipt')
    computation_dependencies = ('lanes/fire_reference.py', 'lanes/capital.py', 'data/fire_backtest.json',
                                'adapters/market_inputs.py', 'markets/cash_account.py', 'markets/book.py',
                                'markets/execution_policy.py', 'markets/trading_units.py', 'core/admission.py')

    def __init__(self, context, *, start, end, required_instruments=('511010.SH', '511260.SH')):
        self.lane = 'bank_fire_cashflow'
        self.is_fire = True
        self.execution_units = 'a_share_board_v1'
        self.context = context
        self.initial_cash = context.capital_for(self.lane)
        self.start, self.end = str(start), str(end)
        self.clock = DecisionClock()
        self.share_exchange = None
        self.snapshot = context.snapshot('fire')
        self.market = context.get('native_fire_market', lambda: load_fire_market(self.snapshot))
        self.sources = {'fire': self.snapshot.identity}
        self.required_instruments = tuple(required_instruments)
        self.session = {'start': self.start, 'end': self.end,
                        'policy': 'deployed_daily_carry_v1',
                        'required_instruments': list(self.required_instruments)}
        if pd.Timestamp(start) < self.market.calendar.min() or pd.Timestamp(end) > self.market.calendar.max():
            raise EvidenceError('source', 'FIRE requested cohort exceeds verified market coverage',
                                start=self.start, end=self.end,
                                available_start=str(self.market.calendar.min()),
                                available_end=str(self.market.calendar.max()))
        if len(self.evaluation_sessions) < 2:
            raise EvidenceError('source', 'FIRE cohort has insufficient sessions')

    @property
    def evaluation_sessions(self):
        days = self.market.calendar
        return days[(days >= self.start) & (days <= self.end)]

    def base_targets(self):
        targets = self.snapshot.table('base_targets.parquet').rename(columns={'formation': 'formation_date'}).copy()
        targets['formation_date'] = pd.to_datetime(targets.formation_date)
        receipt = targets.groupby('formation_date', as_index=False).agg(
            source_qualified=('ts_code', 'size'), target_gross=('target_weight', 'sum'))
        return targets, {'decisions': pd.DatetimeIndex(receipt.formation_date), 'receipt': receipt}

    def preflight(self, targets, details):
        policy = DailyCarryPolicy(targets, clock=self.clock)
        first_day = self.evaluation_sessions[0]
        formation = self.market.prior_session(first_day)
        requests = policy.requests(formation, first_day, {})
        first = pd.Series({code: request['target_weight'] for code, request in requests.items()}).sort_index()
        missing = sorted(set(targets.ts_code) - set(self.market.codes))
        if missing:
            raise EvidenceError('source', 'FIRE target carrier missing from actual market', instruments=missing)
        marks = {code: self.market.quote(formation, code)['close'] for code in first.index}
        return allocation_feasibility(first, marks, initial_cash=self.initial_cash,
                                      required_instruments=self.required_instruments, reserve_fraction=.08)

    def audit(self, result, targets, cost=1., *, slippage_bps=None, statutory_fixed=False):
        audit = audit_cash_account(result, initial_cash=self.initial_cash, execution_units=self.execution_units)
        audit['sources'] = cash_sources(result, self.market, cost_multiple=cost,
                                        slippage_bps=slippage_bps, statutory_fixed=statutory_fixed)
        if self.share_exchange is not None:
            from quant_research.core.share_exchange_audit import audit_share_exchange
            audit['share_exchange'] = audit_share_exchange(result, self.market, self.share_exchange)
        held = set(result['positions'].loc[result['positions'].position_after.gt(0), 'ts_code'])
        missing = set(self.required_instruments) - held
        if missing:
            raise EvidenceError('execution_feasibility', 'required FIRE sleeve never held', instruments=sorted(missing))
        return audit

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id, **execution_cost):
        result = cash_account.replay(self.market, DailyCarryPolicy(targets, clock=self.clock),
                                    initial_cash=self.initial_cash, start=self.start, end=self.end,
                                    cost_multiple=cost, delay=delay, withdrawal=withdrawal,
                                    execution_units=self.execution_units, share_exchange=self.share_exchange,
                                    **execution_cost)
        audit = self.audit(result, targets, cost, **execution_cost)
        # Empty native event tables have no economic rows. Parquet preserves an
        # object column index; normalizing it keeps exact readback verifiable.
        for table in result.values():
            if isinstance(table, pd.DataFrame) and not len(table.columns):
                table.columns = pd.Index([], dtype='object')
        result['frozen_targets'] = targets
        result['formation_receipt'] = details['receipt']
        return result, audit

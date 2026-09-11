"""Real archived AER Base account bridge; signal certification stays separate.

This deliberately preserves the historical target stream, including its known
limitations. Replaying those targets cannot certify today's production model.
"""
from pathlib import Path

import pandas as pd

from quant_research.adapters.storage import Snapshot, read_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.core.admission import DecisionClock, allocation_feasibility
from quant_research.core.audit import audit_etf_account
from quant_research.core.source_audit import etf_sources
from quant_research.markets import etf_account
from quant_research.lanes.etf import actions


class ArchivedDeployedETF:
    lane = 'adaptive_etf_rotation'
    is_fire = False
    computation_dependencies = ('lanes/aer_deployed.py', 'lanes/etf.py',
        'markets/etf_account.py', 'markets/etf_session.py', 'markets/execution_policy.py', 'core/admission.py')

    def __init__(self, snapshot, targets, initial_cash):
        self.snapshot = snapshot
        self.initial_cash = float(initial_cash)
        self.sources = {'etf': snapshot.identity}
        raw = snapshot.table('base_quotes').copy()
        raw.trade_date = pd.to_datetime(raw.trade_date)
        self.quotes = {field: raw.pivot(index='trade_date', columns='ts_code', values=field)
            .reindex(index=targets.index, columns=targets.columns)
            for field in ['open', 'close', 'pre_close', 'volume']}
        self.dividends, self.splits, self.basis = actions(snapshot, list(targets.columns), base=True)
        self.dividends = self.dividends[pd.to_datetime(self.dividends.record_date, format='mixed').isin(targets.index)].copy()
        self.splits = [e for e in self.splits if pd.Timestamp(e['record_date']) in targets.index
                       and pd.Timestamp(e['effective_date']) in targets.index]

    def preflight(self, targets, details):
        require(targets.index.is_unique and targets.index.is_monotonic_increasing, 'invalid Base dates')
        clock = DecisionClock()
        for formation, execution in zip(targets.index[:-1], targets.index[1:]):
            clock.check_execution(formation, execution)
        return allocation_feasibility(targets, self.quotes['close'].iloc[0], initial_cash=self.initial_cash)

    def audit(self, result, targets, cost=1.):
        from ..markets.etf_session import session_quotes, audit_session
        quotes, _ = session_quotes(self.quotes, getattr(self, 'session', None))
        audit = audit_etf_account(result, targets, quotes, initial_cash=self.initial_cash)
        audit['execution_session'] = audit_session(result, getattr(self, 'session', None))
        audit['sources'] = etf_sources(result, self.dividends, self.splits, self.basis)
        orders = result['order_ledger']
        if len(orders):
            require(orders.cost_bps.eq(20 if cost > 1 else 5).all(), 'Base cost differs from frozen request')
        return audit

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        require(not withdrawal, 'ETF investment Base has no withdrawal contract')
        result = etf_account.replay_account(targets, self.quotes, dividends=self.dividends,
            split_events=self.splits, dividend_share_actions=self.basis, item_id=account_id,
            cost_bps=20 if cost > 1 else 5, target_event_dates=details['decisions'],
            initial_cash=self.initial_cash, execution_lag=delay, session=getattr(self, 'session', None))
        audit = self.audit(result, targets, cost)
        for frame in result.values():
            if isinstance(frame, pd.DataFrame) and 'split_ratio' in frame:
                frame['split_ratio'] = frame['split_ratio'].astype('string')
        result['frozen_targets'] = targets.rename_axis('formation_date').reset_index()
        result['formation_receipt'] = details['receipt']
        return result, audit


def prepare(request):
    config = request['config']
    snapshot = Snapshot(Path(request['workspace'])/config['snapshot_root'])
    require(snapshot.identity == config['snapshot_identity'], 'archived Base snapshot changed')
    targets = snapshot.table('base_targets').set_index('trade_date')
    targets.index = pd.to_datetime(targets.index)
    require(request['window'] == {'start': str(targets.index[0].date()),
                                  'end': str(targets.index[-1].date())},
            'historical Base bridge requires its exact full cohort and empty start')
    require(request['execution']['initial_cash'] == 50000, 'archived parity capital changed')
    require(set(targets.columns) <= set(request['constraints']['assets']), 'Base assets leave mandate')
    calendar_path = verify_ref(config['calendar_ref'], request['workspace'])
    calendar = pd.DatetimeIndex(pd.to_datetime(read_json(calendar_path)['sessions']))
    require(calendar.equals(targets.index), 'Base target calendar differs from official sessions')
    adapter = ArchivedDeployedETF(snapshot, targets, request['execution']['initial_cash'])
    receipt = pd.DataFrame({'formation_date': targets.index,
        'target_origin': 'archived_deployment_stream_not_a_PIT_certificate',
        'gross': targets.sum(axis=1).to_numpy()})
    return {'adapter': adapter, 'targets': targets,
            'details': {'decisions': targets.index, 'receipt': receipt}, 'sessions': calendar}


def qualify(request):
    # No positive hard-coded certificate: source, capacity and actual transition
    # evidence have not been demonstrated by archived account parity.
    return {'checks': {'point_in_time': False, 'execution': False, 'capacity': False,
        'risk_exposure': False, 'negative_controls': False, 'switching': False},
        'limitations': ['Archived target replay alone cannot qualify the current deployed signal.',
            'Daily-print execution is a proxy; exact opening tradability and capacity remain unproven.',
            'Current deployment training-label maturity and historical signal equivalence require audit.',
            'No candidate controls, forward confirmation, shadow or switching validation has run.']}

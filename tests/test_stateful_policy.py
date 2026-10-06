"""State-dependent exits must follow actual fills, including refused entries."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research.core.stateful_policy import TracedPolicy, audit_policy_trace
from quant_research.markets.book import CashMarket
from quant_research.markets.cash_account import replay
from quant_research.continuity.implementation import prepare_check, inspect_participation
from quant_research.continuity.delivery import validate_implementation_inventory


class FilledExpiry:
    slot_limit = 1

    def __init__(self):
        self.started = False
        self.expiry = {}
        self.pending_expiry = {}

    def requests(self, formation, day, quantities):
        if not self.started:
            self.started = True
            return {'600001.SH': {'target_weight': .125, 'reason': 'entry', 'priority': 0}}
        return {code: {'target_weight': 0., 'reason': 'filled_expiry'}
                for code in quantities if self.expiry.get(code, pd.Timestamp.max) <= day}

    def on_fill(self, code, day, filled, quantity):
        if quantity == 0:
            self.expiry.pop(code, None)
        elif filled > 0:
            self.expiry[code] = day + pd.Timedelta(days=1)


def market(*, refused=False):
    days = pd.DatetimeIndex(['2019-12-30', '2019-12-31', '2020-01-02', '2020-01-03'])
    arrays = {k: np.full((len(days), 1), value) for k, value in {
        'open': 10., 'close': 10., 'pre_close': 10., 'volume': 1e7,
        'adv20': 1e9, 'up_limit': 11., 'down_limit': 9.}.items()}
    if refused:
        arrays['volume'][2, 0] = 0.
    return CashMarket(days, ['600001.SH'], {'600001.SH'}, arrays, [], [], set(), {}, {})


def account(*, refused=False, broken_callback=False, delay=1):
    m = market(refused=refused); p = FilledExpiry()
    if broken_callback:
        p.on_fill = lambda *args: None
    traced = TracedPolicy(p)
    tables = replay(m, traced, initial_cash=1_000_000., start='2020-01-02', end='2020-01-03',
                    cost_multiple=1., delay=delay, withdrawal=False, execution_units='a_share_board_v1')
    tables['stateful_requests'] = traced.frame()
    return m, tables


@pytest.mark.parametrize('refused,delay', [(False, 1), (True, 1), (False, 2)])
def test_fresh_trace_uses_real_fill_callbacks(refused, delay):
    m, tables = account(refused=refused, delay=delay)
    result = audit_policy_trace(tables, FilledExpiry(), m, delay=delay, withdrawal=False)
    assert result['status'] == 'passed' and result['sessions'] == 2
    assert result['requests_checked'] == (1 if refused else 2)
    assert tables['stateful_requests'].iloc[0].formation == m.prior_session(pd.Timestamp('2020-01-02'), delay)


def test_missing_callback_cannot_pass_as_same_frozen_policy():
    m, tables = account(broken_callback=True)
    with pytest.raises(EvidenceError, match='request trace differs'):
        audit_policy_trace(tables, FilledExpiry(), m, delay=1, withdrawal=False)


def test_inherited_policy_or_holdings_are_rejected():
    m, tables = account(); p = FilledExpiry(); p.started = True
    with pytest.raises(EvidenceError, match='without inherited state'):
        audit_policy_trace(tables, p, m, delay=1, withdrawal=False)
    tables['positions'].loc[tables['positions'].trade_date.eq(pd.Timestamp('2020-01-02')), 'position_before'] = 100
    with pytest.raises(EvidenceError, match='inherited holdings'):
        audit_policy_trace(tables, FilledExpiry(), m, delay=1, withdrawal=False)


def prepared():
    m = market(); sessions = m.calendar[2:]
    inputs = pd.DataFrame({'formation_date': [pd.Timestamp('2019-12-31')], 'ts_code': ['600001.SH'],
                           'available_at': [pd.Timestamp('2019-12-31')], 'rank': [1], 'score': [2.]})
    declaration = {'version': 3, 'policy_kind': 'stateful_slot_requests_v1', 'signal_start': '2019-12-31',
                   'required_instruments': [], 'participation': {}, 'policy_source_sha256': 'a' * 64,
                   'allowed_instruments': ['600001.SH'], 'slot_limit': 1, 'entry_weight': .125}
    details = {'implementation': declaration, 'input_kind': 'stateful_slot_requests_v1',
               'decisions': m.calendar[1:3], 'receipt': pd.DataFrame({'source_qualified': [1]})}
    adapter = SimpleNamespace(lane='bank_fire_cashflow', sources={'stateful_policy': 'a' * 64},
                              market=m, account_tables=('stateful_requests',))
    constraints = {'max_gross': 1., 'assets': ['600001.SH'], 'holding_sessions': [1, 252]}
    return adapter, inputs, details, sessions, constraints


def test_stateful_inputs_and_real_trace_have_separate_checks():
    a, inputs, details, sessions, constraints = prepared()
    check = prepare_check(a, inputs, details, sessions, constraints)
    m, tables = account(); tables.update(frozen_targets=inputs, formation_receipt=details['receipt'])
    assert inspect_participation(tables, check, 1)['new_rule_fills'] == 2
    tables['stateful_requests'].loc[0, 'target_weight'] = .25
    with pytest.raises(EvidenceError, match='entry size'):
        inspect_participation(tables, check, 1)


def test_delayed_entry_cannot_read_a_later_frozen_source_observation():
    a, inputs, details, sessions, constraints = prepared()
    check = prepare_check(a, inputs, details, sessions, constraints)
    _, tables = account(delay=2)
    tables.update(frozen_targets=inputs, formation_receipt=details['receipt'])
    with pytest.raises(EvidenceError, match='predates its frozen source'):
        inspect_participation(tables, check, 2)


class HoldEight:
    slot_limit = 8

    def __init__(self, codes):
        self.codes = codes; self.started = False; self.expiry = {}

    def requests(self, formation, day, quantities):
        if self.started:
            return {}
        self.started = True
        return {code: {'target_weight': .125, 'reason': 'entry', 'priority': i}
                for i, code in enumerate(self.codes)}

    def on_fill(self, code, day, filled, quantity):
        if quantity == 0:
            self.expiry.pop(code, None)
        elif filled > 0:
            self.expiry[code] = pd.Timestamp('2099-01-01')


def test_withdrawal_reserve_sales_remain_separate_from_policy_requests():
    days = pd.DatetimeIndex(['2020-01-28', '2020-01-29', '2020-01-30', '2020-01-31', '2020-02-03', '2020-02-04'])
    codes = [f'60000{i}.SH' for i in range(1, 9)]
    arrays = {k: np.full((len(days), len(codes)), v) for k,v in {
        'open':9.97, 'close':9.97, 'pre_close':9.97, 'volume':1e8, 'adv20':1e12, 'up_limit':11., 'down_limit':9.}.items()}
    m = CashMarket(days, codes, set(codes), arrays, [], [], set(), {}, {})
    p = TracedPolicy(HoldEight(codes))
    tables = replay(m, p, initial_cash=1_000_000., start=days[1], end=days[-1],
                    cost_multiple=1., delay=1, withdrawal=True, execution_units='a_share_board_v1')
    tables['stateful_requests'] = p.frame()
    assert tables['orders'].reason.eq('reserve_refill').any()
    assert not tables['stateful_requests'].reason.eq('reserve_refill').any()
    assert audit_policy_trace(tables, HoldEight(codes), m, delay=1, withdrawal=True)['status'] == 'passed'
    with pytest.raises(EvidenceError, match='unbound reserve'):
        audit_policy_trace(tables, HoldEight(codes), m, delay=1, withdrawal=False)
    tables['targets'] = tables['targets'].iloc[[1, 0, *range(2, len(tables['targets']))]].reset_index(drop=True)
    with pytest.raises(EvidenceError, match='changed frozen policy priority'):
        audit_policy_trace(tables, HoldEight(codes), m, delay=1, withdrawal=True)


@pytest.mark.parametrize('mutation,match', [
    (lambda a, i, d, c: i.__setitem__('target_weight', .125), 'not proxy'),
    (lambda a, i, d, c: i.__setitem__('available_at', pd.Timestamp('2020-01-02')), 'observation clock'),
    (lambda a, i, d, c: d['implementation'].__setitem__('slot_limit', 9), 'gross allocation'),
    (lambda a, i, d, c: c.__setitem__('holding_sessions', [60, 60]), 'daily exit'),
    (lambda a, i, d, c: a.sources.__setitem__('stateful_policy', 'b' * 64), 'source identity'),
])
def test_invalid_source_scope_is_rejected(mutation, match):
    a, inputs, details, sessions, constraints = prepared()
    mutation(a, inputs, details, constraints)
    with pytest.raises(EvidenceError, match=match):
        prepare_check(a, inputs, details, sessions, constraints)


def test_stateful_check_cannot_enter_ordinary_research():
    a, inputs, details, sessions, constraints = prepared(); check = prepare_check(a, inputs, details, sessions, constraints)
    mandate = {'purpose': 'research', 'constraints': constraints}
    state = {'active_version': 0, 'versions': [{'sha256': 'mandate', 'mandate': mandate}]}
    spec = {'mandate_sha256': 'mandate', 'candidate_id': 'old', 'candidate_role': 'candidate',
            'candidate_accounts': ['candidate'], 'accounts': {'candidate': {'identity': {
                'implementation_check': check, 'targets': check['targets_sha256'], 'formation_receipt': check['receipt_sha256']}}}}
    body = {'scope': 'research', 'completion_contract': {'implementation_checks': True}}
    with pytest.raises(EvidenceError, match='restricted to frozen historical'):
        validate_implementation_inventory(spec, body, state)
    body['scope'] = 'historical_supplement'
    validate_implementation_inventory(spec, body, state)

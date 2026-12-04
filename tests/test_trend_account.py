"""Adversarial cash, delayed action and source checks for the trend account."""
import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location('trend_account_test', Path(__file__).resolve().parents[1]/'tools/trend_account.py')
account = importlib.util.module_from_spec(spec)
spec.loader.exec_module(account)


def legacy_replay(*args, **kwargs):
    return account.replay(*args,initial_cash=10000.,**kwargs)


def market():
    dates = pd.bdate_range('2024-11-27', periods=6).strftime('%Y-%m-%d').tolist()
    quotes = pd.DataFrame({'trade_date': dates, 'ts_code': 'TEST.SH', 'open': 10., 'close': 10.,
        'high': 10.2, 'low': 9.8, 'pre_close': 10., 'volume_shares': 100000.,
        'valuation_only': False, 'up_limit': 11., 'down_limit': 9.})
    return dates, quotes


def rule(day, portfolio):
    orders = [] if portfolio['holdings'] else [dict(symbol='TEST.SH', action='buy', shares=1000)]
    return {'orders': orders, 'target_portfolio': {'target_positions': {'TEST.SH': {'target_weight': 1.}}}}


def test_minimum_fee_cash_and_delay_are_stateful():
    dates, quotes = market()
    one, _ = legacy_replay(quotes, [], dates, rule)
    two, _ = legacy_replay(quotes, [], dates, rule, delay=2)
    assert one['fills'].iloc[0].fill_quantity == 900
    assert one['fills'].iloc[0].cost == 5.
    assert two['fills'].iloc[0].trade_date == dates[2]
    # The second delayed order formed before the first fill still reaches the
    # account, but cash prevents a duplicate position.
    assert len(one['fills']) == 1 and len(two['fills']) == 2
    assert two['fills'].iloc[1].fill_quantity == 0
    assert one['daily_account'].cash_after.min() >= 0


def test_order_crossing_split_is_cancelled_and_odd_lot_is_retained():
    dates, quotes = market()
    event = {'symbol': 'TEST.SH', 'kind': 'split', 'ex_date': dates[2],
             'share_ratio': '1.117385865', 'rounding': 'floor_integer'}
    tables, _ = legacy_replay(quotes, [event], dates, rule, delay=2)
    assert tables['fills'].iloc[0].reason == 'cancel_pre_split_quantity'
    assert tables['fills'].iloc[1].fill_quantity == 0
    tables, _ = legacy_replay(quotes, [event], dates, rule)
    assert tables['positions'].query('trade_date == @dates[2]').iloc[0].position_after == 1005


def test_dividend_post_split_entitlement_uses_actual_record_holdings():
    dates, quotes = market()
    event = {'symbol': 'TEST.SH', 'kind': 'cash_dividend', 'record_date': dates[2],
        'ex_date': dates[3], 'pay_date': dates[4], 'cash_per_share': .1292,
        'entitlement_basis': {'status': 'confirmed', 'effective_date': dates[3],
                               'ratio': '2.5', 'rounding': 'ceiling_integer'}}
    tables, _ = legacy_replay(quotes, [event], dates, rule)
    assert tables['daily_account'].iloc[3].receivables == pytest.approx(900*2.5*.1292)
    assert tables['daily_account'].iloc[4].settlement_cashflow == pytest.approx(900*2.5*.1292)


def test_valuation_only_halt_and_missing_price_cannot_fill():
    dates, quotes = market()
    quotes.loc[1, 'valuation_only'] = True
    tables, _ = legacy_replay(quotes, [], dates, rule)
    assert tables['fills'].iloc[0].fill_quantity == 0
    with pytest.raises((AssertionError, KeyError)):
        legacy_replay(quotes.drop(index=1), [], dates, rule)


def test_independent_audit_rejects_forged_price_and_formation_date():
    dates, quotes = market()
    tables, _ = legacy_replay(quotes, [], dates, rule)
    tables['fills'].loc[0, 'open'] = 1.
    with pytest.raises(AssertionError):
        account.audit(tables, quotes, [], cost=1., initial_cash=10000.)
    tables, _ = legacy_replay(quotes, [], dates, rule)
    tables['fills'].loc[0, 'formation_date'] = dates[1]
    with pytest.raises(AssertionError):
        account.audit(tables, quotes, [], cost=1., initial_cash=10000.)


def test_versioned_slippage_is_charged_in_price_and_independently_checked():
    from quant_research.markets import trend_account

    dates, quotes = market()

    def round_trip(day, portfolio):
        side = {dates[0]: 'buy', dates[1]: 'sell'}.get(day)
        orders = [dict(symbol='TEST.SH', action=side, shares=100)] if side else []
        return {'orders': orders, 'target_portfolio': {'target_positions': {}}}

    tables, audit = trend_account.replay(quotes, [], dates, round_trip, initial_cash=100000., slippage_bps=25)
    fills = tables['fills']
    assert audit['status'] == 'passed'
    assert fills.execution_price.tolist() == pytest.approx([10.025, 9.975])
    assert fills.slippage_cost.tolist() == pytest.approx([2.5, 2.5])
    assert fills.cost.tolist() == [5., 5.]
    assert tables['daily_account'].iloc[-1].reported_nav == pytest.approx(99985.)
    with pytest.raises(AssertionError):
        trend_account.audit(tables, quotes, [], cost=1., initial_cash=100000., slippage_bps=50)
    fills.loc[0, 'slippage_cost'] = 0.
    with pytest.raises(AssertionError):
        trend_account.audit(tables, quotes, [], cost=1., initial_cash=100000., slippage_bps=25)


def test_independent_audit_rejects_counterfactual_portfolio_input():
    dates, quotes = market()
    tables, _ = legacy_replay(quotes, [], dates, rule)
    portfolio = json.loads(tables['decisions'].loc[1, 'portfolio_json'])
    portfolio['cash'] = 10000.
    tables['decisions'].loc[1, 'portfolio_json'] = json.dumps(portfolio)
    with pytest.raises(AssertionError):
        account.audit(tables, quotes, [], cost=1., initial_cash=10000.)


def test_exact_integer_and_decimal_ceiling_follow_issuer_terms():
    assert account.adjusted_shares(101, {'share_ratio': '4', 'rounding': 'exact_integer'}) == 404
    assert account.adjusted_shares(100000, {'share_ratio': '1.14539',
        'rounding': 'ceiling_integer_after_decimal_multiplication'}) == 114539
    assert account.adjusted_shares(101, {'share_ratio': '1.14539',
        'rounding': 'ceiling_integer_after_decimal_multiplication'}) == 116
    with pytest.raises(AssertionError):
        account.adjusted_shares(101, {'share_ratio': '1.5', 'rounding': 'exact_integer'})
    with pytest.raises(AssertionError):
        account.adjusted_shares(100, {'share_ratio': '2', 'rounding': 'unspecified'})

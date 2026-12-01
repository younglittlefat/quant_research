"""EP phase 2: the cash account, policy history and market inputs exact against their oracles.

The oracles are the implementations at reference_kernels.REFERENCE_COMMIT, loaded from Git.
"""
import random
import time

import numpy as np
import pandas as pd
import pytest

from quant_research.markets import cash_account
from quant_research.markets.book import CashMarket, TargetPolicy
from quant_research.markets.cash_account import ExecutionPolicyHistory
from quant_research.markets.execution_policy import (ExecutionPolicyConfig, apply_daily_signal_execution_policy,
    build_execution_policy_history_entries, merge_execution_policy_history)
from reference_kernels import lane_reference

CODES = ['600000.SH', '600001.SH', '000001.SZ', '000002.SZ', '300001.SZ', '511010.SH']


def cash_market(seed, days=90):
    rng = np.random.default_rng(seed)
    calendar = pd.bdate_range('2024-01-02', periods=days)
    steps = rng.normal(0, .02, (days, len(CODES)))
    close = 10*np.exp(np.cumsum(steps, axis=0))
    close[:, -1] = 100+np.cumsum(rng.normal(0, .05, days))
    pre_close = np.vstack([close[:1], close[:-1]])
    open_ = pre_close*(1+rng.normal(0, .004, close.shape))
    adv20 = np.full_like(close, 2e6)
    adv20[:, 2] = 3e4  # capacity binds on one stock
    arrays = {'open': open_, 'close': close, 'pre_close': pre_close, 'volume': np.full_like(close, 1e7),
              'adv20': adv20, 'up_limit': pre_close*1.1, 'down_limit': pre_close*.9}
    actions = []
    for k, code in enumerate(CODES[:4]):
        at = 20+11*k
        record, ex, pay = calendar[at], calendar[at+1], calendar[at+4]
        actions.append({'event_id': f'div-{code}', 'ts_code': code, 'record_date': record, 'ex_date': ex, 'pay_date': pay,
                        'pay_session': pay, 'cash_per_share': .1+.05*k, 'share_ratio': .3 if k % 2 else 0.,
                        'share_available_date': calendar[at+3] if k % 2 else ex,
                        'taxable_bonus_per_share': .3 if k % 2 else 0.})
    return CashMarket(calendar, CODES, set(CODES[:5]), arrays, actions, [], {(calendar[30], CODES[4])}, {}, {})


def targets(seed, market):
    rng = random.Random(seed)
    rows = []
    for at in range(1, len(market.calendar)-3, 4):
        chosen = rng.sample(CODES, rng.randint(1, 5))
        weights = [rng.choice([.0015, .05, .1, .2, .3]) for _ in chosen]
        scale = min(1., .97/sum(weights))
        rows += [{'formation_date': market.calendar[at], 'ts_code': c, 'target_weight': w*scale}
                 for c, w in zip(chosen, weights)]
    return pd.DataFrame(rows)


def same(new, old):
    assert set(new) == set(old)
    for name in new:
        pd.testing.assert_frame_equal(new[name], old[name], check_exact=True)


@pytest.mark.parametrize('seed', range(4))
@pytest.mark.parametrize('withdrawal,cost,delay,units', [(False, 1., 1, 'round_lot_100'), (True, 2., 1, 'round_lot_100'),
                                                         (False, 1., 2, 'a_share_board_v1'), (True, 1., 2, 'a_share_board_v1')])
def test_cash_account_matches_reference(seed, withdrawal, cost, delay, units):
    ref = lane_reference().cash
    market = cash_market(seed)
    frame = targets(seed, market)
    common = dict(initial_cash=200000., start=market.calendar[0], end=market.calendar[-1], cost_multiple=cost,
                  withdrawal=withdrawal, delay=delay, execution_units=units)
    new = cash_account.replay(market, TargetPolicy(frame, slot_limit=3), **common)
    old = ref.replay(market, TargetPolicy(frame, slot_limit=3), **common)
    same(new, old)
    assert new['orders'].fill_quantity.lt(0).any() and new['orders'].fill_quantity.gt(0).any()
    assert {'occupied_position_slots', 'partial_capacity_or_cash'} <= set(new['orders'].status)


def test_cash_account_fixtures_reach_the_rewritten_paths():
    # Together the delay-1 fixtures checked above cover slot counting, emptied-lot removal, cash
    # dividends, bonus shares, FIFO tax and the reversal deferral that reads the policy history.
    statuses, bonus, taxed, sold_out = set(), False, False, False
    for seed in range(4):
        market = cash_market(seed)
        result = cash_account.replay(market, TargetPolicy(targets(seed, market), slot_limit=3), initial_cash=200000.,
                                     start=market.calendar[0], end=market.calendar[-1])
        statuses |= set(result['orders'].status)
        bonus |= bool(result['corporate_actions'].get('shares', pd.Series(dtype=float)).gt(0).any())
        taxed |= bool(result['tax_ledger'].get('tax_cny', pd.Series(dtype=float)).gt(0).any())
        held = result['positions'].pivot_table(index='trade_date', columns='ts_code', values='position_after', fill_value=0)
        sold_out |= bool(((held.shift() > 0) & (held == 0)).to_numpy().any())
    assert {'occupied_position_slots', 'adjacent_reversal_cooldown', 'suspended'} <= statuses
    assert bonus and taxed and sold_out


@pytest.mark.parametrize('seed', range(8))
def test_policy_history_matches_merge(seed):
    rng = random.Random(seed)
    history, merged = ExecutionPolicyHistory(max_entries=12), []
    for day in range(40):
        date = f'2024-02-{1+day % 28:02d}' if day < 28 else f'2024-03-{day-27:02d}'
        orders = [{'symbol': rng.choice(['A', 'B', 'C', ' d ']), 'action': rng.choice(['buy', 'SELL', 'hold']),
                   'shares': rng.choice([100, 200, '300']), 'estimated_value': rng.choice([100., 900.]),
                   'reason': rng.choice(['rebalance', 'target_out_exit'])} for _ in range(rng.randint(0, 3))]
        status = rng.choice(['executed', 'deferred', 'executed', 'filled'])
        entries = build_execution_policy_history_entries(orders, as_of_date=date, strategy_id=rng.choice(['s', 's', 't']),
                                                         execution_status=status)
        for entry in entries:
            if status == 'deferred':
                entry.update(execution_policy_decision='defer', defer_reason=rng.choice(['below_min_notional', 'x']))
        merged = merge_execution_policy_history(merged, entries, max_entries=12)
        assert history.merge(entries) == merged
        cfg = ExecutionPolicyConfig(reversal_lookback_days=seed % 4,
                                    deferred_accumulation_days=(seed + 2) % 5)
        for order in orders:
            # Exercise both a same-day check and a decision predating retained rows.
            for when in (date, '2024-02-12'):
                expect = apply_daily_signal_execution_policy([order], as_of_date=when,
                    strategy_id='s', config=cfg, history_orders=merged)
                assert history.check_intent(order, when, cfg, 's') == expect


def test_history_window_handles_alternate_date_spelling_and_original_ties():
    order = dict(symbol='A', action='buy', shares=100, estimated_value=400.)
    history = ExecutionPolicyHistory()
    cfg = ExecutionPolicyConfig(reversal_lookback_days=1, deferred_accumulation_days=1)
    for date, shares in [('2024-02-02', 300), ('20240201', 200), ('20240201', 100)]:
        history.merge(build_execution_policy_history_entries(
            [{**order, 'action': 'sell', 'shares': shares}], as_of_date=date, strategy_id='s'))
    for when in ('20240202', '2024-02-03', 'invalid'):
        got = history.check_intent(order, when, cfg, 's')
        assert got == apply_daily_signal_execution_policy([order], as_of_date=when,
            strategy_id='s', config=cfg, history_orders=history.rows)


def test_policy_history_retains_unrelated_witnesses_for_both_lookbacks():
    history = ExecutionPolicyHistory()
    for day, symbol, status, action in (
        ('2024-02-01', 'A', 'executed', 'sell'),
        ('2024-02-02', 'A', 'deferred', 'buy'),
        ('2024-02-03', 'B', 'executed', 'buy'),
        ('2024-02-03', 'Z', 'deferred', 'buy'),
        ('2024-02-04', 'A', 'deferred', 'buy'),
        ('2024-02-04', 'B', 'executed', 'buy'),
        ('2024-02-04', 'Z', 'deferred', 'buy'),
    ):
        entry = build_execution_policy_history_entries(
            [dict(symbol=symbol, action=action, shares=100, estimated_value=200.)],
            as_of_date=day, strategy_id='s', execution_status=status)[0]
        if status == 'deferred':
            entry.update(execution_policy_decision='defer', defer_reason='below_min_notional')
        history.merge([entry])
    order = dict(symbol='A', action='buy', shares=100, estimated_value=400.)
    config = ExecutionPolicyConfig(reversal_lookback_days=2, deferred_accumulation_days=2)
    expected = apply_daily_signal_execution_policy([order], as_of_date='2024-02-05',
        strategy_id='s', config=config, history_orders=history.rows)
    assert expected['decisions'][0]['history_match'] is None
    assert expected['decisions'][0]['deferred_accumulation']['prior_dates'] == ['2024-02-04']
    assert history.check_intent(order, '2024-02-05', config, 's') == expected


def dividend_rows():
    base = dict(div_proc='实施', end_date='20231231', record_date='20240105', ex_date='20240108', pay_date='20240108',
                div_listdate='20240110', ann_date='20231220', imp_ann_date='20231228', cash_div_tax=.5, stk_div=0.,
                stk_bo_rate=None, stk_co_rate=None)
    rows = [
        dict(base, ts_code='600000.SH'),
        dict(base, ts_code='600000.SH'),                                        # repeated version of one event
        dict(base, ts_code='600001.SH', stk_div=.3, stk_bo_rate=.1, pay_date=None),  # bonus split from ratio
        dict(base, ts_code='600001.SH', end_date='20230630', stk_div=.3, stk_co_rate=.3, ex_date='20240109',
             record_date='20240108', pay_date='20240111', div_listdate='20240112'),
        dict(base, ts_code='000001.SZ', cash_div_tax=.4), dict(base, ts_code='000001.SZ', cash_div_tax=.6),  # conflict
        dict(base, ts_code='000002.SZ', cash_div_tax=None),                     # missing amount
        dict(base, ts_code='300001.SZ', record_date='20240110'),                # record after ex
        dict(base, ts_code='300001.SZ', record_date=None, end_date='20221231'), # missing record date
        dict(base, ts_code='511010.SH', cash_div_tax=0., stk_div=0.),           # nothing to distribute
        dict(base, ts_code='600000.SH', end_date=None, cash_div_tax=.2, stk_div=.5, div_listdate=None),
        dict(base, ts_code='600000.SH', div_proc='预案'),                        # not implemented
        dict(base, ts_code='999999.SH'),                                        # outside the instruments
        dict(base, ts_code='600001.SH', ex_date='20250108', record_date='20250107'),  # outside the calendar
    ]
    return pd.DataFrame(rows)


def test_stock_actions_match_reference_including_issue_paths():
    ref = lane_reference().inputs
    from quant_research.adapters import market_inputs
    calendar = pd.bdate_range('2024-01-02', periods=30)
    raw = dividend_rows()
    new_events, new_issues = market_inputs.stock_actions(raw.copy(), calendar, set(CODES))
    old_events, old_issues = ref.stock_actions(raw.copy(), calendar, set(CODES))
    assert [list(e) for e in new_events] == [list(e) for e in old_events]
    assert [{k: (type(v), str(v)) for k, v in e.items()} for e in new_events] == \
           [{k: (type(v), str(v)) for k, v in e.items()} for e in old_events]
    assert new_issues == old_issues
    assert len(new_events) >= 2 and {i['error'] for i in new_issues} >= {
        'conflicting native fiscal-event field cash_div_tax', 'missing or invalid native distribution amount',
        'unresolved corporate-action chronology'}


@pytest.mark.parametrize('seed', range(3))
@pytest.mark.parametrize('window', [(21, -10), (23, -1), (0, -40)])
def test_cash_account_sub_windows_and_repeated_event_ids_match_reference(seed, window):
    # Actions straddling the window (record before it, ex inside) and an event id whose last
    # version lies outside the window exercise the window-limited copy of the actions.
    ref = lane_reference().cash
    market = cash_market(seed)
    late = dict(market.actions[0], ex_date=market.calendar[70], record_date=market.calendar[69],
                pay_date=market.calendar[72], pay_session=market.calendar[72], cash_per_share=.9)
    market = CashMarket(market.calendar, market.codes, market.stocks, market.arrays, [*market.actions, late],
                        market.action_issues, market.suspensions, market.delisted, market.pauses)
    frame = targets(seed, market)
    common = dict(initial_cash=200000., start=market.calendar[window[0]], end=market.calendar[window[1]])
    same(cash_account.replay(market, TargetPolicy(frame, slot_limit=3), **common),
         ref.replay(market, TargetPolicy(frame, slot_limit=3), **common))


# ---------------------------------------------------------------- trend engine against tools/trend_account.py
def _tools_trend():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location('ep_oracle_trend_account', Path(__file__).resolve().parents[1]/'tools/trend_account.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TREND = ['AAA.SH', 'BBB.SZ', 'CCC.SH', 'DDD.SZ']


def trend_market(seed, days=80):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range('2024-03-01', periods=days).strftime('%Y-%m-%d').tolist()
    rows = []
    for k, code in enumerate(TREND):
        close = 10*np.exp(np.cumsum(rng.normal(0, .02, days)))
        for i, day in enumerate(dates):
            pre = close[i-1] if i else close[0]
            open_ = pre*(1+rng.normal(0, .01))
            rows.append({'trade_date': day, 'ts_code': code, 'open': open_, 'close': close[i], 'high': max(open_, close[i])*1.01,
                         'low': min(open_, close[i])*.99, 'pre_close': pre, 'volume_shares': float(rng.integers(0, 3)*1e6),
                         'valuation_only': bool(rng.random() < .03), 'up_limit': pre*1.1, 'down_limit': pre*.9})
    quotes = pd.DataFrame(rows)
    flat = quotes.sample(6, random_state=seed).index
    quotes.loc[flat, 'high'] = quotes.loc[flat, 'low']
    events = [
        {'symbol': 'AAA.SH', 'kind': 'split', 'ex_date': dates[20], 'share_ratio': '1.117385865', 'rounding': 'floor_integer'},
        {'symbol': 'BBB.SZ', 'kind': 'cash_dividend', 'record_date': dates[25], 'ex_date': dates[26], 'pay_date': dates[30],
         'cash_per_share': .1292},
        {'symbol': 'CCC.SH', 'kind': 'cash_dividend', 'record_date': dates[33], 'ex_date': dates[34], 'pay_date': dates[34],
         'cash_per_share': .05},
        {'symbol': 'AAA.SH', 'kind': 'cash_dividend', 'record_date': dates[40], 'ex_date': dates[41], 'pay_date': dates[45],
         'cash_per_share': .2, 'entitlement_basis': {'status': 'confirmed', 'effective_date': dates[41], 'ratio': '2.5',
                                                     'rounding': 'ceiling_integer'}},
        {'symbol': 'DDD.SZ', 'kind': 'split', 'ex_date': dates[50], 'share_ratio': '2', 'rounding': 'exact_integer'},
        {'symbol': 'BBB.SZ', 'kind': 'cash_dividend', 'record_date': dates[55], 'ex_date': dates[56], 'pay_date': dates[60],
         'cash_per_share': .3},
        {'symbol': 'CCC.SH', 'kind': 'note', 'ex_date': dates[10]},
    ]
    return dates, quotes, events


def trend_rule(seed, open_target):
    def decide(day, portfolio):
        rng = random.Random(f'{seed}:{day}')
        chosen = rng.sample(TREND, rng.randint(0, 3))
        weights = {s: round(rng.choice([.2, .3, .45])/max(1, len(chosen))*len(chosen)/len(chosen), 4) for s in chosen}
        if sum(weights.values()) > 1:
            weights = {s: w/sum(weights.values())*.99 for s, w in weights.items()}
        targets = {s: {'target_weight': w} for s, w in weights.items()}
        if open_target:
            return {'orders': [], 'rebalance': rng.random() < .4, 'target_portfolio': {'target_positions': targets}}
        orders = []
        for symbol in sorted(set(weights) | set(portfolio['holdings'])):
            old = portfolio['holdings'].get(symbol, {}).get('shares', 0)
            wanted = int(weights.get(symbol, 0.)*portfolio['total_value']/10//100)*100
            if wanted != old and rng.random() < .7:
                orders.append({'symbol': symbol, 'action': 'buy' if wanted > old else 'sell', 'shares': abs(wanted-old)})
        return {'orders': orders, 'target_portfolio': {'target_positions': targets}}
    return decide


OPEN_POLICY = {'minimum_order_notional': 500., 'symbol_order': TREND, 'preserve_odd_lot_residue': True}


@pytest.mark.parametrize('seed', range(4))
@pytest.mark.parametrize('cost,delay,open_target', [(1., 1, False), (2., 1, False), (1., 2, False), (1., 1, True), (2., 2, True)])
def test_trend_engine_matches_tools_oracle(seed, cost, delay, open_target):
    from quant_research.markets import trend_account
    oracle = _tools_trend()
    dates, quotes, events = trend_market(seed)
    options = dict(cost=cost, delay=delay, initial_cash=100000., open_target_policy=OPEN_POLICY if open_target else None)
    new_tables, new_audit = trend_account.replay(quotes, events, dates, trend_rule(seed, open_target), **options)
    old_tables, old_audit = oracle.replay(quotes, events, dates, trend_rule(seed, open_target), **options)
    same(new_tables, old_tables)
    assert new_audit == old_audit
    fills = new_tables['fills']
    assert fills.fill_quantity.ne(0).any() and len(new_tables['corporate_actions'])
    # The rewritten audit also gives the oracle's verdict on its own and on tampered books.
    assert trend_account.audit(new_tables, quotes, events, cost=cost, initial_cash=100000.) == old_audit
    for name, column, delta in (('fills', 'execution_price', 1e-6), ('positions', 'close', .01), ('daily_account', 'cash_after', 1.)):
        broken = {k: v.copy() for k, v in new_tables.items()}
        frame = broken[name]
        if frame.empty:
            continue
        frame.loc[frame.index[len(frame)//2], column] += delta
        outcomes = []
        for module in (trend_account, oracle):
            try:
                outcomes.append(module.audit(broken, quotes, events, cost=cost, initial_cash=100000.))
            except AssertionError:
                outcomes.append('rejected')
        assert outcomes[0] == outcomes[1] == 'rejected'


def test_trend_fixtures_reach_the_rewritten_paths():
    from quant_research.markets import trend_account
    reasons, kinds = set(), set()
    for seed in range(4):
        for open_target in (False, True):
            dates, quotes, events = trend_market(seed)
            tables, _ = trend_account.replay(quotes, events, dates, trend_rule(seed, open_target), initial_cash=100000.,
                                             open_target_policy=OPEN_POLICY if open_target else None)
            reasons |= set(tables['fills'].reason)
            kinds |= set(tables['corporate_actions'].kind)
    assert {'filled', 'conservative_daily_bar_guard', 'cancel_pre_split_quantity'} <= reasons
    assert {'split', 'dividend_ex', 'dividend_pay'} <= kinds




@pytest.mark.parametrize('seed', range(4))
@pytest.mark.parametrize('cost,delay,open_target', [(1., 1, False), (2., 1, False), (1., 2, False), (2., 2, True)])
def test_trend_engine_with_prepared_quotes_matches_tools_oracle(seed, cost, delay, open_target):
    """The adapter's once-built PreparedQuotes gives the oracle's books, audit and tampering verdicts."""
    from quant_research.markets import trend_account
    oracle = _tools_trend()
    dates, quotes, events = trend_market(seed)
    prepared = trend_account.PreparedQuotes(quotes, dates)
    options = dict(cost=cost, delay=delay, initial_cash=100000., open_target_policy=OPEN_POLICY if open_target else None)
    new_tables, new_audit = trend_account.replay(quotes, events, dates, trend_rule(seed, open_target), prepared=prepared, **options)
    old_tables, old_audit = oracle.replay(quotes, events, dates, trend_rule(seed, open_target), **options)
    same(new_tables, old_tables)
    assert new_audit == old_audit
    assert trend_account.audit(new_tables, quotes, events, cost=cost, initial_cash=100000., prepared=prepared) == old_audit
    for name, column, delta in (('fills', 'execution_price', 1e-6), ('positions', 'close', .01), ('daily_account', 'cash_after', 1.)):
        broken = {k: v.copy() for k, v in new_tables.items()}
        if broken[name].empty:
            continue
        broken[name].loc[broken[name].index[len(broken[name])//2], column] += delta
        with pytest.raises(AssertionError):
            trend_account.audit(broken, quotes, events, cost=cost, initial_cash=100000., prepared=prepared)
    with pytest.raises(AssertionError, match='other sessions'):
        trend_account.replay(quotes, events, dates[:-1], trend_rule(seed, open_target), prepared=prepared, **options)


def test_trend_quote_records_are_reused_only_for_identical_quotes():
    """EP-2 in the engine: one conversion per process, admitted only by an exact frame comparison."""
    from types import MappingProxyType
    from quant_research.markets import trend_account
    oracle = _tools_trend()
    dates, quotes, events = trend_market(5)
    options = dict(cost=1., delay=1, initial_cash=100000.)
    trend_account._RECORDS.clear()
    first, first_audit = trend_account.replay(quotes, events, dates, trend_rule(5, False), **options)
    entries = len(trend_account._RECORDS)
    again, again_audit = trend_account.replay(quotes, events, dates, trend_rule(5, False), **options)
    same(again, first)
    assert again_audit == first_audit and len(trend_account._RECORDS) == entries
    for changed in (quotes.assign(close=quotes.close*1.01), quotes.sample(frac=1, random_state=3)):
        new_tables, new_audit = trend_account.replay(changed, events, dates, trend_rule(5, False), **options)
        old_tables, old_audit = oracle.replay(changed, events, dates, trend_rule(5, False), **options)
        same(new_tables, old_tables)
        assert new_audit == old_audit
    assert not new_tables['positions'].empty
    priced = quotes.copy()
    priced['trade_date'] = pd.to_datetime(priced.trade_date).dt.strftime('%Y-%m-%d')
    records = trend_account._quote_records(priced, dates)
    assert isinstance(records, MappingProxyType)
    key = next(iter(records))
    with pytest.raises(TypeError):
        records[key]['close'] = 0.
    with pytest.raises(TypeError):
        records[key] = {}


# ---------------------------------------------------------------- EP-B5: performance gates against the oracles
def _best(call, repeat=2):
    """Least CPU time of a few calls with the cyclic collector paused, so neither other machine load
    nor the objects a long test session holds decide the comparison."""
    import gc
    best = None
    for _ in range(repeat):
        gc.collect()
        gc.disable()
        try:
            begin = time.process_time(); call(); spent = time.process_time()-begin
        finally:
            gc.enable()
        best = spent if best is None else min(best, spent)
    return best


def test_cash_account_is_at_least_1_3_times_as_fast_as_reference():
    # About 1.8-2.0 times measured alone; the policy-history normalization of the unchanged
    # execution_policy module is common to both and bounds the ratio.
    ref = lane_reference().cash
    market = cash_market(5, days=400)
    calendar = market.calendar
    frame = pd.DataFrame([{'formation_date': calendar[at], 'ts_code': code, 'target_weight': .16}
                          for at in range(1, len(calendar)-3) for code in CODES])  # daily top-ups: many open lots
    common = dict(initial_cash=2000000., start=calendar[0], end=calendar[-1])
    timings = {name: _best(lambda: module.replay(market, TargetPolicy(frame), **common))
               for name, module in (('new', cash_account), ('old', ref))}
    assert timings['new']*1.3 <= timings['old'], timings


def test_trend_engine_is_at_least_three_times_faster_than_tools_oracle():
    from quant_research.markets import trend_account
    oracle = _tools_trend()
    dates, quotes, events = trend_market(7, days=250)
    timings = {name: _best(lambda: module.replay(quotes, events, dates, trend_rule(7, False), initial_cash=100000.))
               for name, module in (('new', trend_account), ('old', oracle))}
    assert timings['new']*3 <= timings['old'], timings


def test_stock_actions_are_at_least_three_times_faster_than_reference():
    from quant_research.adapters import market_inputs
    ref = lane_reference().inputs
    rows = dividend_rows()
    big = pd.concat([rows.assign(ts_code=rows.ts_code.str.replace('.', f'{k}.', regex=False), end_date=str(20000000+k))
                     for k in range(400)], ignore_index=True)
    calendar = pd.bdate_range('2024-01-02', periods=30)
    codes = set(big.ts_code)
    timings = {name: _best(lambda: module.stock_actions(big.copy(), calendar, codes))
               for name, module in (('new', market_inputs), ('old', ref))}
    assert timings['new']*3 <= timings['old'], timings


# ---------------------------------------------------------------- EP-B5: where account engines live and run
ROOT = __import__('pathlib').Path(__file__).resolve().parents[1]
# Account engines (modules defining both replay and audit) that predate EP phase 2 in tools/. Frozen
# providers bind their exact bytes; a new engine belongs in src/quant_research/markets with an oracle.
LEGACY_TOOLS_ENGINES = {'tools/trend_account.py', 'tools/trend_framework_account.py', 'tools/trend_option_account.py',
                        'tools/trend_routed_account.py'}
# Every place that replays an account; new ones must go through the account workers of
# runner._run_campaign or be added here deliberately (EP-8).
ACCOUNT_ENTRIES = {('quant_research/continuity/execution.py', 'compute'),
                   ('quant_research/continuity/provider_pool.py', '_execute_job'),
                   ('quant_research/continuity/representative.py', 'validate_delivery'),
                   # Authorized AER reconstruction freezes a separately funded
                   # normal Base shadow per cohort through the same audited runner.
                   ('quant_research_signal_runtime/aer_cost_router.py', 'materialize_shadows'),
                   ('quant_research/runner.py', '_run_campaign')}


def test_no_new_account_engine_outside_src():
    import ast
    engines = set()
    for path in sorted(ROOT.glob('tools/**/*.py')):
        try:
            tree = ast.parse(path.read_bytes())
        except SyntaxError:
            continue
        if {'replay', 'audit'} <= {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}:
            engines.add(path.relative_to(ROOT).as_posix())
    assert engines == LEGACY_TOOLS_ENGINES, sorted(engines ^ LEGACY_TOOLS_ENGINES)


def test_accounts_are_replayed_only_from_known_entries():
    import ast
    sites = set()
    for path in sorted((ROOT/'src').rglob('*.py')):
        def visit(node, owner):
            for child in ast.iter_child_nodes(node):
                name = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else owner
                if isinstance(child, ast.Call) and (getattr(child.func, 'id', None) or getattr(child.func, 'attr', None)) == 'execute_account':
                    sites.add((path.relative_to(ROOT/'src').as_posix(), owner))
                visit(child, name)
        visit(ast.parse(path.read_bytes()), None)
    assert sites == ACCOUNT_ENTRIES, sorted(sites ^ ACCOUNT_ENTRIES)


def test_aer_shadow_entry_refuses_a_research_campaign(tmp_path):
    from quant_research.adapters.storage import write_json
    from quant_research.core.experiment import EvidenceError
    from quant_research_signal_runtime import aer_cost_router as router

    declaration, request = tmp_path/'declaration.json', tmp_path/'request.json'
    write_json(declaration, {})
    write_json(request, {'lane': 'adaptive_etf_rotation', 'execution': {'initial_cash': 50000.},
                         'mandate': {'purpose': 'research'}})
    target = tmp_path/'shadow'
    with pytest.raises(EvidenceError, match='explicit independent Base input scope'):
        router.materialize_shadows(router.reference(declaration), router.reference(request), target, workspace=tmp_path)
    assert not target.exists()


def test_timing_overview_reports_machine_share_and_account_processes(tmp_path):
    import json as _json
    from quant_research.adapters.research_efficiency import summarize
    at = lambda s: f'2026-01-01T00:{s//60:02d}:{s%60:02d}+00:00'
    base = {'run_id': 'r', 'lane': 'fixture'}
    rows = [dict(base, event='task_started', at=at(0)),
            dict(base, event='started', stage='account', span_id='a', at=at(10)),
            dict(base, event='completed', stage='account', span_id='a', at=at(20), elapsed_seconds=10., counters={'new_accounts': 2}),
            dict(base, event='started', stage='parallel_accounts', span_id='p', processes=4, at=at(15)),
            dict(base, event='completed', stage='parallel_accounts', span_id='p', processes=4, at=at(25), elapsed_seconds=10.),
            dict(base, event='started', stage='first-review', span_id='r', at=at(30)),
            dict(base, event='completed', stage='first-review', span_id='r', at=at(90), elapsed_seconds=60.),
            dict(base, event='task_finished', status='completed', at=at(100))]
    path = tmp_path/'task.jsonl'
    path.write_text('\n'.join(_json.dumps(r) for r in rows), encoding='utf-8')
    row = summarize([path])['overview'][0]
    assert row['machine_seconds'] == 15. and row['machine_fraction'] == .15 and row['account_seconds'] == 15.
    assert row['seconds_per_new_account'] == 7.5 and row['account_processes'] == 4

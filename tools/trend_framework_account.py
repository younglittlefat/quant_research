"""T42's original order policy with the selected retest's exact cash costs.

The original replay bytecode is bound to a private globals dictionary. Only
commission and affordability consume the new cost contract; source modules,
daily order policy, target sizing and corporate-action clocks are unchanged.
"""
from types import FunctionType
from fractions import Fraction
import math

import numpy as np
import pandas as pd

from quant_research.core.audit import _equal
from quant_research.core.source_audit import etf_sources
from quant_research.markets import etf_account as native
from quant_research.markets.etf_session import audit_session, session_quotes
from trend_account import ACTION_COLUMNS, FILL_COLUMNS, POSITION_COLUMNS
from trend_review import attribute


def commission(quantity, price, cost_bps):
    if not quantity:
        return 0.
    slip = (cost_bps - 3) / 10000
    fill = price * (1 + math.copysign(slip, quantity))
    return max(5., abs(quantity * fill) * .0003) + abs(quantity * price) * slip


def _bound_replay():
    namespace = dict(native.replay_account.__globals__)
    namespace['commission'] = commission
    namespace['affordable_quantity'] = FunctionType(native.affordable_quantity.__code__, namespace,
                                                    native.affordable_quantity.__name__)
    function = FunctionType(native.replay_account.__code__, namespace, native.replay_account.__name__,
                            native.replay_account.__defaults__, native.replay_account.__closure__)
    function.__kwdefaults__ = dict(native.replay_account.__kwdefaults__)
    return function


def market_inputs(source, dates, symbols):
    rows = source.copy()
    rows['trade_date'] = pd.to_datetime(rows.trade_date)
    assert not rows.duplicated(['trade_date', 'ts_code']).any()
    def matrix(column):
        return rows.pivot(index='trade_date', columns='ts_code', values=column).reindex(index=dates, columns=symbols)
    quotes = {key: matrix(column) for key, column in [('open', 'observed_open'), ('close', 'observed_close'),
        ('pre_close', 'observed_pre_close'), ('volume', 'volume_shares')]}
    eligible = matrix('source_checks_passed').eq(True) & ~matrix('opening_halt').eq(True) & ~matrix('full_session_halt').eq(True)
    eligible &= quotes['open'].notna() & quotes['volume'].gt(0)
    session = dict(clock='scheduled_0930', eligible=eligible,
                   valuation_open=matrix('open'), valuation_close=matrix('close'))
    return quotes, session


def replay(targets, quotes, session, actions, *, item_id, decisions, cost=1., delay=1, initial_cash=100000.):
    assert cost in (1., 2.) and delay in (1, 2) and initial_cash == 100000.
    dividends = pd.DataFrame(actions['dividends'], columns=native.DIVIDEND_COLUMNS)
    dividends = dividends[pd.to_datetime(dividends.record_date).isin(targets.index)].copy()
    splits = [e for e in actions['splits'] if pd.Timestamp(e['record_date']) in targets.index
              and pd.Timestamp(e['effective_date']) in targets.index]
    basis = {key: value for key, value in actions['dividend_share_actions'].items() if key in set(dividends.event_id)}
    def kernel_action(event):
        event=dict(event)
        if isinstance(event.get('ratio'),str) and event.get('rounding')=='exact_integer':
            ratio=Fraction(event['ratio'])
            if ratio.denominator==1 and ratio.numerator>=2:event['ratio']=ratio.numerator
        return event
    splits=[kernel_action(event) for event in splits]
    basis={key:kernel_action(event) for key,event in basis.items()}
    result = _bound_replay()(targets, quotes, dividends=dividends, split_events=splits,
        dividend_share_actions=basis, item_id=item_id, cost_bps=8 if cost == 1 else 13,
        target_event_dates=decisions, initial_cash=initial_cash, execution_lag=delay, session=session)
    # Preserve original raw-open monetary-cost ledgers alongside the normalized
    # adverse-price/brokerage representation. Both represent identical cash.
    tables = normalize(result, cost=cost, delay=delay, initial_cash=initial_cash)
    report = audit(tables, quotes, session, dividends, splits, basis, cost=cost, delay=delay, initial_cash=initial_cash)
    return tables, report


def normalize(result, *, cost, delay, initial_cash):
    tables = {'native_' + name: value.copy() for name, value in result.items() if isinstance(value, pd.DataFrame)}
    for table in tables.values():
        if 'split_ratio' in table:
            table['split_ratio'] = table.split_ratio.astype('string')
    equity = result['daily_equity']
    orders, held, actions = (result[k] for k in ['order_ledger', 'holding_ledger', 'corporate_action_ledger'])
    fills = []
    for number, row in enumerate(orders.itertuples(), 1):
        quantity = int(row.filled_shares)
        price = row.execution_price * (1 + (1 if row.side == 'buy' else -1) * cost * .0005)
        brokerage = max(5., abs(quantity * price) * .0003) if quantity else 0.
        fills.append(dict(trade_date=str(row.trade_date.date()), formation_date=str(row.signal_date.date()),
            order_id=str(number), ts_code=row.ts_code, side=row.side, requested_quantity=int(row.requested_shares),
            fill_quantity=quantity, cancelled_quantity=int(row.requested_shares) - quantity,
            open=row.execution_price, execution_price=price, fill_notional=quantity * price if quantity else 0.,
            cost=brokerage, slippage_cost=abs(quantity * row.execution_price) * cost * .0005 if quantity else 0.,
            reason=row.reason, status='filled' if quantity else 'unfilled'))
    fills = pd.DataFrame(fills, columns=FILL_COLUMNS)
    movements = []
    for row in actions.itertuples():
        split = row.phase == 'split_pre_open'
        pay = row.phase in {'pay_close', 'pay_close_non_session'}
        ex = row.phase == 'ex_receivable'
        if not (split or pay or ex):
            continue
        movements.append(dict(trade_date=str(row.posting_session.date()), ts_code=row.ts_code,
            kind='split' if split else 'dividend_pay' if pay else 'dividend_ex',
            quantity_before=int(row.shares_before) if split else 0, quantity_after=int(row.shares_after) if split else 0,
            position_adjustment=int(row.shares_delta) if split else 0,
            share_ratio=float(row.split_ratio) if split else 1., rounding='source_declared' if split else 'none',
            cash_paid=float(row.entitlement_cny) if pay else 0.,
            receivable_delta=float(row.entitlement_cny) * (1 if ex else -1 if pay else 0)))
    movements = pd.DataFrame(movements, columns=ACTION_COLUMNS)
    by_day = {str(day.date()): frame.set_index('ts_code') for day, frame in held.groupby('trade_date')} if len(held) else {}
    positions, previous = [], {}
    for row in equity.itertuples():
        day = str(row.trade_date.date())
        current = by_day.get(day, pd.DataFrame())
        after = current.shares.to_dict() if len(current) else {}
        df = fills[fills.trade_date.eq(day)]
        da = movements[movements.trade_date.eq(day)]
        for code in sorted(set(previous) | set(after)):
            q = after.get(code, 0)
            value = float(current.loc[code, 'market_value_cny']) if q else 0.
            positions.append(dict(trade_date=day, ts_code=code, position_before=previous.get(code, 0),
                position_adjustment=int(da.loc[da.ts_code.eq(code), 'position_adjustment'].sum()),
                fill_quantity=int(df.loc[df.ts_code.eq(code), 'fill_quantity'].sum()), position_after=q,
                close=value / q if q else np.nan, market_value=value))
        previous = after
    positions = pd.DataFrame(positions, columns=POSITION_COLUMNS)
    dates = equity.trade_date.dt.strftime('%Y-%m-%d')
    def summed(frame, column):
        return frame.groupby('trade_date')[column].sum().reindex(dates, fill_value=0.).to_numpy()
    cash_before = np.r_[initial_cash, equity.cash_cny.to_numpy()[:-1]]
    daily = pd.DataFrame(dict(trade_date=dates, cash_before=cash_before,
        signed_fill_notional=summed(fills, 'fill_notional'), cost=summed(fills, 'cost'),
        settlement_cashflow=summed(movements, 'cash_paid'), cash_after=equity.cash_cny.to_numpy(),
        receivables=equity.receivable_cny.to_numpy(), market_value=summed(positions, 'market_value'),
        reported_nav=equity.nav_cny.to_numpy(), position_count=equity.position_count.to_numpy(), nav=equity.nav.to_numpy()))
    tables.update(daily_account=daily, positions=positions, fills=fills, corporate_actions=movements,
        daily_equity=pd.DataFrame(dict(trade_date=equity.trade_date, equity=equity.nav_cny, daily_return=equity.daily_return)),
        execution_contract=pd.DataFrame([dict(initial_cash=initial_cash, delay=delay, cost=cost,
            engine_version='t42_original_daily_policy_common_cost_v2',
            cost_contract='3bps brokerage on adverse fill notional, minimum CNY5; adverse price5/10bps',
            original_account_version=result['account_version'], dividend_payment_clock='pay_date_close',
            policy_min_notional=result['execution_policy']['min_notional'])]))
    return tables


def audit(tables, quotes, session, dividends, splits, basis, *, cost, delay, initial_cash):
    native_result = {name.removeprefix('native_'): value for name, value in tables.items() if name.startswith('native_')}
    source_report = etf_sources(native_result, dividends, splits, basis)
    session_report = audit_session(native_result, session)
    marks, _ = session_quotes(quotes, session)
    native_daily = native_result['daily_equity'].set_index('trade_date')
    daily, fills, positions, actions = [tables[k] for k in ['daily_account', 'fills', 'positions', 'corporate_actions']]
    checks = []
    def same(a, b, reason, tolerance=1e-6):
        checks.append(_equal(a, b, layer='t42_account', reason=reason, tolerance=tolerance))
    dates = pd.DatetimeIndex(pd.to_datetime(daily.trade_date))
    assert dates.is_unique and dates.is_monotonic_increasing
    contract = tables['execution_contract'].iloc[0]
    assert contract.initial_cash == initial_cash and contract.cost == cost and contract.delay == delay
    same(daily.cash_before, np.r_[initial_cash, daily.cash_after.to_numpy()[:-1]], 'cash continuity')
    same(daily.cash_before - daily.signed_fill_notional - daily.cost + daily.settlement_cashflow, daily.cash_after, 'cash movements')
    same(daily.cash_after + daily.receivables + daily.market_value, daily.reported_nav, 'asset identity')
    same(daily.reported_nav, native_daily.nav_cny, 'normalized native NAV')
    same(daily.cash_after, native_daily.cash_cny, 'normalized native cash')
    same(daily.receivables, native_daily.receivable_cny, 'normalized native receivables')
    prior_nav = np.r_[initial_cash, daily.reported_nav.to_numpy()[:-1]]
    same(daily.reported_nav / prior_nav - 1., tables['daily_equity'].daily_return, 'daily return', 1e-12)
    assert daily.cash_after.ge(-1e-7).all() and daily.receivables.ge(-1e-7).all() and daily.reported_nav.gt(0).all()
    assert len(fills) == len(native_result['order_ledger'])
    native_orders = list(native_result['order_ledger'].itertuples())
    for number, row in enumerate(fills.itertuples()):
        original = native_orders[number]
        day, formed = pd.Timestamp(row.trade_date), pd.Timestamp(row.formation_date)
        assert dates.get_loc(day) - dates.get_loc(formed) == delay
        assert int(row.fill_quantity) == original.filled_shares and row.requested_quantity == original.requested_shares
        assert row.ts_code == original.ts_code and row.side == original.side
        assert row.requested_quantity == row.fill_quantity + row.cancelled_quantity
        same(row.open, marks['open'].at[day, row.ts_code], 'order mark')
        direction = 1 if row.side == 'buy' else -1
        assert np.sign(row.requested_quantity) == direction
        price = row.open * (1 + direction * 5 * cost / 10000)
        fee = max(abs(row.fill_quantity) * price * 3 / 10000, 5.) if row.fill_quantity else 0.
        same(row.execution_price, price, 'adverse execution price', 1e-10)
        same(row.cost, fee, 'brokerage', 1e-9)
        same(row.fill_notional, row.fill_quantity * price if row.fill_quantity else 0., 'signed fill cash')
        same(original.commission_cny, fee + row.slippage_cost, 'monetary cost representation')
        if row.fill_quantity:
            assert session['eligible'].at[day, row.ts_code] and (direction < 0 or row.fill_quantity % 100 == 0)
    for row in positions.itertuples():
        assert row.position_after >= 0 and row.position_before + row.position_adjustment + row.fill_quantity == row.position_after
        if row.position_after:
            same(row.market_value, row.position_after * marks['close'].at[pd.Timestamp(row.trade_date), row.ts_code], 'held source mark')
    def summed(frame, column):
        return frame.groupby('trade_date')[column].sum().reindex(daily.trade_date, fill_value=0.).to_numpy()
    same(summed(fills, 'fill_notional'), daily.signed_fill_notional, 'filled notional totals')
    same(summed(fills, 'cost'), daily.cost, 'brokerage totals')
    same(summed(actions, 'cash_paid'), daily.settlement_cashflow, 'settlement totals')
    same(summed(positions, 'market_value'), daily.market_value, 'holdings totals')
    same(summed(fills, 'cost') + summed(fills, 'slippage_cost'), native_daily.commission_cny, 'native cost totals')
    # Reconstruct every source event and each day's actual units/cash without
    # relying on the emitted corporate-action ledger being complete.
    units, recorded, paid, receivable, cash = {}, {}, set(), 0., float(initial_cash)
    cash_events = dividends.to_dict('records')
    def converted(quantity, event):
        value = Fraction(str(event['ratio'])) * int(quantity)
        rounding = event.get('rounding', 'exact_integer')
        if rounding in {'ceiling_integer', 'ceiling_integer_after_decimal_multiplication', 'ceil'}:
            return math.ceil(value)
        if rounding in {'floor_integer', 'floor'}:
            return math.floor(value)
        assert value.denominator == 1
        return int(value)
    for day, row in zip(dates, daily.itertuples(), strict=True):
        for event in splits:
            if pd.Timestamp(event['effective_date']) == day:
                units[event['ts_code']] = converted(units.get(event['ts_code'], 0), event)
        for event in cash_events:
            key = event['event_id']
            if key in recorded and key not in paid and pd.Timestamp(event['pay_date']) < day:
                cash += recorded[key]
                receivable -= recorded[key]
                paid.add(key)
            if pd.Timestamp(event['ex_date']) == day:
                assert key in recorded
                receivable += recorded[key]
        same(cash, native_daily.at[day, 'cash_available_at_open_cny'], 'source payment availability at open')
        for fill in fills[fills.trade_date.eq(row.trade_date)].itertuples():
            quantity = int(fill.fill_quantity)
            if quantity < 0:
                assert -quantity <= units.get(fill.ts_code, 0)
            cash -= fill.fill_notional + fill.cost
            units[fill.ts_code] = units.get(fill.ts_code, 0) + quantity
            same(cash, native_orders[int(fill.order_id) - 1].cash_after, 'ordered cash movement')
            assert cash >= -1e-7
        for event in cash_events:
            key = event['event_id']
            if pd.Timestamp(event['record_date']) == day:
                quantity = units.get(event['ts_code'], 0)
                if key in basis:
                    quantity = converted(quantity, basis[key])
                recorded[key] = quantity * float(event['cash_per_share'])
            if pd.Timestamp(event['pay_date']) == day:
                assert key in recorded and key not in paid
                cash += recorded[key]
                receivable -= recorded[key]
                paid.add(key)
        actual = positions[positions.trade_date.eq(row.trade_date) & positions.position_after.gt(0)]
        assert {k: v for k, v in units.items() if v} == dict(zip(actual.ts_code, actual.position_after))
        same(cash, row.cash_after, 'source-reconstructed cash')
        same(receivable, row.receivables, 'source-reconstructed receivables')
    attribution, _ = attribute(tables)
    return dict(status='passed', checks=len(checks), max_residual_cny=max(checks, default=0.),
        days=len(daily), orders=len(fills), source_actions=source_report, execution_session=session_report,
        attribution=attribution, boundary='Original T42 order sizing/policy and pay-close dividends. Exact common price/fee costs; historical source clock and original strategy failures remain.')

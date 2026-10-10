"""The historical FSTA capital exposes a real all-cash affordability boundary."""
import math

import pandas as pd

from quant_research.markets.weight_account import (
    ExecutionPolicy, ExecutionQuote, FrozenOrder, execute_pending_orders,
)


def fill(cash, weight):
    price = 10.036856249115854  # Persisted synthetic A0 open in the FSTA campaign fixture.
    day = pd.Timestamp('2024-01-03')
    quantity = cash * weight / price
    order = FrozenOrder('order', 'formation', day - pd.Timedelta(days=1), day,
                        'A0', 'buy', quantity, price, quantity * price, quantity)
    result = execute_pending_orders([order], {'A0': ExecutionQuote(price, price)},
        positions={}, cash=cash, trade_date=day, policy=ExecutionPolicy(cost_bps=10))
    return result, price, quantity


def test_fsta_full_cash_buy_never_spends_more_than_one_hundred_million():
    cash = 100_000_000.
    result, price, requested = fill(cash, 1.)
    row = result.ledger_rows[0]
    assert 0 <= result.cash < .000001
    assert row['fill_notional'] + row['cost'] <= cash
    affordable = cash / (price * 1.001)
    old_notional = affordable * price
    assert cash - (old_notional + old_notional * .001) < -1e-9
    assert 0 <= affordable - row['fill_quantity'] <= 4 * math.ulp(affordable)
    assert result.positions['A0'] == row['fill_quantity']
    assert row['remaining_quantity'] == requested - row['fill_quantity']
    assert result.cash == cash - row['fill_notional'] - row['cost'] or math.isclose(
        result.cash, cash - row['fill_notional'] - row['cost'], abs_tol=math.ulp(cash))


def test_cash_buffer_fill_keeps_existing_quantity_and_cost():
    cash = 100_000_000.
    result, price, requested = fill(cash, .7)
    row = result.ledger_rows[0]
    assert row['fill_quantity'] == requested
    assert row['cost'] == abs(requested * price) * .001
    assert result.cash == cash - (requested * price + row['cost'])


def test_cash_tolerance_addition_cannot_hide_one_ulp_overspend():
    cash, price = 10_000_000., 7.3
    affordable = cash / (price * 1.002)
    debit = affordable * price * 1.002
    # cash + tolerance rounds up to the debit, even though the subtraction
    # still violates that same tolerance. The fill must move toward zero.
    notional = affordable * price
    debit = notional + notional * .002
    assert debit - cash > 1e-9 and debit <= cash + 1e-9
    day = pd.Timestamp('2020-02-03')
    quantity = cash / price
    order = FrozenOrder('ulp', 'formation', day - pd.Timedelta(days=1), day,
                        'A0', 'buy', quantity, price, quantity * price, quantity)
    result = execute_pending_orders([order], {'A0': ExecutionQuote(price, price)},
        positions={}, cash=cash, trade_date=day, policy=ExecutionPolicy(cost_bps=20))
    row = result.ledger_rows[0]
    assert row['fill_notional'] + row['cost'] <= cash
    assert result.cash >= 0
    assert 0 < affordable - row['fill_quantity'] <= 4 * math.ulp(affordable)

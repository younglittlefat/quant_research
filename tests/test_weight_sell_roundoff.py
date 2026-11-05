"""Converging exchange sells must conserve the actually held aggregate units."""
import pandas as pd
import pytest

from quant_research.markets.weight_account import (
    ExecutionPolicy, ExecutionQuote, FrozenOrder, execute_pending_orders,
)
from quant_research.markets.weight_integrity import ExecutionIntegrityError


def orders(quantities):
    day = pd.Timestamp('2026-10-29')
    return [FrozenOrder(str(i), 'formation', day, day, 'NEW', 'sell', -q,
                        29.513824, -q*29.513824, -q)
            for i, q in enumerate(quantities)]


def execute(quantities, held):
    return execute_pending_orders(orders(quantities), {'NEW': ExecutionQuote(29.513824, 29.513824)},
        positions={'NEW': held}, cash=1e6, trade_date=pd.Timestamp('2026-10-29'),
        policy=ExecutionPolicy(cost_bps=20))


def test_saved_converging_exchange_sells_close_the_held_aggregate_without_short():
    first, second = 34884.84125513455, 25768.50252720076
    held = first+second
    assert second-(held-first) > ExecutionPolicy(20).quantity_tolerance
    result = execute([first, second], held)
    assert result.positions == {} and result.pending_orders == ()
    assert [r['fill_quantity'] for r in result.ledger_rows] == [-first, -second]
    assert all(r['remaining_quantity'] == 0 for r in result.ledger_rows)
    assert sum(r['fill_quantity'] for r in result.ledger_rows) == -held
    assert result.cash == 1e6 - sum(r['fill_notional']+r['cost'] for r in result.ledger_rows)


@pytest.mark.parametrize('quantities,held', [([2.], 1.), ([1., 2.], 2.),
    ([34884.84125513455, 25768.50252720076], 60653.34378233529)])
def test_real_aggregate_oversell_still_raises_with_original_tolerance(quantities, held):
    with pytest.raises(ExecutionIntegrityError, match='UNDECLARED_SHORT_POSITION'):
        execute(quantities, held)


def test_successful_normal_path_retains_the_original_arithmetic():
    held, first, second = 100000., 12345.123456, 23456.234567
    result = execute([first, second], held)
    assert result.positions['NEW'] == (held-first)-second
    expected = 1e6
    for q in (first, second):
        notional = -q*29.513824
        expected -= notional+abs(notional)*.002
    assert result.cash == expected

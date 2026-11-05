"""Causal board marks and frozen cohort selection at the account boundary."""
import pandas as pd
import pytest

from quant_research_signal_runtime.market import board_execution_marks


def inputs():
    days = pd.bdate_range('2025-01-02', periods=5)
    prices = pd.DataFrame({'trade_date': days, 'ts_code': 'OLD', 'open': 9., 'close': 9.,
        'is_suspended': False, 'is_delisted': True, 'up_limit': 10., 'down_limit': 8., 'adv20': 100.})
    event = dict(kind='board', old_symbol='OLD', new_symbol='NEW', effective_date=str(days[0].date()),
        release_date=str(days[2].date()), last_known_old_raw_close=2.,
        last_known_old_raw_date='2024-12-31', old_factor=3., ratio=2., new_factor=1.)
    history = pd.DataFrame({'trade_date': [days[2], days[4]], 'successor_code': 'NEW',
                           'open_cny_raw_share': [4., 8.], 'close_cny_raw_share': [5., 10.]})
    return prices, [event], history


def test_board_marks_preserve_units_and_causality():
    prices, events, history = inputs()
    original = prices.copy(deep=True)
    result, notes = board_execution_marks(prices, events, history, end=prices.trade_date.max())
    old, new = result[result.ts_code.eq('OLD')], result[result.ts_code.eq('NEW')]
    assert old.open.tolist() == [12., 12., 24., 30., 48.]
    assert old.close.tolist() == [12., 12., 30., 30., 60.]
    assert new.open.tolist() == [4., 5., 8.]
    assert new.close.tolist() == [5., 5., 10.]
    assert result.is_suspended.all() and not result.is_delisted.any()
    assert not notes.execution_allowed.any()
    # Changing a future close must not change any earlier open or close.
    history.loc[1, 'close_cny_raw_share'] = 1000.
    changed, _ = board_execution_marks(prices, events, history, end=prices.trade_date.max())
    pd.testing.assert_frame_equal(result[result.trade_date.lt(prices.trade_date.max())],
                                  changed[changed.trade_date.lt(prices.trade_date.max())])
    pd.testing.assert_frame_equal(prices, original)


@pytest.mark.parametrize('fault,match', [
    ('duplicate', 'duplicate execution quote'),
    ('release', 'release witness differs'),
    ('incumbent', 'incumbent successor'),
])
def test_invalid_board_witness_is_rejected(fault, match):
    prices, events, history = inputs()
    if fault == 'duplicate':
        prices = pd.concat([prices, prices.iloc[:1]], ignore_index=True)
    elif fault == 'release':
        history = history.iloc[1:]
    else:
        prices = pd.concat([prices, prices.iloc[2:3].assign(ts_code='NEW')], ignore_index=True)
    with pytest.raises(ValueError, match=match):
        board_execution_marks(prices, events, history, end=prices.trade_date.max())

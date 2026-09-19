import numpy as np
import pandas as pd
import pytest

from quant_research.core.audit import audit_cash_account
from quant_research.core.experiment import EvidenceError
from quant_research.markets.book import CashMarket, TargetPolicy
from quant_research.markets.cash_account import replay
from quant_research.markets.trading_units import BOARD, buy_quantity, sale_quantity


def market_and_targets(code='688001.SH'):
    days = pd.date_range('2024-03-25', periods=5, freq='B')
    arrays = {name:np.full((5,1),value) for name,value in
              {'open':10.,'close':10.,'pre_close':10.,'volume':100000.,'adv20':1e8,'up_limit':12.,'down_limit':8.}.items()}
    market = CashMarket(days,[code],{code},arrays,[],[],set(),{}, {})
    targets = pd.DataFrame({'formation_date':[days[0],days[2]],'ts_code':[code,code], 'target_weight':[.251,0.]})
    return market,targets


def test_star_quantity_boundaries_and_whole_balance_exit():
    assert buy_quantity(199,'688001.SH',BOARD) == 0
    assert buy_quantity(251,'688001.SH',BOARD) == 251
    assert buy_quantity(100000,'688001.SH',BOARD) == 50000
    assert sale_quantity(199,251,'688001.SH',BOARD) == 0
    assert sale_quantity(151,151,'688001.SH',BOARD) == 151
    assert sale_quantity(251,251,'688001.SH',BOARD) == 251
    assert buy_quantity(251,'300001.SZ',BOARD) == 200


def test_star_replay_and_independent_audit_follow_explicit_rules():
    market,targets = market_and_targets()
    result = replay(market,TargetPolicy(targets),initial_cash=10000,start=market.calendar[0],end=market.calendar[-1],execution_units=BOARD)
    buys = result['orders'].query('fill_quantity > 0')
    assert buys.fill_quantity.tolist() == [250]
    assert result['orders'].query('fill_quantity < 0').fill_quantity.tolist() == [-250]
    assert audit_cash_account(result,initial_cash=10000,execution_units=BOARD)['status'] == 'passed'
    with pytest.raises(EvidenceError,match='non-round-lot'):
        audit_cash_account(result,initial_cash=10000)


def test_mainboard_account_exactly_unchanged_when_board_rule_selected():
    market,targets = market_and_targets('600000.SH')
    kwargs = dict(initial_cash=10000,start=market.calendar[0],end=market.calendar[-1])
    original = replay(market,TargetPolicy(targets),**kwargs)
    board = replay(market,TargetPolicy(targets),execution_units=BOARD,**kwargs)
    for name in original:
        pd.testing.assert_frame_equal(original[name],board[name],check_exact=True)


def test_legacy_star_history_keeps_original_100_share_convention():
    market,targets = market_and_targets()
    result = replay(market,TargetPolicy(targets),initial_cash=10000,start=market.calendar[0],end=market.calendar[-1])
    assert result['orders'].query('fill_quantity > 0').fill_quantity.tolist() == [200]
    assert audit_cash_account(result,initial_cash=10000)['status'] == 'passed'

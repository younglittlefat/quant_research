import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research.lanes.capital import initial_cash_for
from quant_research.lanes.fire_reference import DailyCarryPolicy
from quant_research.runner import account_identity


def test_fire_default_only_changes_new_fire_capital():
    assert initial_cash_for('bank_fire_cashflow') == 1_000_000
    assert initial_cash_for('bank_fire_cashflow', 50_000) == 50_000
    assert initial_cash_for('trend_following') == 100_000
    assert initial_cash_for('adaptive_etf_rotation') == 50_000


def test_deployed_daily_carry_uses_prior_known_targets_and_preserves_drift():
    targets = pd.DataFrame({'formation_date': ['2020-01-02', '2020-01-06'],
                            'ts_code': ['A', 'B'], 'target_weight': [.5, .7]})
    policy = DailyCarryPolicy(targets)
    request = policy.requests(pd.Timestamp('2020-01-03'), pd.Timestamp('2020-01-06'), {'OLD': 100})
    assert request['A']['target_weight'] == .5
    assert request['OLD']['target_weight'] == 0
    assert 'B' not in request
    assert policy.requests(pd.Timestamp('2020-01-06'), pd.Timestamp('2020-01-07'), {'A': 100})['A']['target_weight'] == 0
    with pytest.raises(EvidenceError, match='target known'):
        policy.requests(pd.Timestamp('2020-01-01'), pd.Timestamp('2020-01-02'), {})


def test_daily_targets_reject_future_and_duplicate_definitions():
    frame = pd.DataFrame({'formation_date': ['2020-01-02'], 'ts_code': ['A'], 'target_weight': [.5]})
    with pytest.raises(EvidenceError, match='duplicate'):
        DailyCarryPolicy(pd.concat([frame, frame]))
    with pytest.raises(EvidenceError, match='does not precede'):
        DailyCarryPolicy(frame).requests(pd.Timestamp('2020-01-02'), pd.Timestamp('2020-01-02'), {})


def test_funded_fire_cost_proxy_audits_price_lots_and_statutory_fees_separately():
    import numpy as np
    from quant_research.core.audit import audit_cash_account
    from quant_research.core.source_audit import cash_sources
    from quant_research.markets import cash_account
    from quant_research.markets.book import CashMarket, TargetPolicy

    dates = pd.bdate_range('2026-01-05', periods=4)
    symbol = '601939.SH'
    arrays = {key: np.full((len(dates), 1), value) for key, value in
              {'open': 10., 'close': 10., 'adv20': 100000., 'volume': 10000.,
               'up_limit': 11., 'down_limit': 9., 'pre_close': 10.}.items()}
    market = CashMarket(dates, [symbol], {symbol}, arrays, [], [], set(), {}, {})
    policy = TargetPolicy(pd.DataFrame({'formation_date': dates[:2], 'ts_code': symbol, 'target_weight': [.15, 0.]}))
    tables = cash_account.replay(market, policy, initial_cash=10000., start=str(dates[1]), end=str(dates[-1]),
                                 cost_multiple=2., slippage_bps=10, statutory_fixed=True)
    orders = tables['orders'].loc[lambda frame: frame.fill_quantity.ne(0)]
    assert orders.fill_quantity.tolist() == [100, -100]
    assert orders.execution_price.tolist() == pytest.approx([10.01, 9.99])
    assert orders.slippage_cny.tolist() == pytest.approx([1., 1.])
    assert orders.fee_cny.tolist() == pytest.approx([5.01001, 5.50949])
    assert audit_cash_account(tables, initial_cash=10000.)['status'] == 'passed'
    assert cash_sources(tables, market, cost_multiple=2., slippage_bps=10, statutory_fixed=True)['status'] == 'passed'
    tables['orders'].loc[orders.index[0], 'slippage_cny'] = 0.
    with pytest.raises(EvidenceError, match='slippage attribution'):
        cash_sources(tables, market, cost_multiple=2., slippage_bps=10, statutory_fixed=True)

    arrays['up_limit'][1, 0] = 10.005
    guarded = cash_account.replay(market, policy, initial_cash=10000., start=str(dates[1]), end=str(dates[-1]),
                                  cost_multiple=2., slippage_bps=10, statutory_fixed=True)
    assert guarded['orders'].iloc[0].status == 'slippage_stock_price_limit'
    assert not guarded['orders'].fill_quantity.ne(0).any()

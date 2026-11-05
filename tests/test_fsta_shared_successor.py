from copy import deepcopy

import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research.lanes.fsta import FSTAResearch
from quant_research.markets.weight_account import (
    ShareExchange, prepare_share_exchange_prices, simulate_weight_target_portfolio,
)


def example():
    days = pd.to_datetime(['2026-09-30', '2026-10-08', '2026-10-16', '2026-10-19',
                           '2026-10-28', '2026-10-29', '2026-10-30', '2026-11-05'])
    events = [ShareExchange('dongxing', 'A', 'NEW', '2026-10-16', '2026-10-19', '2026-10-29',
                            1.1611, 1.0363, .4376, 'a'*64, 20*1.1611*.4376/1.0363),
              ShareExchange('cinda', 'B', 'NEW', '2026-10-16', '2026-10-19', '2026-10-29',
                            1.0152, 1.0363, .5210, 'b'*64, 20*1.0152*.5210/1.0363)]
    quotes = {'A': 20*events[0].unit_ratio, 'B': 20*events[1].unit_ratio, 'NEW': 20.}
    prices = pd.DataFrame([{'trade_date': d, 'ts_code': code, 'open': price, 'close': price,
                           'is_suspended': code != 'NEW' and d >= pd.Timestamp('2026-10-19'),
                           'is_delisted': False, 'adv20': 1e12, 'up_limit': float('inf'), 'down_limit': -float('inf')}
                          for d in days for code, price in quotes.items()])
    prices = prepare_share_exchange_prices(prices, events)
    targets = pd.DataFrame([('2026-09-30', 'A', .3), ('2026-09-30', 'B', .3), ('2026-09-30', 'NEW', .2),
                            ('2026-10-16', 'A', 0.), ('2026-10-16', 'B', 0.), ('2026-10-16', 'NEW', .1)],
                           columns=['formation_date', 'ts_code', 'target_weight'])
    daily, held, orders, integrity = simulate_weight_target_portfolio(prices, targets,
        cost_bps=0, declared_aum=1e8, return_integrity=True, share_exchanges=events)
    account = FSTAResearch.__new__(FSTAResearch)
    account.prices, account.initial_cash, account.share_exchanges, account.calendar = prices, 1e8, events, days
    return account, {'daily_equity': daily, 'holdings': held, 'trade_ledger': orders}, targets, integrity


def test_two_rights_to_one_incumbent_preserve_cash_value_and_independent_full_audit():
    account, result, targets, integrity = example()
    audit = account.audit(result, targets, cost=0)
    assert audit['status'] == 'passed'
    assert audit['noncash_transfers']['events'] == 2
    assert integrity['noncash_transfer_audit']['events'] == 2
    assert result['daily_equity'].nav.eq(1.).all()
    held = result['holdings']
    release = held.loc[held.trade_date.eq(pd.Timestamp('2026-10-29'))]
    assert release.noncash_transfer_cny.sum() == pytest.approx(0., abs=1e-5)
    assert release.loc[release.ts_code.eq('NEW'), 'market_value'].iloc[0] == pytest.approx(1e7)
    orders = result['trade_ledger']
    sales = orders.loc[orders.trade_date.eq(pd.Timestamp('2026-10-29')) & orders.fill_quantity.lt(0)]
    assert set(sales.exchange_event_id) == {'dongxing', 'cinda'}


@pytest.mark.parametrize('field', ['position_adjustment', 'noncash_transfer_cny'])
def test_balanced_book_cannot_hide_one_missing_incoming_right(field):
    account, result, targets, _ = example()
    changed = deepcopy(result)
    held = changed['holdings']
    mask = held.trade_date.eq(pd.Timestamp('2026-10-29')) & held.ts_code.eq('NEW')
    held.loc[mask, field] *= .5
    with pytest.raises(EvidenceError, match='noncash .* differs'):
        account.audit(changed, targets, cost=0)

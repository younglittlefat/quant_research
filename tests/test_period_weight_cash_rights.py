from copy import deepcopy

import pandas as pd
import pytest

from quant_research.continuity.period_coverage import analyze
from quant_research.core.experiment import EvidenceError, canonical_hash


def saved_rights_book():
    dates = pd.to_datetime(['2025-01-02', '2025-01-03', '2025-01-06', '2025-01-07'])
    wealth = pd.Series([100., 105., 105., 107.])
    tables = {
        'daily_equity': pd.DataFrame({'trade_date': dates, 'nav': wealth / 100.,
            'daily_return': wealth.pct_change().fillna(0.), 'segregated_claim_cny': [0., 5., 5., 7.]}),
        'holdings': pd.DataFrame({'trade_date': dates, 'ts_code': 'OLD', 'market_value': 100.}),
        'trade_ledger': pd.DataFrame({'trade_date': [dates[0]], 'ts_code': ['OLD'],
            'fill_notional': [100.], 'cost': [0.]}),
        'segregated_cash_rights': pd.DataFrame([
            (dates[1], 'first', 'OLD', 5.), (dates[2], 'first', 'OLD', 5.),
            (dates[3], 'first', 'OLD', 5.), (dates[3], 'second', 'OLD', 2.),
        ], columns=['trade_date', 'event_id', 'old_symbol', 'amount_cny']),
    }
    plan = {'sessions': [str(d.date()) for d in dates], 'as_of': '2025-01-07T16:01:00+08:00',
        'regimes': [{'id': 'unchanged_claim', 'start': '2025-01-06', 'end': '2025-01-06'}]}
    plan['plan_sha256'] = canonical_hash(plan)
    return tables, {'initial_cash': 100.}, plan


def test_segregated_rights_contribute_once_without_becoming_cash_or_stock():
    tables, identity, plan = saved_rights_book()
    before = deepcopy(tables)
    periods = analyze(tables, identity, plan)['periods']
    assert periods['continuous']['asset_pnl_cny'] == {'OLD': 7.}
    unchanged = next(v for v in periods.values() if v['start'] == v['end'] == '2025-01-06')
    assert unchanged['asset_pnl_cny'] == {'OLD': 0.}
    assert tables['holdings'].market_value.eq(100.).all()
    for name in before:
        pd.testing.assert_frame_equal(tables[name], before[name], check_exact=True)


def test_zero_rights_keep_the_original_period_fields_exact():
    tables, identity, plan = saved_rights_book()
    tables['daily_equity'] = tables['daily_equity'].assign(nav=1., daily_return=0., segregated_claim_cny=0.)
    tables['segregated_cash_rights'] = tables['segregated_cash_rights'].iloc[:0].copy()
    legacy = {k: v for k, v in tables.items() if k != 'segregated_cash_rights'}
    legacy['daily_equity'] = legacy['daily_equity'].drop(columns='segregated_claim_cny')
    assert analyze(tables, identity, plan) == analyze(legacy, identity, plan)


@pytest.mark.parametrize('error', ['missing_ledger', 'duplicate_event', 'outside_calendar',
    'nonfinite_amount', 'incorrect_unit', 'missing_symbol'])
def test_claims_cannot_silently_supply_an_unverified_nav_bridge(error):
    tables, identity, plan = saved_rights_book()
    claims = tables['segregated_cash_rights']
    if error == 'missing_ledger':
        del tables['segregated_cash_rights']
    elif error == 'duplicate_event':
        tables['segregated_cash_rights'] = pd.concat([claims, claims.iloc[:1]], ignore_index=True)
    elif error == 'outside_calendar':
        claims.loc[0, 'trade_date'] = pd.Timestamp('2025-01-01')
    elif error == 'nonfinite_amount':
        claims.loc[0, 'amount_cny'] = float('nan')
    elif error == 'incorrect_unit':
        claims['amount_cny'] *= 1e8
    elif error == 'missing_symbol':
        claims.loc[0, 'old_symbol'] = None
    with pytest.raises(EvidenceError, match='segregated claim'):
        analyze(tables, identity, plan)

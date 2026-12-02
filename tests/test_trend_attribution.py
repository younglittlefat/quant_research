"""The descriptive trend rule is lagged and reconciles the native ETF book."""

import pandas as pd
import pytest

from quant_research_backtest_service.trend_attribution import (
    AttributionUnavailable, build_regimes, registry_view, summarize,
)


def source(start='2018-01-01', end='2019-06-03', *, falling=False):
    calendar = pd.bdate_range(start, end)
    period = calendar.to_period('M')
    ordinal = {month: i for i, month in enumerate(period.unique())}
    prices = [30. - ordinal[month] if falling else 10. + ordinal[month] for month in period]
    quotes = pd.DataFrame({'trade_date': calendar, 'ts_code': 'ETF', 'adjusted_close': prices})
    return quotes, calendar


def test_regime_waits_for_thirteen_complete_months_and_uses_prior_month_only():
    quotes, calendar = source()
    sessions = pd.DatetimeIndex(['2019-02-01', '2019-03-01', '2019-04-01'])
    labels = build_regimes(quotes, calendar, calendar, ['ETF'])
    result = registry_view(labels, sessions, as_of=str(calendar[-1].date())).set_index('trade_date')
    assert result.loc['2019-02-01', 'regime'] == 'unknown'
    assert result.loc['2019-03-01', 'regime'] == 'up'
    assert result.loc['2019-04-01', 'regime'] == 'up'
    changed = quotes.copy()
    changed.loc[changed.trade_date.eq(pd.Timestamp('2019-04-01')), 'adjusted_close'] = 10000.
    rerun = registry_view(build_regimes(changed, calendar, calendar, ['ETF']), sessions,
                          as_of=str(calendar[-1].date())).set_index('trade_date')
    assert rerun.loc['2019-04-01', 'regime'] == 'up'
    assert result.loc['2019-03-01', 'episode_start'] == pd.Timestamp('2019-03-01')
    assert result.loc['2019-03-01', 'episode_end'] == calendar[-1]
    assert result.loc['2019-04-01', 'ongoing']


def test_registry_append_preserves_existing_daily_labels_and_global_episode_id():
    quotes, calendar = source()
    old_calendar = calendar[calendar <= pd.Timestamp('2019-05-31')]
    old = build_regimes(quotes.loc[quotes.trade_date.isin(old_calendar)], old_calendar,
                        old_calendar, ['ETF'])
    extended = build_regimes(quotes, calendar, calendar, ['ETF'])
    pd.testing.assert_frame_equal(old, extended.loc[extended.trade_date.isin(old_calendar)].reset_index(drop=True))
    view = registry_view(extended, pd.DatetimeIndex(['2019-04-01']), as_of=str(calendar[-1].date()))
    assert view.iloc[0].episode_start == pd.Timestamp('2019-03-01')
    assert view.iloc[0].episode_end == calendar[-1]
    assert view.iloc[0].ongoing


def test_registry_variable_symbol_end_and_pre_ipo_unknown_slots():
    calendar = pd.bdate_range('2020-01-01', '2020-02-03')
    old = pd.DataFrame({'trade_date': calendar[calendar <= pd.Timestamp('2020-01-31')],
                        'ts_code': 'OLD', 'adjusted_close': 10.})
    new = pd.DataFrame({'trade_date': calendar[calendar >= pd.Timestamp('2020-01-17')],
                        'ts_code': 'NEW', 'adjusted_close': 20.})
    labels = build_regimes(pd.concat([old, new], ignore_index=True), calendar, calendar,
                           ['OLD', 'NEW'])
    old_labels = labels.loc[labels.ts_code.eq('OLD')]
    new_labels = labels.loc[labels.ts_code.eq('NEW')]
    assert old_labels.trade_date.max() == pd.Timestamp('2020-01-31')
    assert new_labels.trade_date.min() == calendar[0]
    assert new_labels.loc[new_labels.trade_date.lt(pd.Timestamp('2020-01-17')), 'regime'].eq('unknown').all()
    old_appended = pd.concat([old, pd.DataFrame({'trade_date': [pd.Timestamp('2020-02-03')],
                                                  'ts_code': ['OLD'], 'adjusted_close': [10.]})],
                             ignore_index=True)
    extended = build_regimes(pd.concat([old_appended, new], ignore_index=True), calendar, calendar,
                             ['OLD', 'NEW'])
    pd.testing.assert_frame_equal(old_labels.reset_index(drop=True),
                                  extended.loc[extended.ts_code.eq('OLD') &
                                               extended.trade_date.le(pd.Timestamp('2020-01-31'))].reset_index(drop=True))
    first = registry_view(labels, calendar[calendar <= pd.Timestamp('2020-01-31')],
                          symbols=['OLD', 'NEW'], as_of='2020-02-03')
    assert first.loc[first.ts_code.eq('OLD'), 'ongoing'].all()
    assert len(registry_view(labels, calendar, symbols=['NEW'], as_of='2020-02-03')) == len(calendar)
    with pytest.raises(AttributionUnavailable, match='cohort dates exceed'):
        registry_view(labels, calendar, symbols=['OLD'], as_of='2020-02-03')


def test_down_mixed_and_missing_daily_source_are_preserved():
    falling, calendar = source(falling=True)
    session = pd.DatetimeIndex(['2019-03-01'])
    assert build_regimes(falling, session, calendar, ['ETF']).regime.tolist() == ['down']
    mixed, calendar = source()
    mixed.loc[mixed.trade_date.dt.to_period('M').eq(pd.Period('2018-02')), 'adjusted_close'] = 100.
    mixed.loc[mixed.trade_date.dt.to_period('M').eq(pd.Period('2019-02')), 'adjusted_close'] = 50.
    assert build_regimes(mixed, session, calendar, ['ETF']).regime.tolist() == ['mixed']
    missing = falling.loc[falling.trade_date.ne(pd.Timestamp('2018-09-03'))]
    assert build_regimes(missing, session, calendar, ['ETF']).regime.tolist() == ['unknown']
    partial_month = falling.loc[falling.trade_date.le(pd.Timestamp('2019-03-15'))]
    resumed = pd.concat([partial_month, falling.loc[falling.trade_date.eq(pd.Timestamp('2019-04-01'))]])
    assert build_regimes(resumed, pd.DatetimeIndex(['2019-04-01']), calendar,
                         ['ETF']).regime.tolist() == ['unknown']
    with pytest.raises(AttributionUnavailable, match='official source calendar'):
        build_regimes(falling, pd.DatetimeIndex(['2019-06-03']), calendar[:-1], ['ETF'])


def book():
    days = pd.to_datetime(['2026-01-02', '2026-01-05', '2026-01-06'])
    tables = {
        'daily_account': pd.DataFrame({'trade_date': days, 'reported_nav': [99., 89., 94.],
                                       'position_count': [1, 1, 1]}),
        'positions': pd.DataFrame({'trade_date': days, 'ts_code': 'ETF',
                                   'market_value': [49., 39., 42.]}),
        'fills': pd.DataFrame({'trade_date': [days[0]], 'ts_code': ['ETF'],
                               'fill_notional': [49.], 'cost': [1.]}),
        'corporate_actions': pd.DataFrame({'trade_date': [days[2]], 'ts_code': ['ETF'],
                                           'kind': ['dividend_ex'], 'receivable_delta': [2.]}),
        'execution_contract': pd.DataFrame({'initial_cash': [100.]})}
    regimes = pd.DataFrame({'trade_date': days, 'ts_code': 'ETF',
                            'regime': ['up', 'up', 'down'],
                            'episode_id': ['ETF:up:2026-01-02', 'ETF:up:2026-01-02',
                                           'ETF:down:2026-01-06'],
                            'episode_start': [days[0], days[0], days[2]],
                            'episode_end': [days[1], days[1], days[2]],
                            'ongoing': [False, False, True]})
    return tables, regimes


def test_net_instrument_pnl_includes_fee_dividend_and_negative_up_episode():
    tables, regimes = book()
    report = summarize(tables, regimes)
    assert report['status'] == 'available'
    assert report['pnl_by_regime_cny'] == {'up': -11., 'down': 5., 'mixed': 0., 'unknown': 0.}
    assert report['trend_income_cny'] == -11.
    assert report['trend_income_over_initial_cash'] == pytest.approx(-.11)
    assert sum(report['pnl_by_regime_cny'].values()) == report['final_nav_cny'] - 100.
    assert [episode['pnl_cny'] for episode in report['episodes']] == [-11., 5.]
    assert report['year']['2026']['up'] == -11.
    assert report['instrument']['ETF']['down'] == 5.


def test_missing_book_or_regime_is_unavailable_without_zero_imputation():
    tables, regimes = book()
    assert summarize({**tables, 'fills': pd.DataFrame()}, regimes)['status'] == 'unavailable'
    assert summarize(tables, regimes.iloc[:1])['status'] == 'unavailable'


def test_funded_cash_account_has_true_zero_income_and_cash_coverage():
    tables, regimes = book()
    days = tables['daily_account'].trade_date
    tables['daily_account']['reported_nav'] = 100.
    tables['daily_account']['position_count'] = 0
    for name in ('positions', 'fills', 'corporate_actions'):
        tables[name] = tables[name].iloc[:0].copy()
    report = summarize(tables, regimes)
    assert report['status'] == 'available'
    assert report['trend_income_cny'] == 0.
    assert report['coverage']['cash_only_sessions'] == len(days)


def test_never_held_opportunity_has_zero_pnl_but_visible_trend_days():
    tables, regimes = book()
    other = regimes.copy()
    other['ts_code'] = 'OTHER'
    other['episode_id'] = other.episode_id.str.replace('ETF:', 'OTHER:', regex=False)
    regimes = pd.concat([regimes, other], ignore_index=True)
    report = summarize(tables, regimes, symbols=['ETF', 'OTHER'])
    assert report['status'] == 'available'
    assert report['instrument']['OTHER'] == {'up': 0., 'down': 0., 'mixed': 0., 'unknown': 0.}
    assert report['coverage']['instrument_sessions'] == 6
    assert report['coverage']['opportunity_symbols'] == ['ETF', 'OTHER']
    assert report['coverage']['opportunity_pool_scope'] == 'declared_account_assets_plus_native_pnl'
    assert any(row['ts_code'] == 'OTHER' and row['pnl_cny'] == 0. for row in report['episodes'])

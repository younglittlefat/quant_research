"""Boundaries exposed by the deployed Base migration, without legacy imports."""
import copy
import json

import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime import trend_sources
from quant_research_signal_runtime.trend_deployed import prepare_market
from quant_research_signals.trend_orders import execution_policy, trade_orders


def test_historical_market_reuses_only_market_facts_for_distinct_portfolios(monkeypatch):
    """22017353: count expensive preparation on the original frozen Base bridge."""
    from collections import Counter
    from quant_research_backtest_service.historical_replay_trend import _HistoricalMarket
    from quant_research_signal_runtime import trend_deployed as bridge
    from quant_research_signals import trend_deployed as policy

    calls = Counter()
    quotes = pd.DataFrame({'trade_date': ['2026-01-05'], 'close': [12.]})
    config = {'production': {'manifest': {'family_mix_config': {'components': [
        {'component_id': 'one', 'strategy': 'fixture'}]}}},
        'clustering': {'correlation_window': 5, 'cut_threshold': .5, 'linkage_method': 'average'},
        'scoring': {'momentum_weights': {}}}
    settings = {'symbols': ['A'], 'config': config}

    def counted_market(frame, symbols):
        calls['prepare'] += 1
        return bridge.PreparedTrendMarket(tuple(symbols), {'A': frame})

    def scan(strategy, frame, day, component):
        calls['scan'] += 1
        return 1

    def complete(day, portfolio, **kwargs):
        scores = policy.momentum_scores(None)
        clusters = policy.cluster_assignments(None)
        result = portfolio['cash'] - scores.iloc[0, 0] * clusters['A']
        scores.iloc[0, 0] = 999
        clusters.clear()
        return result

    monkeypatch.setattr(bridge, 'prepare_market', counted_market)
    monkeypatch.setattr(bridge, 'effective_config', lambda c: c)
    monkeypatch.setattr(bridge, 'market_frames', lambda m, symbols, day: m.frames)
    monkeypatch.setattr(bridge, 'complete_decision', complete)
    monkeypatch.setattr(bridge, 'native_scan_component', scan)
    monkeypatch.setattr(policy, 'momentum_scores', lambda frames, *_: frames['A'][['close']].copy())
    monkeypatch.setattr(policy, 'cluster_assignments', lambda *args, **kwargs: {'A': 2})

    def decide(cache, cash, day='2026-01-05'):
        with cache.bind(quotes, settings):
            market = bridge.prepare_market(quotes, settings['symbols'])
            return bridge.decision(day, {'cash': cash}, quotes=market, **settings)

    cache = _HistoricalMarket()
    assert [decide(cache, cash) for cash in [100, 200, 200, 100]] == [76, 176, 176, 76]
    assert calls == {'prepare': 1, 'scan': 1}
    assert decide(cache, 100, '2026-01-06') == 76
    assert calls == {'prepare': 1, 'scan': 2}
    quotes.loc[0, 'close'] = 13.
    assert decide(cache, 100) == 74
    config['clustering']['correlation_window'] += 1
    assert decide(cache, 100) == 74
    assert decide(_HistoricalMarket(), 200) == 174
    assert calls == {'prepare': 4, 'scan': 5}


@pytest.mark.parametrize('missing', [False, True])
def test_momentum_tails_retain_independent_pandas_scores(missing):
    from quant_research_signals.trend_deployed import momentum_scores

    days = pd.bdate_range('2019-01-01', periods=161)
    prices = np.exp(np.random.default_rng(31).normal(0., .016, len(days)).cumsum())
    if missing:
        prices[-33] = np.nan
    frame = pd.DataFrame({'close': prices}, index=days)
    for end in (23, 79, 130, 159):
        close = frame.close.iloc[:end+1]
        weights = {'120d': .3, '20d': .3, '60d': .4}
        expected = 0.
        for name, weight in sorted(weights.items()):
            period = int(name[:-1])
            if len(close) > period:
                tail = close.tail(period)
                volatility = np.log(tail / tail.shift(1)).dropna().std() * np.sqrt(252)
                expected += weight * ((close.iloc[-1] / close.iloc[-period-1] - 1.) / volatility)
        actual = momentum_scores({'ETF': frame}, str(days[end].date()), weights)
        assert actual.raw_score.tolist() == [expected]


def test_compact_quote_dates_do_not_become_1970_nanoseconds():
    frame = pd.DataFrame({'trade_date': [20261112, 20261113], 'ts_code': ['A', 'A'],
        **{key: [1., 1.] for key in ('open', 'high', 'low', 'close', 'adj_factor', 'adj_open',
                                    'adj_high', 'adj_low', 'adj_close', 'volume', 'amount')}})
    prepared = prepare_market(frame, ['A'])
    assert prepared.frames['A'].index.tolist() == list(pd.to_datetime(['2026-11-12', '2026-11-13']))
    frame.loc[0, 'trade_date'] = 20261301
    with pytest.raises(ValueError):
        prepare_market(frame, ['A'])


def test_order_formation_preserves_json_sorted_holdings_and_policy_number_types():
    days = pd.to_datetime(['2026-11-12'])
    data = {symbol: pd.DataFrame({'close': [1.], 'raw_close': [1.], 'adj_close': [1.]}, index=days)
            for symbol in ('A', 'B')}
    holdings = {'B': {'shares': 1000}, 'A': {'shares': 1000}}
    target = {'target_positions': {}, 'to_sell': [{'symbol': 'A'}, {'symbol': 'B'}]}
    scores = pd.DataFrame(columns=['symbol', 'raw_score'])
    orders, _ = trade_orders(data, '2026-11-12', {'holdings': holdings}, target, {}, scores)
    assert [row['symbol'] for row in orders] == ['A', 'B']
    result = execution_policy(orders, '2026-11-12', settings={'min_notional': 500})
    assert type(result['execution_policy']['config']['min_notional']) is float
    assert list(holdings) == ['B', 'A']


def extension_fixture(root):
    def write(name, body):
        path = root/name
        path.write_text(json.dumps(body), encoding='utf-8')
        return trend_sources.reference(path)
    def rpc(name, rows):
        frame = pd.DataFrame(rows)
        return write(name, {'code': 0, 'data': {'fields': list(frame), 'items': frame.values.tolist()}})
    day = pd.Timestamp('2026-11-11')
    row = dict(trade_date=day, ts_code='A.SZ', open=1., high=1., low=1., close=1., pre_close=1.,
        vol=100., amount=1., change=0., pct_chg=0., adj_factor=1., up_limit=1.1, down_limit=.9,
        listed_date=pd.Timestamp('2018-01-02'), instrument_type='ETF', valuation_only=False,
        volume_shares=10000., amount_cny=1000., adjusted_close=1., source_admitted=True,
        source_checks_passed=True, opening_halt=False, full_session_halt=False, afternoon_halt=False)
    row.update({'observed_'+key: row[key] for key in ('open','high','low','close','pre_close','vol','amount','adj_factor')})
    pd.DataFrame([row]).to_parquet(root/'quotes.parquet', index=False)
    sources = {'quotes': trend_sources.reference(root/'quotes.parquet'), 'events': write('events.json', []),
               'calendar': write('old-calendar.json', {}), 'event_proofs': write('proofs.json', [])}
    parent = write('runtime.json', {'dates': [f'{year}-01-02' for year in range(2020, 2026)]+['2026-11-11'],
        'sources': sources, 'configuration': 'fixture.json', 'configuration_sha256': 'fixture',
        'pool': 'pool.csv', 'pool_sha256': 'fixture'})
    review = write('review.json', {'status': 'reviewed', 'symbols': ['A.SZ'], 'events': [], 'unresolved': [],
        'evidence_refs': [], 'limitations': ['synthetic fixture'], 'start': '2026-11-12', 'end': '2026-11-13'})
    daily, adj, limits = [], [], []
    for date in ('20261112', '20261113'):
        daily.append({key: row[key] for key in ('ts_code','open','high','low','close','pre_close','vol','amount','change','pct_chg')}
                     | {'trade_date': date})
        adj.append({'trade_date': date, 'ts_code': 'A.SZ', 'adj_factor': 1.})
        limits.append({'trade_date': date, 'ts_code': 'A.SZ', 'up_limit': 1.1, 'down_limit': .9})
    return {'parent_runtime_ref': parent, 'symbols': ['A.SZ'], 'review_ref': review,
        'calendar_ref': rpc('calendar.json', [{'cal_date': date, 'is_open': 1} for date in ('20261112','20261113')]),
        'daily_refs': [rpc('daily.json', daily)], 'adjustment_refs': [rpc('adj.json', adj)],
        'limit_refs': [rpc('limit.json', limits)], 'dividend_refs': []}


def test_source_tail_preserves_old_rows_and_declares_all_annual_windows(tmp_path):
    config = extension_fixture(tmp_path)
    old = pd.read_parquet(tmp_path/'quotes.parquet')
    result = trend_sources.extend_event_free_market(config, tmp_path/'new')
    new = pd.read_parquet(tmp_path/'new/quotes.parquet')
    pd.testing.assert_frame_equal(new.iloc[:1], old, check_exact=True)
    assert result['added_rows'] == 2 and len(result['cohorts']) == 8
    assert result['cohorts']['continuous']['window']['end'] == '2026-11-13'
    assert new.volume_shares.tolist() == [10000.]*3


@pytest.mark.parametrize('kind', ['missing', 'factor', 'event', 'review'])
def test_source_tail_cannot_silently_fill_or_ignore_an_event(tmp_path, kind):
    config = extension_fixture(tmp_path)
    key = 'daily_refs' if kind == 'missing' else 'adjustment_refs'
    if kind in ('missing', 'factor'):
        path = tmp_path/('daily.json' if kind == 'missing' else 'adj.json')
        raw = json.loads(path.read_bytes())
        if kind == 'missing': raw['data']['items'].pop()
        else: raw['data']['items'][0][-1] = 2.
        path.write_text(json.dumps(raw), encoding='utf-8')
        config[key] = [trend_sources.reference(path)]
    elif kind == 'event':
        path = tmp_path/'dividend.json'
        path.write_text(json.dumps({'code': 0, 'data': {'fields': ['ts_code'], 'items': [['A.SZ']]}}))
        config['dividend_refs'] = [trend_sources.reference(path)]
    else:
        path = tmp_path/'review.json'
        raw = json.loads(path.read_bytes()); raw['unresolved'] = ['unreviewed split']
        path.write_text(json.dumps(raw)); config['review_ref'] = trend_sources.reference(path)
    with pytest.raises(ValueError):
        trend_sources.extend_event_free_market(config, tmp_path/'new')

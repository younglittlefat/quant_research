"""Synthetic source and declaration checks; these tests do not replay money."""

from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
from pandas.testing import assert_frame_equal
import pytest

from quant_research_backtest_service.trend_attribution import validate_extension
from quant_research_backtest_service.trend_round import (
    _comparison_peers, common_roles, matrix, suite_roles)
from quant_research.markets.trend_opening_policy import opening_policy
from quant_research_signal_runtime import trend_deployed
from quant_research_signal_runtime.trend_spiral import TrendRoundAccount, _eight_source, EIGHT_RULES, MECHANISMS
from quant_research_signals import trend_spiral as seven
from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS, calculate_eight, passive_eight
from ops.backtest_service import admit as admit_operator
from ops.backtest_service import publish_trend_round as publisher
from test_trend_component_policies import config as family_mix_config


def _values():
    dates = pd.bdate_range('2024-01-02', periods=43)
    prices = pd.DataFrame(1.0, index=dates, columns=EIGHT_SYMBOLS)
    prices.loc[dates[0], EIGHT_SYMBOLS[-1]] = float('nan')
    legacy = dict(prices=prices.loc[:, seven.SYMBOLS],
                  amount=pd.DataFrame(1.0, index=dates, columns=seven.SYMBOLS),
                  observed=prices.loc[:, seven.SYMBOLS].notna(),
                  sessions=dates, decision_dates=dates[:-1:20])
    return dict(prices=prices, amount=pd.DataFrame(1.0, index=dates, columns=EIGHT_SYMBOLS),
                observed=prices.notna(), sessions=dates, decision_dates=dates[:-1:20],
                seven_values=legacy)


def test_eight_passive_reserves_missing_listing_slot_and_keeps_original_clock():
    values = _values()
    calc = passive_eight(values, role='passive8', policy_config_sha256='p', source_gate_sha256='s')
    target = calc.targets['passive8']
    assert calc.decisions.equals(values['sessions'][:-1:20])
    assert target.columns.tolist() == list(EIGHT_SYMBOLS)
    assert target.iloc[0].sum() == 7 / 8
    assert target.iloc[0, -1] == 0
    assert (target.iloc[1:20] == target.iloc[0]).all().all()
    assert target.iloc[20].eq(1 / 8).all()
    assert target.iloc[21:40].eq(1 / 8).all().all()
    assert calc.details['passive8']['formation_trace'].available_count.tolist() == [7, 8, 8]
    assert calc.explanation['universe'] == list(EIGHT_SYMBOLS)


def test_eight_calculation_rejects_column_order_and_preserves_seven_default():
    values = _values()
    old = seven.passive_seven(values['seven_values'], role='passive',
                              policy_config_sha256='p', source_gate_sha256='s')
    assert old.targets['passive'].columns.tolist() == list(seven.SYMBOLS)
    assert old.targets['passive'].iloc[0].sum() == pytest.approx(1.0)
    assert old.targets['passive'].iloc[0].eq(1 / 7).all()
    assert old.receipts['passive'].signal_clock.eq('T close 23:59 Asia/Shanghai; next raw open').all()
    bad = dict(values, prices=values['prices'].loc[:, list(reversed(EIGHT_SYMBOLS))])
    with pytest.raises(ValueError, match='symbol order'):
        passive_eight(bad, role='passive8', policy_config_sha256='p', source_gate_sha256='s')
    assert calculate_eight.__module__ == 'quant_research_signals.trend_eight_universe'


def _suite(symbols, *, eight):
    candidates = {f'NEXT-{i:02d}': f'candidate_{i:02d}' for i in range(1, 6)}
    controls = {key: [f'control_{i:02d}'] for i, key in enumerate(candidates, 1)}
    roles = {role: {} for role in common_roles({'symbols': list(symbols)}) |
             set(candidates.values()) | {name for owned in controls.values() for name in owned}}
    if not eight:
        assert 'passive8' not in roles
    return {'candidate_id': 'NEXT-batch', 'symbols': list(symbols), 'candidates': candidates,
            'controls': controls, 'roles': roles,
            'experiments': {role: {'item_id': item} for item, role in candidates.items()}}


def test_optional_passive8_is_shared_and_old_suite_remains_five_common_roles():
    old = _suite(seven.SYMBOLS, eight=False)
    new = _suite(EIGHT_SYMBOLS, eight=True)
    assert suite_roles(old, 'NEXT-batch')[0] == suite_roles(new, 'NEXT-batch')[0]
    assert common_roles(old) == publisher.COMMON_ROLES
    assert common_roles(new) == publisher.COMMON_ROLES | {'passive8'}
    assert len(publisher._jobs(['control_01'])) == 21
    assert len(publisher._jobs(['control_01'], common_roles(new))) == 24
    assert MECHANISMS['passive_eight'] is passive_eight and passive_eight in EIGHT_RULES
    new['roles'].pop('passive8')
    with pytest.raises(ValueError, match='invalid_trend_round_roles'):
        suite_roles(new, 'NEXT-batch')


def test_signed_comparison_inventory_covers_all_twenty_three_eight_suite_roles():
    definition = _suite(EIGHT_SYMBOLS, eight=True)
    owned = (3, 2, 2, 3, 2)
    definition['controls'] = {item: [f'control_{i:02d}_{j}' for j in range(count)]
                              for i, (item, count) in enumerate(zip(definition['candidates'], owned), 1)}
    definition['roles'] = {role: {} for role in
                           common_roles(definition) | set(definition['candidates'].values()) |
                           {role for rows in definition['controls'].values() for role in rows}}
    assert len(definition['roles']) == 23
    assert len(matrix({'cohort': 'continuous'}, definition)) == 69
    suite_roles(definition, definition['candidate_id'])
    for item, controls in definition['controls'].items():
        peers = _comparison_peers(definition, definition['controls'], item)
        assert 'passive8' in peers and len(peers) == 6 + len(controls)
        assert len({f'{peer}/{scenario}' for peer in peers for scenario in publisher.SCENARIOS}) == 3 * len(peers)
    old = _suite(seven.SYMBOLS, eight=False)
    for item, controls in old['controls'].items():
        peers = _comparison_peers(old, old['controls'], item)
        assert 'passive8' not in peers and len(peers) == 5 + len(controls)


def test_eight_campaign_declares_each_roles_actual_source_identity():
    experiment = {'item_id': 'NEXT-01', 'lane': 'trend_following', 'round_number': 75,
                  'mechanism': 'eight ETF test', 'hypothesis': 'synthetic', 'falsifier': 'same as control',
                  'formula': 'synthetic weights', 'formula_key': 'next-01', 'sources': ['quotes'],
                  'timing': 'close then next open', 'universe': 'eight ETFs',
                  'comparison': 'common and owned', 'historical_delta': 'additional market',
                  'holding_sessions': 20, 'minimum_effect': 0.,
                  'max_volatility_increment': 1., 'max_drawdown_increment': 1.}
    mandate = {'lane': 'trend_following', 'purpose': 'research', 'target': 'Base20',
               'benchmarks': {'Base20': {'function': 'prepare_provider',
                                        'config': {'role': 'family_mix'}}},
               'execution': {'initial_cash': 100000, 'cost_multiple': 1.,
                             'delay_sessions': 1, 'stress_cost_multiple': 2.,
                             'stress_delay_sessions': 2},
               'constraints': {'assets': ['synthetic'], 'max_gross': 1.,
                               'holding_sessions': [20, 20]}}
    state = {'active_version': 1, 'versions': [{}, {'sha256': 'a' * 64, 'mandate': mandate}]}
    task = {'round_number': 75, 'completion_contract': {'implementation_checks': True}}
    account = SimpleNamespace(initial_cash=100000,
                              sessions=[SimpleNamespace(date=lambda: '2020-01-02'),
                                        SimpleNamespace(date=lambda: '2020-01-03')],
                              account_tables=('daily_equity',),
                              sources={'q': 'old', 'eight_q': 'new'})
    base = SimpleNamespace(sources={'q': 'old', 'eight_q': 'new', 'native_config': 'same'})
    definition = {'symbols': list(EIGHT_SYMBOLS), 'constraints': mandate['constraints'],
                  'classifications': {'NEXT-01': 'new'},
                  'candidates': {'NEXT-01': 'candidate'},
                  'roles': {'candidate': {'mechanism': 'trend_global_class_strength'}}}
    service = {'trial_id': 'suite', 'definition_sha256': 'b' * 64,
               'build_sha256': 'c' * 64}
    sources = {'family_mix': base.sources, 'passive8': account.sources,
               'trend58': {'q': 'old'}, 'cash': {'q': 'old'},
               'passive': {'q': 'old'}, 't43': {'q': 'old'},
               'owned': {'q': 'old'}}
    plan = publisher._campaign_plan(task, state, mandate, definition, experiment,
                                    'candidate', ['owned'], account, base,
                                    {'code': 'd' * 64}, service, role_sources=sources)
    assert len(plan['account_jobs']) == 24
    assert plan['source_identities'] == account.sources
    assert plan['role_source_identities'] == sources
    assert all(name.startswith(('candidate:', 'control:')) for name, *_ in plan['account_jobs'])
    with pytest.raises(ValueError, match='trend_item_role_sources_differ'):
        publisher._campaign_plan(task, state, mandate, definition, experiment,
                                 'candidate', ['owned'], account, base,
                                 {'code': 'd' * 64}, service,
                                 role_sources={**sources, 'candidate': {'q': 'wrong'}})


def test_item_sources_exclude_other_candidates_and_controls_even_if_named_candidate():
    definition = {'symbols': list(EIGHT_SYMBOLS)}
    controls = {'TS75-01': ['control_one'], 'TS75-02': ['control_two']}
    names = publisher.COMMON_ROLES | {'passive8', 'candidate', 'candidate_two',
                                      'control_one', 'control_two'}
    formed = {name: (SimpleNamespace(sources={'asset': name}), None, None)
              for name in names}
    sources = publisher._item_role_sources(formed, definition, 'TS75-02', controls)
    assert set(sources) == publisher.COMMON_ROLES | {'passive8', 'control_two'}
    assert 'candidate' not in sources and 'candidate_two' not in sources
    assert 'control_one' not in sources
    assert formed['candidate_two'][0].sources == {'asset': 'candidate_two'}


def test_operator_admission_rejects_missing_extension_object_before_plan(tmp_path):
    from quant_research.adapters.storage import file_hash

    paths = {}
    def store_file(name):
        path = tmp_path / name
        path.write_text(name)
        item = _ref(path)
        paths[item['sha256']] = path
        return item
    old = {name: store_file(name) for name in ('quotes', 'events', 'calendar', 'event_proofs')}
    new = {name: store_file('eight_' + name) for name in old}
    extension = {'symbol': '513500.SH', 'manifest_ref': store_file('manifest'),
                 'old_prefix_quotes_ref': store_file('old95'),
                 'full_calendar_ref': store_file('full_calendar'), 'sources': new}
    runtime = {'sources': old, 'eight_asset_extension': extension}
    class Store:
        def resolve(self, digest):
            if digest not in paths:
                raise ValueError('object is not registered')
            return paths[digest]
    assert admit_operator._checked_trend_source_refs({'sources': old},
             {'symbols': list(seven.SYMBOLS)}, Store(), file_hash) == old
    declared = admit_operator._trend_source_refs(runtime, {'symbols': list(EIGHT_SYMBOLS)})
    assert len(declared) == 11
    missing = new['quotes']['sha256']
    path = paths.pop(missing)
    with pytest.raises(ValueError, match='object is not registered'):
        admit_operator._checked_trend_source_refs(runtime, {'symbols': list(EIGHT_SYMBOLS)},
                                                  Store(), file_hash)
    paths[missing] = path
    assert admit_operator._checked_trend_source_refs(runtime,
             {'symbols': list(EIGHT_SYMBOLS)}, Store(), file_hash) == declared
    with pytest.raises(ValueError, match='source'):
        admit_operator._trend_source_refs({'sources': old}, {'symbols': list(EIGHT_SYMBOLS)})


def _ref(path):
    raw = Path(path).read_bytes()
    return {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}


def test_single_asset_source_is_only_appended_and_old_prefix_is_exact(tmp_path):
    days = pd.bdate_range('2018-01-02', periods=2163)
    legacy = pd.DataFrame({'trade_date': days, 'ts_code': '510300.SH', 'close': 1.0,
                           'source_admitted': True, 'source_checks_passed': True})
    added = pd.DataFrame({'trade_date': days, 'ts_code': '513500.SH', 'close': 2.0,
                          'source_admitted': True, 'source_checks_passed': True})
    # The legacy archive contains other ETFs; predicate pushdown must keep only this prefix.
    old = pd.concat([added.iloc[:2123], legacy.iloc[:1]], ignore_index=True)
    old.to_parquet(tmp_path / 'old.parquet', index=False)
    added.to_parquet(tmp_path / 'added.parquet', index=False)
    (tmp_path / 'events.json').write_text('[]')
    (tmp_path / 'proofs.json').write_text('{}')
    sessions = days[487:].strftime('%Y-%m-%d').tolist()
    (tmp_path / 'calendar.json').write_text(json.dumps({'sessions': sessions}))
    (tmp_path / 'full-calendar.json').write_text(json.dumps({'full_sessions': days.strftime('%Y-%m-%d').tolist()}))
    refs = {'quotes': _ref(tmp_path / 'added.parquet'), 'events': _ref(tmp_path / 'events.json'),
            'calendar': _ref(tmp_path / 'calendar.json'), 'event_proofs': _ref(tmp_path / 'proofs.json')}
    manifest = {'schema': 'sp500_513500_through_20261202_source_manifest_v1',
                'source_rows': {'old_exact': 2123, 'added': 40, 'total': 2163,
                                'calendar_sessions': 1676,
                                'pre2020_warmup_quote_rows_retained': 487},
                'preflight': {'corrected_quotes_ref': refs['quotes']},
                'old95_source': {'sources': {'quotes': _ref(tmp_path / 'old.parquet')}}}
    (tmp_path / 'manifest.json').write_text(json.dumps(manifest))
    paths = {_ref(p)['sha256']: p for p in tmp_path.iterdir() if p.is_file()}
    runtime = {'dates': sessions, 'sources': {}, 'eight_asset_extension': {
        'symbol': '513500.SH', 'manifest_ref': _ref(tmp_path / 'manifest.json'),
        'old_prefix_quotes_ref': _ref(tmp_path / 'old.parquet'),
        'full_calendar_ref': _ref(tmp_path / 'full-calendar.json'), 'sources': refs}}
    resolve = lambda ref: paths[ref['sha256']]
    combined, events, sources = _eight_source(runtime, legacy, [], resolve)
    assert_frame_equal(combined.iloc[:len(legacy)].reset_index(drop=True), legacy)
    assert len(combined) == 4326 and len(events) == 0 and len(sources) == 7
    changed = added.copy()
    changed.loc[0, 'close'] = 3.0
    changed.to_parquet(tmp_path / 'changed.parquet', index=False)
    altered = dict(runtime, eight_asset_extension=dict(runtime['eight_asset_extension'],
                    sources={**refs, 'quotes': _ref(tmp_path / 'changed.parquet')}))
    paths[_ref(tmp_path / 'changed.parquet')['sha256']] = tmp_path / 'changed.parquet'
    # The manifest prevents changing the admitted source ref before a prefix check.
    with pytest.raises(Exception, match='source manifest differs'):
        _eight_source(altered, legacy, [], resolve)


def test_original_asset_projection_and_events_are_unmodified_by_extended_source(monkeypatch):
    markets = []
    prepare_market = trend_deployed.prepare_market

    def capture_market(quotes, symbols):
        prepared = prepare_market(quotes, symbols)
        markets.append(prepared)
        return prepared

    monkeypatch.setattr(trend_deployed, 'prepare_market', capture_market)
    config = family_mix_config()
    days = pd.bdate_range('2024-01-02', periods=23)
    codes = (*seven.SYMBOLS, 'B20.SH')
    def quote(day, code):
        price = 2.0 if code == '513500.SH' else 1.0
        return dict(trade_date=day, ts_code=code, open=price, observed_open=price,
                    high=price, observed_high=price, low=price, observed_low=price,
                    close=price, observed_close=price, pre_close=price,
                    observed_pre_close=price, vol=1000., observed_vol=1000.,
                    amount=1000., observed_amount=1000., adj_factor=1.,
                    observed_adj_factor=1., volume_shares=100000., up_limit=price*1.1,
                    down_limit=price*.9, opening_halt=False, full_session_halt=False,
                    valuation_only=False)
    old = pd.DataFrame([quote(day, code) for day in days for code in codes])
    extended = pd.concat([old, pd.DataFrame([quote(day, '513500.SH') for day in days])],
                         ignore_index=True)
    old_events = [dict(symbol='B20.SH', kind='cash_dividend', ex_date='2024-01-05')]
    events = [*old_events, dict(symbol='513500.SH', kind='split', ex_date='2024-01-05')]
    original_base = TrendRoundAccount(old, old_events, days, ['B20.SH'], {'q': {'sha256': 'old'}},
                                       opening_policy=opening_policy, native=config)
    new_base = TrendRoundAccount(extended, events, days, ['B20.SH'],
                                  {'q': {'sha256': 'old'}, 'eight_q': {'sha256': 'added'}}, opening_policy=opening_policy,
                                  native=config)
    assert_frame_equal(original_base.quotes, new_base.quotes, check_exact=True)
    assert original_base.events == new_base.events == old_events
    old_market, new_market = markets
    assert old_market.symbols == new_market.symbols == ('B20.SH',)
    assert set(old_market.frames) == set(new_market.frames) == {'B20.SH'}
    assert_frame_equal(old_market.frames['B20.SH'], new_market.frames['B20.SH'], check_exact=True)
    assert original_base.execution_sources != new_base.execution_sources
    old_seven = TrendRoundAccount(old, old_events, days, seven.SYMBOLS, {'q': {'sha256': 'old'}},
                                   opening_policy=opening_policy)
    new_seven = TrendRoundAccount(extended, events, days, seven.SYMBOLS, {'q': {'sha256': 'old'}},
                                   opening_policy=opening_policy)
    assert_frame_equal(old_seven.quotes, new_seven.quotes, check_exact=True)
    assert old_seven.events == new_seven.events == []


def test_existing_registry_rows_survive_a_single_symbol_tail():
    dates = pd.bdate_range('2024-01-02', periods=3)
    old = pd.DataFrame([dict(trade_date=day, ts_code=code, regime='up',
                             episode_id=f'{code}:up:2024-01-02', episode_start=dates[0])
                        for code in ('510300.SH', '513500.SH') for day in dates[:2]])
    appended = pd.DataFrame([dict(trade_date=dates[2], ts_code='513500.SH', regime='up',
                                  episode_id='513500.SH:up:2024-01-02', episode_start=dates[0])])
    new = pd.concat([old, appended], ignore_index=True)
    assert validate_extension(old, new) == {'status': 'passed', 'previous_rows': 4,
                                             'appended_rows': 1, 'new_symbols': []}
    changed = new.copy()
    changed.loc[0, 'regime'] = 'mixed'
    with pytest.raises(ValueError):
        validate_extension(old, changed)


def test_industry_pool_keeps_all_original_slots_and_observed_market_fields():
    from quant_research_signal_runtime.trend_spiral import INDUSTRY_POOL, _industry_values, is_industry_pool
    topics = [f'theme{i:02}' for i in range(17)]
    base = [*topics, '159901.SZ', '159845.SZ', '159866.SZ']
    symbols = [*EIGHT_SYMBOLS, *base]
    groups = {topic: {'members': [topic], 'region_reference': '510300.SH'} for topic in topics[:14]}
    for first, second in zip(topics, topics[14:]):
        groups[first]['members'].append(second)
    definition = {'symbols': symbols, 'suite_pool': INDUSTRY_POOL, 'industry_groups': groups}
    dates = pd.date_range('2020-01-02', periods=3)
    quotes = pd.MultiIndex.from_product([dates, symbols], names=['trade_date', 'ts_code']).to_frame(index=False)
    quotes = quotes.assign(observed_close=2., observed_adj_factor=1.5, adjusted_close=3.,
                          observed_amount=8., amount_cny=8000.)
    quotes.loc[0, ['observed_close', 'observed_amount']] = float('nan')
    quotes.loc[0, 'amount_cny'] = 0.
    assert is_industry_pool(definition, {'base_symbols': base})
    with pytest.raises(ValueError, match='complete ordered'):
        is_industry_pool({**definition, 'symbols': symbols[:-1]}, {'base_symbols': base})
    assert {'passive8', 'passive28', 'leader8', 'leader28'} <= common_roles(definition)
    values = _industry_values(quotes, definition, dates, dates)
    assert list(values['prices']) == symbols and values['decision_dates'].equals(dates[:-1:20])
    assert pd.isna(values['amount'].iloc[0, 0]) and pd.isna(values['prices'].iloc[0, 0])
    assert not values['observed'].iloc[0, 0] and values['amount'].iloc[1, 0] == 8000.
    wrong = quotes.copy()
    wrong.loc[1, 'amount_cny'] = 8.
    with pytest.raises(ValueError, match='amount units'):
        _industry_values(wrong, definition, dates, dates)
    with pytest.raises(ValueError, match='inventory differs'):
        _industry_values(quotes, {**definition, 'industry_groups': {}}, dates, dates)

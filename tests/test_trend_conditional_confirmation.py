"""Check the Round 87 definitions on synthetic, close-visible ETF observations."""

from hashlib import sha256
import json

import numpy as np
import pandas as pd

from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime import trend_spiral as runtime
from quant_research_signals import trend_conditional_confirmation as rules
from quant_research_signals import trend_industrial_risk_allocation as industrial_risk
from quant_research_signals import trend_listed_industries as listed
from quant_research_signals.trend_growth import GOLD, GROWTH, SP500
from quant_research_signals.trend_held_commodity_protection import trend_held_commodity_protection
from quant_research_signals.trend_offensive_protection import trend_held_hedge_deep_loss
from quant_research_signals.trend_spiral import SYMBOLS as BASE_SYMBOLS


Q = listed.FUTURE_CHEMICAL
H = SP500


def market():
    dates = pd.bdate_range(end='2020-01-06', periods=430)
    prices = pd.DataFrame(10., index=dates, columns=listed.SYMBOLS)
    return {'prices': prices, 'amount': prices * 100., 'observed': prices.notna(),
            'sessions': dates[-3:], 'decision_dates': dates[-3:-2],
            'industry_groups': {key: list(members) for key, members in listed.INDUSTRY_GROUPS.items()}}


def set_returns(values, code, returns):
    values['prices'][code] = 10. * np.exp(np.cumsum(np.broadcast_to(returns, len(values['prices']))))


def formed(function, values):
    calculation = function(values)
    role = next(iter(calculation.targets))
    day = values['decision_dates'][0]
    target = calculation.targets[role].loc[day]
    facts = calculation.details[role]['formation_trace'].iloc[0]
    return target[target > 0].to_dict(), facts


def test_hedge_weight_preserves_upside_and_breaks_equal_loss_in_favor_of_half():
    values = market()
    rising = np.arange(len(values['prices'])) % 2 == 0
    set_returns(values, Q, np.where(rising, .016, -.010))
    set_returns(values, H, np.where(rising, .007, .005))
    assert formed(trend_held_commodity_protection, values)[0] == {Q: .5, H: .5}
    assert formed(rules.trend_hedge_upside_participation, values)[0] == {Q: .25, H: .75}

    # A weaker upside partner makes 25% Q inadmissible.
    set_returns(values, H, np.where(rising, .001, .005))
    assert formed(rules.trend_hedge_upside_participation, values)[0] == {Q: .5, H: .5}
    # Q's losing days now have zero shortfall for both the half and smaller Q legs.
    set_returns(values, H, np.where(rising, .012, .0125))
    assert formed(rules.trend_hedge_upside_participation, values)[0] == {Q: .5, H: .5}


def test_residual_handoff_uses_disjoint_training_and_reuses_actual_commodity_hedge():
    values = market()
    code = listed.FUTURE_METAL
    count = len(values['prices'])
    day = values['prices'].index.get_loc(values['decision_dates'][0])
    alternating = np.arange(count) % 2 == 0
    market_gain = np.where(alternating, .006, -.006)
    market_gain[day - 19: day + 1] = .004
    commodity = np.where(alternating, .012, -.004)
    relative = .003 + 2 * market_gain
    relative[day - 19: day + 1] = .001
    set_returns(values, listed.CSI300, market_gain)
    set_returns(values, code, commodity)
    set_returns(values, listed.METAL, commodity + relative)
    set_returns(values, H, .003)
    assert formed(trend_held_commodity_protection, values)[0] == {listed.METAL: 1.}
    actual, facts = formed(rules.trend_metal_equity_residual_handoff, values)
    assert np.isclose(facts['market_beta'], 2.)
    assert facts['recent_relative'] > 0 > facts['handoff_score']
    assert actual == {code: .5, H: .5}
    assert formed(rules.trend_metal_equity_raw_handoff_control, values)[0] == {listed.METAL: 1.}

    # A constant nonzero broad-market return also leaves the OLS slope undefined.
    constant_market = values['prices'].loc[:, listed.CSI300].copy()
    constant_market.iloc[day - 83: day - 19] = np.ldexp(1., np.arange(64))
    varying_market = values['prices'][listed.CSI300]
    values['prices'][listed.CSI300] = constant_market
    actual, facts = formed(rules.trend_metal_equity_residual_handoff, values)
    assert 'market_beta' not in facts
    assert actual == {listed.METAL: 1.}
    values['prices'][listed.CSI300] = varying_market

    # An unavailable close inside the earlier window blocks both forms of the new gate.
    values['observed'].iloc[day - 83, values['prices'].columns.get_loc(listed.CSI300)] = False
    for function in (rules.trend_metal_equity_raw_handoff_control, rules.trend_metal_equity_residual_handoff):
        assert formed(function, values)[0] == {listed.METAL: 1.}


def test_regional_control_shares_coverage_and_challenger_uses_only_mature_members():
    values = market()
    set_returns(values, Q, .001)
    for code in rules.LOCAL_EQUITY + rules.OVERSEAS_EQUITY:
        set_returns(values, code, .003)
    set_returns(values, GOLD, .002)
    group = listed.INDUSTRY_GROUPS['930713.CSI']
    for code in group:
        set_returns(values, code, .009)
    values['observed'].iloc[-60, values['prices'].columns.get_loc(group[1])] = False
    assert formed(rules.trend_cross_region_equity_challenger, values)[0] == {group[0]: 1.}
    set_returns(values, GOLD, .004)
    assert formed(rules.trend_cross_region_equity_challenger, values)[0] == {Q: 1.}
    assert formed(rules.trend_equity_challenger_control, values)[0] == {group[0]: 1.}
    values['observed'].iloc[-12, values['prices'].columns.get_loc(GOLD)] = False
    assert formed(rules.trend_equity_challenger_control, values)[0] == {Q: 1.}


def test_older_holding_segment_screen_changes_partner_and_requires_every_old_close():
    values = market()
    prices = values['prices']
    day = prices.index.get_loc(values['decision_dates'][0])
    stop = day - 63
    q_returns = np.full(len(prices), .003)
    leader = np.full(len(prices), .004)
    second = np.full(len(prices), .002)
    q_returns[stop - 119: stop + 1] = np.repeat([-.007, .015, -.007, .015, .015, .015], 20)
    leader[stop - 119: stop + 1] = np.repeat([-.010, .015, -.010, .015, .015, .015], 20)
    recent_up = np.arange(63) % 2 == 0
    q_returns[stop + 1: day + 1] = np.where(recent_up, .013, -.005)
    leader[stop + 1: day + 1] = np.where(recent_up, .003, .009)
    for code, returns in ((Q, q_returns), (H, leader), (GROWTH, second)):
        set_returns(values, code, returns)

    assert formed(trend_held_commodity_protection, values)[0] == {Q: .5, H: .5}
    actual, facts = formed(rules.trend_hedge_older_holding_segments, values)
    assert facts['older_commodity_loss_segments'] == 2
    assert actual == {Q: .5, GROWTH: .5}
    values['observed'].iloc[day - 155, prices.columns.get_loc(GROWTH)] = False
    assert formed(rules.trend_hedge_older_holding_segments, values)[0] == {Q: .5, H: .5}


def test_commodity_jump_controls_match_q_trim_and_add_to_existing_gold():
    values = market()
    count = len(values['prices'])
    day = values['prices'].index.get_loc(values['decision_dates'][0])
    returns = np.where(np.arange(count) % 2 == 0, .012, -.004)
    returns[day] = .035
    set_returns(values, Q, returns)
    set_returns(values, GOLD, .003)
    assert formed(trend_held_hedge_deep_loss, values)[0] == {Q: .5, GOLD: .5}
    assert formed(rules.trend_commodity_jump_gold, values)[0] == {Q: .25, GOLD: .75}
    assert formed(rules.trend_commodity_jump_cash_control, values)[0] == {Q: .25, GOLD: .5}
    set_returns(values, GOLD, -.001)
    set_returns(values, H, .003)
    assert formed(rules.trend_commodity_jump_gold, values)[0] == {Q: .25, H: .5}
    set_returns(values, GOLD, .003)
    set_returns(values, H, 0.)

    # The old extreme lies outside the parent price windows but inside this signal.
    returns[day - 130] = .040
    set_returns(values, Q, returns)
    assert formed(rules.trend_commodity_jump_gold, values)[0] == {Q: .5, GOLD: .5}
    returns[day - 130] = .012
    set_returns(values, Q, returns)
    values['observed'].iloc[day - 146, values['prices'].columns.get_loc(Q)] = False
    assert formed(rules.trend_commodity_jump_gold, values)[0] == {Q: .5, GOLD: .5}

    # A price doubling in each disjoint window is an exact tie.
    values['observed'][Q] = True
    ratios = np.where(np.arange(count) % 2 == 0, 1.125, .9375)
    ratios[[day - 130, day]] = 2.
    values['prices'][Q] = np.cumprod(ratios)
    assert formed(rules.trend_commodity_jump_gold, values)[0] == {Q: .5, GOLD: .5}


def test_native_provider_projects_only_open_roles_and_preserves_legacy_targets(tmp_path, monkeypatch):
    values = market()
    set_returns(values, Q, .001)
    set_returns(values, H, .005)
    set_returns(values, GROWTH, .004)
    prices = values['prices']
    day = values['decision_dates'][0]
    days = prices.index
    # Same session adjusted opens remain comparable across a factor change.
    factor = pd.Series(1., index=days)
    factor.loc[days[-37]:] = 2.
    quotes = prices.rename_axis(index='trade_date', columns='ts_code').stack().rename('adjusted_close').reset_index()
    quotes['observed_adj_factor'] = quotes.trade_date.map(factor)
    quotes['observed_close'] = quotes.adjusted_close / quotes.observed_adj_factor
    quotes['close'] = quotes.observed_close
    quotes['observed_open'] = quotes.observed_close
    quotes.loc[quotes.ts_code.eq(H), 'observed_open'] *= 1.01
    quotes.loc[quotes.ts_code.eq(GROWTH), 'observed_open'] *= .999
    quotes['observed_amount'] = 1.
    quotes['amount_cny'] = 1000.
    quotes['volume_shares'] = 100.
    quotes['source_admitted'] = quotes['source_checks_passed'] = True
    quotes['opening_halt'] = quotes['full_session_halt'] = quotes['valuation_only'] = False
    quotes.loc[quotes.ts_code.eq(GROWTH) & quotes.trade_date.eq(day), 'opening_halt'] = True
    quotes.loc[quotes.ts_code.eq(GROWTH) & quotes.trade_date.eq(days[-4]), 'full_session_halt'] = True
    quotes.loc[quotes.ts_code.eq(GROWTH) & quotes.trade_date.eq(days[-5]), 'valuation_only'] = True
    refs, paths = {}, {}
    quotes.to_parquet(tmp_path / 'quotes.parquet', index=False)
    dates = values['sessions'].strftime('%Y-%m-%d').tolist()
    for name, path, payload in (
        ('quotes', tmp_path / 'quotes.parquet', None),
        ('calendar', tmp_path / 'calendar.json', {'sessions': dates}),
        ('events', tmp_path / 'events.json', []),
    ):
        if payload is not None:
            path.write_text(json.dumps(payload), encoding='utf-8')
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        refs[name], paths[digest] = {'sha256': digest, 'bytes': len(raw)}, path

    monkeypatch.setattr(runtime, '_eight_source', lambda *_: (quotes, [], refs))
    monkeypatch.setattr(runtime.trend_growth_sources, 'source_refs', lambda *_: refs)
    monkeypatch.setattr(runtime.trend_growth_sources, 'load_market', lambda *args: (quotes, [], refs, None))
    monkeypatch.setattr(runtime.trend_mature_sources, 'load_market', lambda *args: (quotes, []))

    class SignalOnly:
        lane = 'trend_following'

        def __init__(self, *_args, **_kwargs):
            pass

        def preflight(self, *_args):
            pass

    monkeypatch.setattr(runtime, 'TrendRoundAccount', SignalOnly)

    observed_hashes = {}
    build = runtime.adapter.build_signals_once

    def capture(specs, view):
        for spec in specs:
            role = spec.roles[0]
            observed_hashes[role] = spec.input_hashes['prepared_values']
            uses_open = spec.mechanism in rules.OPEN_RULES
            assert ('observed_adj_factor' in view.values) == (uses_open or role == 'passive8')
            if spec.mechanism in industrial_risk.RISK_ALLOCATION_RULES:
                assert view.values['amount'].loc[day, H] == 1000.
                assert list(view.values['amount'].columns) == list(listed.SYMBOLS)
            if uses_open:
                assert list(view.values['observed_open'].columns) == list(listed.SYMBOLS)
                assert view.values['observed_adj_factor'].loc[day, GROWTH] == 2.
        return build(specs, view)

    monkeypatch.setattr(runtime.adapter, 'build_signals_once', capture)
    contract = {'initial_cash': 100000., 'dates': dates, 'sources': refs,
                'eight_asset_extension': {}, 'base_symbols': list(BASE_SYMBOLS),
                'configuration': {}, 'limitations': ['synthetic prices and opening flags']}
    definition = {'initial_cash': 100000., 'symbols': list(listed.SYMBOLS),
                  'suite_pool': runtime.trend_mature_sources.LISTED_POOL,
                  'calendar_policy': 'independent_cohort_first_session_then_20',
                  'source_identity': canonical_hash(contract), 'industry_groups': values['industry_groups'],
                  'full_formation_calendar_sha256': canonical_hash(days.strftime('%Y-%m-%d').tolist()),
                  'experiments': {}, 'experiment': {'item_id': 'fixture', 'lane': 'trend_following',
                      'hypothesis': 'same view', 'formula': 'fixed', 'formula_key': 'fixture', 'comparison': {}},
                  'clock': {'timezone': 'Asia/Shanghai', 'information_cutoff': 'T close', 'execution': 'T+1 open'},
                  'constraints': {'assets': list(listed.SYMBOLS), 'max_gross': 1., 'holding_sessions': [20, 20]}}
    roles = {'candidate': trend_held_hedge_deep_loss.__name__,
             'incumbent': trend_held_commodity_protection.__name__,
             'family_mix': 'family_mix', 'passive8': 'passive_eight',
             't43': 'cash_reference', 'trend58': 'cash_reference', 'cash': 'cash_reference',
             'passive': 'cash_reference', **runtime.suite_binding(definition)['references']}

    def prepare(roles):
        definition['roles'] = {role: {'mechanism': name, 'parameters': {}} for role, name in roles.items()}
        return runtime.prepare(contract, definition, 'continuous',
                               lambda ref: paths[ref['sha256']], opening_policy=lambda *_: None)

    legacy = prepare(roles)
    legacy_hashes = dict(observed_hashes)
    listed_rules = (*rules.CLOSE_RULES, *industrial_risk.RISK_ALLOCATION_RULES)
    expanded = prepare({**roles, **{rule.__name__: rule.__name__ for rule in listed_rules},
                        'followthrough': rules.trend_overseas_open_followthrough.__name__,
                        'positive_open_control': rules.trend_overseas_positive_open_control.__name__})
    for rule in listed_rules:
        assert observed_hashes[rule.__name__] == legacy_hashes['incumbent']
        assert expanded[rule.__name__][2]['decisions'].equals(values['decision_dates'])
    for role in ('candidate', 'incumbent'):
        assert observed_hashes[role] == legacy_hashes[role]
        pd.testing.assert_frame_equal(expanded[role][1], legacy[role][1], check_exact=True)
        pd.testing.assert_frame_equal(expanded[role][2]['receipt'], legacy[role][2]['receipt'], check_exact=True)
    _, candidate, details = expanded['followthrough']
    assert candidate.at[day, GROWTH] == 1.
    assert details['decisions'].equals(values['decision_dates'])
    facts = details['formation_trace'].iloc[0]
    assert facts['opening_observations'] == 60
    assert facts['positive_gaps'] == 60
    assert expanded['positive_open_control'][1].at[day, H] == 1.

    # Future opening observations cannot affect the dated formation.
    latest = quotes.trade_date.gt(day)
    for column in ('observed_open', 'observed_adj_factor'):
        quotes.loc[latest, column] *= 100.
    path = tmp_path / 'quotes-tail.parquet'
    quotes.to_parquet(path, index=False)
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    refs['quotes'], paths[digest] = {'sha256': digest, 'bytes': len(raw)}, path
    definition['source_identity'] = canonical_hash(contract)
    again = prepare({**roles, 'followthrough': rules.trend_overseas_open_followthrough.__name__})
    pd.testing.assert_frame_equal(again['followthrough'][1], candidate, check_exact=True)

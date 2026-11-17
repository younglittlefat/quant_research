"""Synthetic checks of the frozen core/offense policies and native event clock."""
import json

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from quant_research.core.aer_evaluation import candidate_group_check
from quant_research.markets.etf_account import DIVIDEND_COLUMNS, replay_account
from quant_research_signals import aer_core as core
from quant_research_signals.aer_deployed_components import UNIVERSE_CODES


POLICIES = (core.model_participation, core.trend_participation,
            core.style_leadership, core.weak_market_recovery, core.core_relative_risk)


def inputs(*, start=126, periods=200):
    dates = pd.bdate_range('2024-01-02', periods=periods)
    columns = [*core.BASE_EQUITY_CODES, core.TEN, core.GOLD, 'EXTRA']
    t = np.arange(periods)
    returns = pd.DataFrame(.0001, index=dates, columns=columns)
    returns[core.EQUITY] = .003+.02*np.sin(t)
    returns[core.TEN] = .0002+.001*np.sin(t*.7)
    returns[core.GOLD] = .0003+.003*np.cos(t*.8)
    returns['510500.SH'] = .004+.015*np.sin(t*.6)
    returns['510880.SH'] = .001+.012*np.cos(t*.5)
    returns['EXTRA'] = .001+.03*np.cos(t*.9)
    returns.iloc[0] = np.nan
    base = pd.DataFrame(0., index=dates[start:], columns=columns)
    base[core.EQUITY] = 1.
    return {'base': base, 'returns': returns, 'observed': returns.notna(),
            'eligible': pd.DataFrame(True, index=dates, columns=columns)}


def raw(result, position=0, role='information'):
    return json.loads(result.receipts[role].iloc[position].raw_weights)


def test_model_uses_exact_seventeen_equities_and_excludes_other_base_assets():
    assert list(core.BASE_EQUITY_CODES) == UNIVERSE_CODES
    values = inputs()
    on = core.model_participation(values)
    assert raw(on) == pytest.approx({core.TEN: .72, core.GOLD: .08, core.EQUITY: .2})
    for asset in (core.GOLD, 'EXTRA'):
        other = {k: v.copy() for k, v in values.items()}
        other['base'].loc[:] = 0.
        other['base'][asset] = 1.
        assert raw(core.model_participation(other)) == core.CORE


def test_trend_and_leader_have_hand_checkable_raw_allocations():
    values = inputs()
    trend = core.trend_participation(values)
    assert raw(trend) == pytest.approx({core.TEN: .72, core.GOLD: .08, core.EQUITY: .2})
    leader = core.style_leadership(values)
    assert raw(leader) == pytest.approx({core.TEN: .72, core.GOLD: .08, '510500.SH': .2})
    # Identical positive observations break ties by code, not injected order.
    for code in core.LEADERS:
        values['returns'][code] = values['returns'][core.EQUITY]
    assert raw(core.style_leadership(values))[core.EQUITY] == .2


def test_recovery_uses_weak_long_horizon_and_positive_recent_returns():
    values = inputs()
    dates = values['returns'].index
    values['returns'][core.EQUITY] = -.003+.0005*np.sin(np.arange(len(dates)))
    values['returns'].loc[dates[107:127], core.EQUITY] = .004
    assert raw(core.weak_market_recovery(values)) == pytest.approx(
        {core.TEN: .72, core.GOLD: .08, core.EQUITY: .2})
    assert raw(core.trend_participation(values)) == core.CORE
    values['returns'][core.EQUITY] = -.003
    assert raw(core.weak_market_recovery(values)) == core.CORE


@pytest.mark.parametrize('mechanism', [core.trend_participation, core.style_leadership,
                                      core.weak_market_recovery])
def test_zero_momentum_boundary_does_not_admit_equity(mechanism):
    values = inputs()
    values['returns'].loc[:, list(core.LEADERS)] = 0.
    result = mechanism(values)
    assert raw(result) == core.CORE


def test_riskshare_matches_independent_component_risk_equation():
    values = inputs()
    result = core.core_relative_risk(values)
    date = values['base'].index[0]
    sample = values['returns'].loc[:date].tail(63)
    s_core = (.9*sample[core.TEN]+.1*sample[core.GOLD]).std(ddof=1)
    s_equity = sample[core.EQUITY].std(ddof=1)
    expected = min(.2, s_core/(s_core+s_equity))
    weights = raw(result)
    assert weights[core.EQUITY] == pytest.approx(expected)
    assert weights[core.TEN] == pytest.approx(.9*(1.-expected))
    assert expected*s_equity <= (1.-expected)*s_core+1e-15
    values['returns'][core.EQUITY] = 0.
    assert raw(core.core_relative_risk(values)) == core.CORE


def test_cash_warmup_is_independent_and_core_control_has_own_shorter_clock():
    values = inputs(start=0)
    result = core.trend_participation(values)
    assert result.targets['information'].iloc[:126].eq(0).all().all()
    assert not result.receipts['information'].iloc[:126].risk_ready.any()
    assert not result.receipts['information'].base_fallback.any()
    constant = core.trend_participation(values, role='constant_attack')
    assert constant.receipts['constant_attack'].risk_ready.equals(result.receipts['information'].risk_ready)
    assert constant.receipts['constant_attack'].selection_updated.equals(result.receipts['information'].selection_updated)
    opportunity = core.independent_core(values)
    assert opportunity.targets['core'].iloc[:63].eq(0).all().all()
    assert opportunity.receipts['core'].iloc[63].risk_ready
    assert opportunity.implementation['participation'] == {core.TEN: 'holding', core.GOLD: 'holding'}
    # A new annual account reads available source history but no old raw state.
    annual = {k: v.copy() for k, v in values.items()}
    annual['base'] = annual['base'].iloc[150:]
    fresh = core.trend_participation(annual)
    assert fresh.receipts['information'].iloc[0].selection_updated
    assert fresh.receipts['information'].iloc[0].origin_position == 0


def test_recovery_updates_raw_without_moving_original_twenty_session_phase():
    values = inputs()
    first = values['base'].index[0]
    missing = values['base'].index[6]
    recovered = values['base'].index[7]
    scheduled = values['base'].index[20]
    values['eligible'].loc[missing, core.TEN] = False
    result = core.trend_participation(values)
    receipt = result.receipts['information'].set_index('formation_date')
    assert result.targets['information'].loc[missing].eq(0).all()
    assert receipt.loc[[first, recovered, scheduled], 'selection_updated'].all()
    assert receipt.origin_position.dropna().eq(0).all()
    assert not receipt.loc[values['base'].index[27], 'selection_updated']
    assert missing in result.decisions and recovered in result.decisions


def test_unknown_observation_is_not_skipped_or_filled_and_irrelevant_column_is_ignored():
    values = inputs()
    baseline = core.trend_participation(values)
    values['returns']['EXTRA'] = np.nan
    values['observed']['EXTRA'] = False
    values['eligible']['EXTRA'] = False
    same = core.trend_participation(values)
    assert_frame_equal(baseline.targets['information'], same.targets['information'], check_exact=True)
    # A missing required return remains in the 126-session window.
    day = values['base'].index[3]
    values['returns'].loc[day, core.EQUITY] = np.nan
    values['observed'].loc[day, core.EQUITY] = False
    stopped = core.trend_participation(values)
    assert stopped.targets['information'].loc[day:].eq(0).all().all()
    # An actual Base holding makes the previously irrelevant gap a risk gap.
    values = inputs()
    values['returns']['EXTRA'] = np.nan
    values['base'].loc[:] = 0.
    values['base']['EXTRA'] = 1.
    assert core.trend_participation(values).targets['information'].eq(0).all().all()


def test_daily_cap_is_independent_and_both_zero_risks_are_cash():
    values = inputs()
    uncrowded = core.model_participation(values)
    opportunity = core.independent_core(values)
    assert uncrowded.receipts['information'].risk_scale.eq(1.).all()
    assert (uncrowded.receipts['information'].final_variance >
            opportunity.receipts['core'].final_variance).all()
    values['base'][core.EQUITY] = .01
    candidate = core.model_participation(values)
    receipt = candidate.receipts['information']
    assert receipt.risk_scale.between(0., 1., inclusive='neither').all()
    assert (receipt.final_variance <= receipt.base_variance+1e-15).all()
    for i, date in enumerate(values['base'].index):
        sample = values['returns'].loc[:date].tail(63)
        covariance = sample.loc[:, [core.TEN, core.GOLD, core.EQUITY]].cov().to_numpy()
        w = np.array([.72, .08, .2])
        b = np.array([0., 0., .01])
        scale = min(1., np.sqrt(b@covariance@b/(w@covariance@w)))
        assert receipt.iloc[i].risk_scale == pytest.approx(scale)
    values['base'].loc[:] = 0.
    assert core.model_participation(values).targets['information'].eq(0).all().all()
    values['base']['EXTRA'] = 1.
    values['returns'].loc[:, [core.TEN, core.GOLD, core.EQUITY]] = 0.
    zero = core.model_participation(values)
    assert zero.receipts['information'].risk_ready.all()
    assert zero.targets['information'].eq(0).all().all()


@pytest.mark.parametrize('mechanism', POLICIES)
def test_physical_prefix_and_future_perturbation_preserve_targets_receipts_and_events(mechanism):
    values = inputs(periods=170)
    end = values['base'].index[15]
    prefix = {k: v.loc[:end].copy() for k, v in values.items()}
    before = mechanism(prefix)
    full = mechanism(values)
    changed = {k: v.copy() for k, v in values.items()}
    changed['returns'].loc[changed['returns'].index > end] = -.5
    changed['observed'].loc[changed['observed'].index > end] = False
    changed['eligible'].loc[changed['eligible'].index > end] = False
    changed['base'].loc[changed['base'].index > end] = 0.
    later = mechanism(changed)
    for result in (full, later):
        assert_frame_equal(before.targets['information'], result.targets['information'].loc[:end], check_exact=True)
        expected = result.receipts['information'].loc[result.receipts['information'].formation_date.le(end)]
        assert_frame_equal(before.receipts['information'], expected, check_exact=True)
        assert before.decisions.equals(result.decisions[result.decisions <= end])


def test_prepare_preserves_precohort_risk_history_and_source_axes():
    values = inputs()
    serialized = {name: frame.rename_axis('formation_date' if name == 'base' else 'trade_date').reset_index()
                  for name, frame in values.items()}
    window = {'start': str(values['base'].index[0].date()), 'end': str(values['base'].index[20].date())}
    prepared = core.prepare(serialized, execution_codes=list(values['base'].columns), window=window)
    assert prepared['returns'].index.equals(values['returns'].index)
    assert prepared['eligible'].index.equals(values['eligible'].index)
    assert_frame_equal(prepared['panels']['eligible'], prepared['eligible'], check_exact=True)
    assert prepared['base'].index.equals(values['base'].index[:21])
    result = core.trend_participation(prepared)
    assert result.receipts['information'].iloc[0].risk_ready


def test_unready_prefix_receipt_schema_does_not_learn_from_later_readiness():
    values = inputs(start=0, periods=145)
    end = values['base'].index[10]
    prefix = {k: v.loc[:end].copy() for k, v in values.items()}
    before, after = core.trend_participation(prefix), core.trend_participation(values)
    assert_frame_equal(before.receipts['information'], after.receipts['information'].iloc[:11], check_exact=True)
    assert before.targets['information'].eq(0).all().all()


def test_only_declared_events_rebalance_the_existing_synthetic_account():
    values = inputs(periods=171)
    result = core.trend_participation(values)
    target = result.targets['information']
    assert result.decisions.equals(target.index[::20])
    assert result.receipts['information'].decision_event.sum() == len(result.decisions)
    price = pd.DataFrame(4., index=target.index, columns=target.columns)
    price[core.TEN] = 100.
    price[core.EQUITY] = 4.*1.01**np.arange(len(price))
    quotes = {'open': price, 'close': price, 'pre_close': price.shift().fillna(price),
              'volume': price*0.+1e8}
    account = replay_account(target, quotes, dividends=pd.DataFrame(columns=DIVIDEND_COLUMNS),
        item_id='synthetic-core-event-clock', cost_bps=5, target_event_dates=result.decisions)
    orders = account['order_ledger']
    assert len(orders) > 0
    assert pd.to_datetime(orders.signal_date).isin(result.decisions).all()
    for row in orders.itertuples():
        assert target.index.get_loc(pd.Timestamp(row.trade_date))-target.index.get_loc(pd.Timestamp(row.signal_date)) == 1
    # Daily events would reset unchanged weights against drifting market values.
    daily = replay_account(target, quotes, dividends=pd.DataFrame(columns=DIVIDEND_COLUMNS),
        item_id='synthetic-daily-event-control', cost_bps=5, target_event_dates=target.index)
    assert len(daily['order_ledger']) > len(orders)


def test_existing_group_check_consumes_new_receipt_and_rejects_missing_style():
    values = inputs(periods=171)
    values['returns'].iloc[127:, values['returns'].columns.get_loc(core.EQUITY)] = .04
    result = core.style_leadership(values)
    target = result.targets['information']
    first, second = target.index[0], target.index[20]
    assert '510500.SH' in raw(result)
    assert core.EQUITY in raw(result, 20)
    orders = pd.DataFrame([
        {'signal_date': first, 'trade_date': target.index[1], 'ts_code': '510500.SH', 'filled_shares': 100},
        {'signal_date': second, 'trade_date': target.index[21], 'ts_code': core.EQUITY, 'filled_shares': 100},
    ])
    held = pd.DataFrame([
        {'trade_date': target.index[1], 'ts_code': '510500.SH', 'shares': 100, 'market_value_cny': 1000.},
        {'trade_date': target.index[21], 'ts_code': core.EQUITY, 'shares': 100, 'market_value_cny': 1000.},
    ])
    group = {'label': 'synthetic_styles', 'scope': 'synthetic new-signal group',
             **result.explanation['conditional_attack_group']}
    prepared = {'targets': target, 'details': {'receipt': result.receipts['information']}}
    tables = {'order_ledger': orders, 'holding_ledger': held}
    check = candidate_group_check(prepared, tables, delay=1, contract=group)
    assert check['passed'] and check['source_ready_dominant_switches'] == 1
    tables['holding_ledger'] = held.iloc[:1]
    assert not candidate_group_check(prepared, tables, delay=1, contract=group)['passed']

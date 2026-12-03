"""Component intent, event timing and bounded replay on observed bars."""
from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

import trend_components_oracle as oracle
from quant_research_signals import trend_components as actual


def component(strategy):
    if strategy == "supertrend":
        return {"params": {"supertrend_period": 10, "supertrend_multiplier": 3.5}}
    if strategy == "aroon_hybrid":
        return {"params": {"aroon_period": 25}}
    return {
        "params": {"fast_period": 12, "slow_period": 26, "signal_period": 9},
        "runtime_config": {
            "filters": {"enable_volume_filter": False, "volume_period": 20, "volume_ratio": 1.2,
                        "enable_slope_filter": False, "slope_lookback": 5,
                        "enable_confirm_filter": False, "confirm_bars": 0},
            "anti_whipsaw": {"enable_zero_axis": False, "enable_hysteresis": False,
                             "hysteresis_mode": "std", "hysteresis_window": 20,
                             "hysteresis_k": .5, "hysteresis_abs": .001, "confirm_bars_sell": 0},
        },
    }


def observed_frame(count=120):
    close = 10+np.sin(np.arange(count)/6)*3
    return pd.DataFrame({"close": close, "high": close+.05, "low": close-.05,
                         "volume": 100+np.arange(count) % 23},
                        index=pd.bdate_range("2025-01-01", periods=count))


@pytest.mark.parametrize("strategy", ["macd_cross", "supertrend", "aroon_hybrid"])
def test_state_matches_independent_event_replay_and_keeps_zero_event_holdings(strategy):
    frame = observed_frame()
    config = component(strategy)
    minimum = {"macd_cross": 2, "supertrend": 11, "aroon_hybrid": 26}[strategy]
    position, pending = False, 0
    seen = set()
    for count in range(1, len(frame)+1):
        prefix = frame.iloc[:count]
        day = str(prefix.index[-1].date())
        if pending:
            position = pending > 0
        pending = oracle.scan_component(strategy, prefix, day, config)
        assert actual.scan_component(strategy, prefix, day, config) == pending
        state = actual.component_state(strategy, frame, day, config)
        assert state["pending_order"] == pending
        assert state["observed"] is True
        assert state["ready"] is (count >= minimum)
        if count < minimum:
            assert state["position_before_pending"] is None
            assert state["intended_position"] is None
            continue
        intended = pending > 0 if pending else position
        assert state["position_before_pending"] is position
        assert state["intended_position"] is intended
        seen.add((position, pending, intended))
    assert (False, 1, True) in seen
    assert (True, 0, True) in seen
    assert (True, -1, False) in seen
    assert (False, 0, False) in seen


def test_macd_filtered_buy_does_not_create_a_long_state():
    frame = observed_frame()
    frame["volume"] = 100.
    config = component("macd_cross")
    rejected = deepcopy(config)
    rejected["runtime_config"]["filters"]["enable_volume_filter"] = True
    buy_dates = [day for day in frame.index
                 if oracle.scan_component("macd_cross", frame, day, config) == 1]
    assert buy_dates
    for day in buy_dates:
        assert actual.component_state("macd_cross", frame, day, config)["pending_order"] == 1
        state = actual.component_state("macd_cross", frame, day, rejected)
        assert state["pending_order"] == 0
        assert state["position_before_pending"] is False
        assert state["intended_position"] is False


@pytest.mark.parametrize("enabled", ["slope", "confirm", "zero_axis", "hysteresis_std", "hysteresis_abs"])
def test_macd_state_replays_each_original_filter(enabled):
    frame = observed_frame(90)
    config = component("macd_cross")
    filters = config["runtime_config"]["filters"]
    anti = config["runtime_config"]["anti_whipsaw"]
    if enabled == "slope":
        filters["enable_slope_filter"] = True
    elif enabled == "confirm":
        filters.update(enable_confirm_filter=True, confirm_bars=2)
        anti["confirm_bars_sell"] = 2
    elif enabled == "zero_axis":
        anti["enable_zero_axis"] = True
    else:
        anti["enable_hysteresis"] = True
        anti["hysteresis_mode"] = "std" if enabled.endswith("std") else "absolute"
    position, pending = False, 0
    for count in range(2, len(frame)+1):
        if pending:
            position = pending > 0
        prefix = frame.iloc[:count]
        day = prefix.index[-1]
        pending = oracle.scan_component("macd_cross", prefix, day, config)
        state = actual.component_state("macd_cross", prefix, day, config)
        assert state["pending_order"] == pending
        assert state["position_before_pending"] is position
        assert state["intended_position"] is (pending > 0 if pending else position)


@pytest.mark.parametrize("strategy", ["macd_cross", "supertrend", "aroon_hybrid"])
def test_state_uses_only_the_physical_500_day_prefix(strategy):
    frame = observed_frame(520)
    config = component(strategy)
    day = frame.index[-20]
    window = frame.loc[day-pd.Timedelta(days=500):day]
    assert len(window) < len(frame.loc[:day])
    expected = actual.component_state(strategy, window, day, config)
    assert actual.component_state(strategy, frame, day, config) == expected
    changed = frame.copy()
    changed.loc[changed.index > day, ["close", "high", "low"]] *= 100
    changed.loc[changed.index < window.index[0], ["close", "high", "low"]] *= .01
    assert actual.component_state(strategy, changed, day, config) == expected
    assert expected["pending_order"] == oracle.scan_component(strategy, window, day, config)


@pytest.mark.parametrize("strategy", ["macd_cross", "supertrend", "aroon_hybrid"])
def test_missing_observation_and_warmup_are_explicit_unknown_states(strategy):
    frame = observed_frame()
    config = component(strategy)
    day = frame.index[-1]
    unknown = {"position_before_pending": None, "pending_order": 0,
               "intended_position": None, "ready": False, "observed": False}
    assert actual.component_state(strategy, frame.iloc[:-1], day, config) == unknown
    assert actual.component_state(strategy, frame.iloc[:0], day, config) == unknown
    short = frame.iloc[:1]
    assert actual.component_state(strategy, short, short.index[-1], config) == {**unknown, "observed": True}


@pytest.mark.parametrize("strategy", ["macd_cross", "supertrend", "aroon_hybrid"])
def test_one_state_scan_calculates_indicators_once(monkeypatch, strategy):
    calls = []
    if strategy == "macd_cross":
        original = pd.Series.ewm
        def record(series, *args, **kwargs):
            calls.append(len(series))
            return original(series, *args, **kwargs)
        monkeypatch.setattr(pd.Series, "ewm", record)
        expected_calls = 3
    else:
        name = "_supertrend" if strategy == "supertrend" else "_aroon"
        original = getattr(actual, name)
        def record(values, *args, **kwargs):
            calls.append(len(values))
            return original(values, *args, **kwargs)
        monkeypatch.setattr(actual, name, record)
        expected_calls = 1 if strategy == "supertrend" else 2
    frame = observed_frame()
    actual.component_state(strategy, frame, frame.index[-1], component(strategy))
    assert calls == [len(frame)]*expected_calls


def test_aroon_tied_extremes_use_the_most_recent_occurrence():
    values = np.array([2., 5., 5., 1., 1.])
    np.testing.assert_array_equal(actual._aroon(values, 3, True),
                                  [np.nan, np.nan, 100., 200. / 3., 100. / 3.])
    np.testing.assert_array_equal(actual._aroon(values, 3, False),
                                  [np.nan, np.nan, 100. / 3., 100., 100.])


@pytest.mark.parametrize("input_kind", ["finite", "missing", "masked", "overflow"])
def test_supertrend_preserves_true_range_and_direction(input_kind, monkeypatch):
    high = np.array([-0., 0., 9., 11., 8., 3., 1., 13., 8.])
    low = np.array([0., 0., 5., 4., 3., 1., 0., 10., 7.])
    close = np.array([0., 0., 6., 9., 6., 1., 0., 12., 7.])
    if input_kind == "missing":
        close[3] = np.nan
    elif input_kind == "masked":
        high = np.ma.masked_where(np.arange(len(high)) == 2, high)
    elif input_kind == "overflow":
        high[4], low[4] = 1e308, -1e308

    ranges = []
    ewm = pd.Series.ewm

    def record_ranges(series, *args, **kwargs):
        ranges.append(series.to_numpy().copy())
        return ewm(series, *args, **kwargs)

    monkeypatch.setattr(pd.Series, "ewm", record_ranges)
    with np.errstate(over="ignore", invalid="ignore"):
        expected = oracle._supertrend(high, low, close, 3, 1.)
        result = actual._supertrend(high, low, close, 3, 1.)
    np.testing.assert_array_equal(result, expected)
    assert len(ranges) == 2
    assert ranges[0].dtype == ranges[1].dtype
    assert ranges[0].tobytes() == ranges[1].tobytes()


def test_aroon_preserves_missing_observations_in_masked_price_arrays():
    values = np.ma.array([2., 99., 3., 7.], mask=[False, True, False, False])
    np.testing.assert_array_equal(actual._aroon(values, 2, True),
                                  [np.nan, np.nan, np.nan, 100.])

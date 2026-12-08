"""R94 synthetic numerical, missing-data and anonymity regressions."""

from inspect import signature

import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime.dynamic_stock_round import SignalWindow
from quant_research_signals import dynamic_stock_leaders as s


def inputs(returns):
    r = np.asarray(returns)
    p = pd.DataFrame(
        np.exp(np.vstack([np.zeros(r.shape[1]), r.cumsum(axis=0)])),
        index=pd.bdate_range("2019-01-02", periods=len(r) + 1),
    )
    p.columns = [f"s{i}" for i in range(len(p.columns))]
    return dict(
        price=p,
        amount=p * 0 + 100,
        turnover_rate=p * 0 + 1,
        eligible=pd.Series(True, index=p.columns),
        buy_blocked_limit_up=pd.Series(False, index=p.columns),
        market_factor=pd.Series(r.mean(axis=1), index=p.index[1:]),
        prior=frozenset(),
        control=False,
    )


def select(fn, data, **updates):
    args = dict(data, **updates)
    return fn(**{key: args[key] for key in signature(fn).parameters if key in args})


def test_three_legs_weakest_versus_sum_and_whole_ties():
    r = np.repeat([[0.003, -0.002], [0.003, 0.008], [0.003, 0.008]], 20, axis=0)
    d = inputs(r)
    assert select(s.persistence, d, slots=1) == ["s0"]
    assert select(s.persistence, d, slots=1, control=True) == ["s1"]
    d["buy_blocked_limit_up"]["s0"] = True
    assert select(s.persistence, d, slots=1) == ["s1"]
    assert select(s.persistence, d, prior={"s0"}, slots=1) == ["s0"]
    d = inputs(np.repeat(r[:, :1], 3, axis=1))
    assert select(s.persistence, d, slots=2) == []
    d["amount"].iloc[0, 0] = 0
    assert set(select(s.persistence, d, slots=2)) == {"s1", "s2"}
    d["amount"].iloc[1:3, 1] = 0
    assert "s1" in select(s.persistence, d, slots=2)
    d["amount"].iloc[3, 1] = 0
    assert select(s.persistence, d, slots=2) == ["s2"]


def test_pairwise_alpha_and_shared_sample():
    x = 0.002 + 0.001 * np.sin(np.arange(120))
    d = inputs(np.column_stack([0.002 + x, 0.0003 + 3 * x]))
    factor = pd.Series(x, index=d["price"].index[1:])
    factor.iloc[:12] = np.nan
    np.testing.assert_allclose(
        s._alpha(d["price"], factor), [120 * 0.002, 120 * 0.0003], atol=1e-13
    )
    assert select(s.residual, d, market_factor=factor, slots=1) == ["s0"]
    assert select(s.residual, d, market_factor=factor, slots=1, control=True) == ["s1"]
    for invalid in (factor.mask(factor.index == factor.index[12]), factor * 0 + 0.001):
        for control in (False, True):
            assert select(s.residual, d, market_factor=invalid, control=control) == []


def test_prebreakout_volatility_excludes_current_return():
    r = np.tile([0.001, -0.001], 100)[:, None] * np.ones((1, 2))
    r[139:179] *= 10
    r[179:199, 1] *= 30
    r[-1] = [0.10, 0.20]
    d = inputs(r)
    assert select(s.breakout, d, slots=1) == ["s0"]
    assert select(s.breakout, d, slots=1, control=True) == ["s1"]
    d["price"].iloc[7, 0] = np.nan
    assert select(s.breakout, d, slots=1) == []
    assert select(s.breakout, inputs(np.zeros((200, 2))), control=True) == []


def test_buffer_uses_prior_target_and_finite_turnover_in_both_arms():
    d = inputs(np.tile(np.arange(18, 0, -1) * 0.0001, (60, 1)))
    d["turnover_rate"].iloc[-10:, 6] = 1.2
    prior = {"s5", "s6", "s15"}
    d["buy_blocked_limit_up"].loc[["s6", "s0"]] = True
    assert set(select(s.retention, d, prior=prior)) == {"s6", "s1", "s2", "s3", "s4"}
    assert set(select(s.retention, d, prior=prior, control=True)) == {
        "s5",
        "s6",
        "s1",
        "s2",
        "s3",
    }
    d["turnover_rate"].iloc[-1, 6] = np.nan
    assert "s6" not in select(s.retention, d, prior=prior, control=True)
    d["turnover_rate"].iloc[:-10, 5] = 0
    assert "s5" not in select(s.retention, d, prior=prior, control=True)


def test_correlated_tie_skipped_and_signed_negative_pair_admitted():
    noise = np.sin(np.arange(120)) * 0.0002
    r = np.column_stack(
        [0.005 + noise, 0.005 + noise, 0.004 - noise, 0.003 + noise, 0.002 + noise]
    )
    d = inputs(r)
    assert select(s.decorrelation, d, slots=2) == ["s2", "s3"]
    assert set(select(s.decorrelation, d, slots=2, control=True)) == {"s0", "s1"}
    assert select(s.decorrelation, d, slots=1, control=True) == []
    d["price"].iloc[-41:-34, 3] = np.nan
    assert select(s.decorrelation, d, slots=2) == ["s2", "s4"]


RULES = [
    (s.persistence, 60),
    (s.residual, 120),
    (s.breakout, 200),
    (s.retention, 60),
    (s.decorrelation, 120),
]


@pytest.mark.parametrize("control", [False, True])
def test_actual_ring_blind_names_dates_future_and_untrimmed_factor(control):
    d = inputs(np.random.default_rng(34).normal(0.003, 0.002, (205, 9)))
    prices = d["price"]

    def replay(mapping, shift, shock):
        cols = list(mapping)
        w = SignalWindow(
            list(mapping.values()), 201, {fn.__name__: fn for fn, _ in RULES}
        )
        snapshots = []
        for i, (day, p) in enumerate(prices.iterrows()):
            p = p[cols].rename(mapping)
            if shock and i > 200:
                p *= 20
            f = pd.DataFrame(
                dict(
                    close=p,
                    amount=1.0,
                    turnover_rate=1.0,
                    adj_factor=1.0,
                    eligible=True,
                    listed=True,
                    limit_state="native",
                    up_limit=p + 1,
                    suspend_state="no_event",
                )
            )
            # The ninth asset leaves S at t, so it participates in x_t but cannot be a seat.
            if i == 200:
                f.loc[mapping["s8"], "eligible"] = False
            w.append(day + pd.Timedelta(days=shift), f)
            if i == 200:
                expected = np.log(prices.iloc[i] / prices.iloc[i - 1]).mean()
                assert w.factors[i % w.size] == pytest.approx(expected, abs=1e-15)
            if i >= 200:
                selections = []
                for fn, length in RULES:
                    cfg = dict(lookback=length, slots=2, control=control)
                    if fn is s.residual:
                        cfg["market_factor"] = "anonymous_equal_weight"
                    weights = w.choose(fn.__name__, cfg, fn, frozenset(), prefix=True)
                    selections.append(
                        {
                            original
                            for original, alias in mapping.items()
                            if alias in weights
                        }
                    )
                snapshots.append(selections)
        return snapshots

    expected = replay({c: c for c in prices}, 0, False)
    blind = {c: f"blind{i}" for i, c in enumerate(reversed(prices.columns))}
    assert replay(blind, 0, False) == expected
    assert replay(blind, 863, False) == expected
    assert replay(blind, 863, True)[0] == expected[0]


def test_only_proven_unlimited_or_below_native_band_permits_a_new_seat():
    from quant_research_signal_runtime.dynamic_stock_round import close_buy_blocked

    frame = pd.DataFrame(
        dict(
            limit_state=[
                "native",
                "native",
                "native",
                "missing",
                "unrestricted",
                "unrestricted",
            ],
            close=[11, 10, 10, 10, 10, 10],
            up_limit=[11, 11, np.nan, 11, np.nan, np.nan],
            limit_evidence=[None, None, None, None, "ipo_first_five", None],
        )
    )
    assert close_buy_blocked(frame).tolist() == [True, False, True, True, False, True]


def test_change_to_past_input_changes_contraction_and_correlation_at_threshold():
    noise = np.tile([-0.001, 0.001], 100)
    r = np.column_stack([noise + 0.002, noise + 0.0015])
    d = inputs(r)
    returns = np.log(d["price"] / d["price"].shift()).tail(60)
    threshold = returns.corr().iloc[1, 0]
    assert select(s.decorrelation, d, correlation=threshold) == ["s0", "s1"]
    assert select(s.decorrelation, d, correlation=np.nextafter(threshold, -np.inf)) == [
        "s0"
    ]
    before = np.log(d["price"].iloc[:-1] / d["price"].iloc[:-1].shift())
    threshold = (before.tail(20).std() / before.tail(60).std())["s0"]
    assert "s0" in select(s.breakout, d, contraction=threshold)
    assert "s0" not in select(
        s.breakout, d, contraction=np.nextafter(threshold, -np.inf)
    )


def test_full_passive_leaves_blocked_new_seat_cash(tmp_path):
    from test_dynamic_stock_round import stock_source
    from quant_research_signal_runtime.dynamic_stock_round import prepare_cohort

    dates = pd.bdate_range("2024-01-02", periods=34).strftime("%Y-%m-%d").tolist()
    path = tmp_path / "market.zip"
    ref = stock_source(path, dates)
    roles = {
        "full": dict(
            signal="equal", lookback=20, slots=4, step=20, screen_limit_up=True
        )
    }
    _, grids, _ = prepare_cohort(
        path, ref, None, start=dates[20], end=dates[-1], roles=roles, face_values={}
    )
    # D.SH is eligible on day 20 but closes at its upper limit. Its share stays cash.
    assert grids["full"][dates[20]] == {"A.SZ": 0.25, "B.SZ": 0.25, "C.SH": 0.25}

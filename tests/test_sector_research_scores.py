"""Independent scalar checks for the five frozen price/volume hypotheses."""
import numpy as np
import pandas as pd
import pytest

from quant_research_signals import sector


@pytest.fixture
def panels():
    rng = np.random.default_rng(73)
    dates = pd.DatetimeIndex(pd.bdate_range('2020-01-01', periods=180).tolist())
    returns = pd.DataFrame(rng.normal(.001, .02, (180, 2)), index=dates, columns=['A', 'B'])
    close = 20*(1+returns).cumprod()
    opening = close/(1+pd.DataFrame(rng.normal(0, .01, (180, 2)), index=dates, columns=close.columns))
    amount = pd.DataFrame(rng.uniform(1, 100, (180, 2)), index=dates, columns=close.columns)
    peers = pd.DataFrame(np.repeat(returns.mean(axis=1).to_numpy()[:, None], 2, axis=1),
                        index=dates, columns=close.columns)
    high = np.maximum(close, opening)*1.01
    low = np.minimum(close, opening)*.99
    return dict(returns=returns, close=close, opening=opening, high=high, low=low, amount=amount,
                peers=peers, residual=returns-peers)


@pytest.mark.parametrize('name', ['conditional_downside_severity', 'stress_turnover_retention',
    'turnover_event_concentration', 'overnight_variance_share', 'signed_path_efficiency'])
def test_scalar_formula_and_future_causality(name, panels, monkeypatch):
    monkeypatch.setattr(sector, '_price_comparison', lambda values, key, score, **kw: score)
    before = {k: v.copy(deep=True) for k, v in panels.items()}
    actual = getattr(sector, name)(panels)
    for code in actual:
        if name == 'conditional_downside_severity':
            values = [x*x for x in panels['residual'][code].iloc[-63:] if x < 0]
            expected = -np.sqrt(sum(values)/len(values))
        elif name == 'stress_turnover_retention':
            amount = panels['amount'][code].tolist()
            normalized = [amount[i]/(sum(amount[i-20:i])/20) for i in range(len(amount)-126, len(amount))]
            states = panels['peers'][code].iloc[-126:]
            down = [a for a, r in zip(normalized, states) if r < 0]
            up = [a for a, r in zip(normalized, states) if r >= 0]
            expected = (sum(down)/len(down))/(sum(up)/len(up))
        elif name == 'turnover_event_concentration':
            values = panels['amount'][code].iloc[-63:].tolist()
            expected = -max(values)/sum(values)
        elif name == 'overnight_variance_share':
            op, cl = panels['opening'][code].tolist(), panels['close'][code].tolist()
            overnight = [op[i]/cl[i-1]-1 for i in range(len(op)-63, len(op))]
            intraday = [cl[i]/op[i]-1 for i in range(len(op)-63, len(op))]
            a, b = np.var(overnight, ddof=1), np.var(intraday, ddof=1)
            expected = -a/(a+b)
        else:
            values = panels['returns'][code].iloc[-126:].tolist()
            expected = sum(values)/sum(abs(x) for x in values)
        assert actual[code].iloc[-1] == pytest.approx(expected, abs=1e-13)
    for key in panels:
        pd.testing.assert_frame_equal(panels[key], before[key])
    future = {k: pd.concat([v, v.iloc[[-1]].set_axis([v.index[-1]+pd.Timedelta(days=10)])*100])
              for k, v in panels.items()}
    pd.testing.assert_frame_equal(actual, getattr(sector, name)(future).iloc[:-1])


@pytest.mark.parametrize('name', ['downside_clustering', 'absolute_overnight_risk',
    'relative_intraday_range', 'zero_return_incidence', 'peer_lead_lag'])
def test_new_scores_scalar_and_causal(name, panels, monkeypatch):
    monkeypatch.setattr(sector, '_price_comparison', lambda values, key, score, **kw: score)
    panels['returns'].iloc[::7, 0] = 0.
    original = {key: value.copy(deep=True) for key, value in panels.items()}
    actual = getattr(sector, name)(panels)
    for code in actual:
        residual = panels['residual'][code].to_numpy()
        returns = panels['returns'][code].to_numpy()
        peers = panels['peers'][code].to_numpy()
        close, opening = panels['close'][code].to_numpy(), panels['opening'][code].to_numpy()
        if name == 'downside_clustering':
            down, previous = residual[-63:] < 0, residual[-64:-1] < 0
            expected = -(sum(down & previous)/sum(previous)-sum(down)/63)
        elif name == 'absolute_overnight_risk':
            expected = -np.std([opening[i]/close[i-1]-1 for i in range(len(close)-63, len(close))], ddof=1)
        elif name == 'relative_intraday_range':
            spread = [(h-l)/c for h,l,c in zip(panels['high'][code].iloc[-63:],
                       panels['low'][code].iloc[-63:], close[-63:])]
            expected = -(sum(spread)/63)/np.std(returns[-63:], ddof=1)
        elif name == 'zero_return_incidence':
            expected = -sum(value == 0 for value in returns[-63:])/63
        else:
            expected = np.corrcoef(returns[-127:-1], peers[-126:])[0,1]-np.corrcoef(peers[-127:-1], returns[-126:])[0,1]
        assert actual[code].iloc[-1] == pytest.approx(expected, abs=1e-13)
    for key in panels:
        pd.testing.assert_frame_equal(panels[key], original[key])
    future = {key: pd.concat([value, value.iloc[[-1]].set_axis([value.index[-1]+pd.Timedelta(days=10)])*100])
              for key,value in panels.items()}
    pd.testing.assert_frame_equal(actual, getattr(sector, name)(future).iloc[:-1])


def test_injected_overnight_parent_matches_the_original_score(panels, monkeypatch):
    monkeypatch.setattr(sector, '_price_comparison', lambda values, key, score, **kwargs: (score, kwargs))
    _, current = sector.absolute_overnight_risk(panels)
    parent, _ = sector.overnight_variance_share(panels)
    pd.testing.assert_frame_equal(current['parent_score'], parent, check_exact=True)


def test_new_score_missing_and_constant_boundaries(panels, monkeypatch):
    monkeypatch.setattr(sector, '_price_comparison', lambda values, key, score, **kwargs: score)
    flat = {key: value*0 for key,value in panels.items()}
    for key in ['close', 'opening', 'high', 'low']:
        flat[key] += 10
    for name in ['downside_clustering', 'relative_intraday_range', 'zero_return_incidence', 'peer_lead_lag']:
        assert getattr(sector, name)(flat).isna().all().all()
    assert sector.absolute_overnight_risk(flat).iloc[63:].eq(0).all().all()


def test_constant_prices_and_no_amount_never_invent_valid_scores(panels, monkeypatch):
    monkeypatch.setattr(sector, '_price_comparison', lambda values, key, score, **kw: score)
    panels = {k: v*0 for k, v in panels.items()}
    panels['close'] += 10; panels['opening'] += 10
    for name in ['conditional_downside_severity', 'stress_turnover_retention',
                 'turnover_event_concentration', 'overnight_variance_share', 'signed_path_efficiency']:
        assert getattr(sector, name)(panels).isna().all().all()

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
    return dict(returns=returns, close=close, opening=opening, amount=amount,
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


def test_constant_prices_and_no_amount_never_invent_valid_scores(panels, monkeypatch):
    monkeypatch.setattr(sector, '_price_comparison', lambda values, key, score, **kw: score)
    panels = {k: v*0 for k, v in panels.items()}
    panels['close'] += 10; panels['opening'] += 10
    for name in ['conditional_downside_severity', 'stress_turnover_retention',
                 'turnover_event_concentration', 'overnight_variance_share', 'signed_path_efficiency']:
        assert getattr(sector, name)(panels).isna().all().all()

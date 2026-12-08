"""Exercise the approved candidate and control formation functions on observable histories."""
import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime.dynamic_etf_trend import form_targets, orders_for_close
from quant_research_signals.dynamic_etf import eligibility


MECHANISMS = ['compression_breakout', 'intraday_pressure', 'volume_confirmation',
              'acceleration', 'pullback_restart']


def sample():
    rng = np.random.default_rng(159)
    dates = pd.bdate_range('2011-01-03', periods=109)
    symbols = list('abcdefghijk')
    def frame(values):
        return pd.DataFrame(values, index=dates, columns=symbols)
    ret = rng.normal(.002, .015, (len(dates), len(symbols)))
    closes = frame(np.exp(ret.cumsum(axis=0)))
    opens = closes * np.exp(frame(rng.normal(-.002, .01, ret.shape)))
    amounts = frame(rng.uniform(11000, 18000, ret.shape))
    volume = frame(np.ones(ret.shape))
    eligible = {}
    for symbol in symbols:
        # One constituent leaves during the test. Another cannot mature before its end.
        listing = dates[80] if symbol == 'k' else dates[0]
        end = dates[89] if symbol == 'a' else None
        eligible[symbol], _ = eligibility(dates, listing, end, volume[symbol], amounts[symbol],
                                          np.log(closes[symbol]).diff())
    return closes, opens, closes.copy(), amounts, pd.DataFrame(eligible)


@pytest.mark.parametrize('mechanism', MECHANISMS)
@pytest.mark.parametrize('control', [True, False])
def test_causal_grid_and_blind_transformations(mechanism, control):
    frames = sample()
    dates = frames[0].index[75:]
    def form(frames, dates):
        return form_targets(mechanism, dates, *frames, control=control)
    baseline = form(frames, dates)
    assert any(baseline.values())
    # Flatten the historical price path. All five positive-trend entry rules must stop.
    neutral = [frames[0]*0+1, *frames[1:]]
    assert not any(form(neutral, dates).values())
    first = next(day for day,weights in baseline.items() if weights)
    portfolio = {'holdings':{},'cash':100000.,'total_value':100000.}
    expected = orders_for_close(baseline,first,portfolio,frames[2])
    assert expected and all(o['shares']%100==0 for o in expected)
    changed = frames[2].copy()
    changed.loc[changed.index > first] *= 200
    assert orders_for_close(baseline,first,portfolio,changed)==expected
    for pos in range(1, len(dates)):
        # Last date supplies the execution session only. Its data must have no effect.
        end = dates[pos]
        expected = {d: w for d, w in baseline.items() if d < end}
        assert form([f.loc[:end] for f in frames], dates[:pos+1]) == expected
    cutoff = dates[len(dates)//2]
    poisoned = [f.copy() for f in frames]
    for f in poisoned[:-1]:
        f.loc[cutoff:] *= 1000
    poisoned[-1].loc[cutoff:] = False
    perturbed = form(poisoned, dates)
    assert {d:w for d,w in perturbed.items() if d < cutoff} == {d:w for d,w in baseline.items() if d < cutoff}
    assert not any(form([*frames[:-1], frames[-1] & False], dates).values())
    renamed = dict(zip(frames[0].columns, reversed(list('0123456789Z'))))
    shifted = pd.Timedelta(days=773)
    transformed = []
    for frame in frames:
        other = frame.iloc[:, ::-1].rename(columns=renamed)
        other.index = other.index + shifted
        transformed.append(other)
    assert form(transformed, dates+shifted) == {
        d+shifted:{renamed[c]:w for c,w in row.items()} for d,row in baseline.items()}
    # Unavailable future constituent with extreme observations cannot change today's ranks.
    contaminated = [f.assign(future=(False if i == 4 else 1.e9)) for i,f in enumerate(frames)]
    assert form(contaminated, dates) == baseline
    assert all('k' not in w for w in baseline.values())
    if mechanism != 'compression_breakout':
        assert all('a' not in w for d,w in baseline.items() if d >= frames[0].index[89])

"""The two renamed R60 rules keep their original formation phase and post-warmup math."""
import numpy as np
import pandas as pd
import pytest

from quant_research_signals.model import SignalError
from quant_research_signals.trend import (
    cross_asset_gate,
    low_correlation_cash_until_ready,
    relative_path,
    relief_downside_cash_until_ready,
)


SYMBOLS = ('510300.SH', '159920.SZ', '513520.SH', '518880.SH',
           '159980.SZ', '159981.SZ', '159985.SZ')


def panels(*, late_start=20, lost_day=None):
    days = pd.bdate_range('2020-01-02', periods=210)
    t = np.arange(len(days), dtype=float)
    prices = pd.DataFrame({symbol: 100 * np.exp(.0004 * (i + 1) * t +
                           .012 * np.sin(t / (5 + i) + i))
                           for i, symbol in enumerate(SYMBOLS)}, index=days)
    if late_start:
        prices.loc[days[:late_start], SYMBOLS[-1]] = np.nan
    if lost_day is not None:
        prices.loc[days[lost_day], SYMBOLS[-1]] = np.nan
    returns = prices.pct_change(fill_method=None)
    return {'sessions': days, 'prices': prices, 'returns': returns,
            'sigma': returns.rolling(63, min_periods=63).std() * np.sqrt(252)}


@pytest.mark.parametrize('new,old,model,first', [
    (low_correlation_cash_until_ready, cross_asset_gate, 'low_correlation', 100),
    (relief_downside_cash_until_ready, relative_path, 'relief_downside', 120),
])
@pytest.mark.parametrize('arm', ['trend', 'reverse', 'no_trend', 'cash'])
def test_cash_warmup_keeps_original_phase_and_post_ready_targets(new, old, model, first, arm):
    values = panels()
    keyword = {'arm': arm, 'policy_config_sha256': 'policy', 'source_gate_sha256': 'gate'}
    result = new(values, **keyword)
    expected = old({**values, 'sessions': values['sessions'][first:]}, model=model, **keyword)

    assert result.implementation['signal_start'] == str(values['sessions'][first].date())
    assert result.decisions.equals(values['sessions'][:-1:20])
    assert result.targets[arm].iloc[:first].eq(0).all().all()
    pd.testing.assert_frame_equal(result.targets[arm].iloc[first:], expected.targets[arm])
    trace = result.details[arm]['formation_trace']
    assert trace.loc[trace.date < values['sessions'][first], 'history_ready'].eq(False).all()
    assert trace.loc[trace.date >= values['sessions'][first], 'history_ready'].eq(True).all()


@pytest.mark.parametrize('new,old,model', [
    (low_correlation_cash_until_ready, cross_asset_gate, 'low_correlation'),
    (relief_downside_cash_until_ready, relative_path, 'relief_downside'),
])
def test_complete_history_from_first_session_is_exact_original(new, old, model):
    values = panels(late_start=0)
    values['sessions'] = values['sessions'][120:]
    keyword = {'arm': 'trend', 'policy_config_sha256': 'policy', 'source_gate_sha256': 'gate'}
    result = new(values, **keyword)
    expected = old(values, model=model, **keyword)
    assert result.implementation['signal_start'] == str(values['sessions'][0].date())
    assert result.decisions.equals(expected.decisions)
    pd.testing.assert_frame_equal(result.targets['trend'], expected.targets['trend'])


@pytest.mark.parametrize('new', [low_correlation_cash_until_ready, relief_downside_cash_until_ready])
def test_missing_history_after_switch_fails(new):
    values = panels(lost_day=150)
    with pytest.raises(SignalError, match='complete formation history lost'):
        new(values, arm='trend', policy_config_sha256='policy', source_gate_sha256='gate')

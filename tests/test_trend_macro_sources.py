import numpy as np
import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research_signal_runtime.trend_macro_sources import _facts, source_refs


def observations():
    dates = pd.bdate_range('2024-01-02', periods=70)
    end = dates[-1]
    day = end + pd.Timedelta(days=2)
    tag = end.strftime('%Y%m%d')
    rates = pd.DataFrame({'observation_date': dates[:64].strftime('%Y-%m-%d'),
                          'DGS10_' + tag: [3.57] * 63 + [4.12],
                          'DFII10_' + tag: [1.07] * 63 + [1.62]})
    options = pd.DataFrame({'vix': 18., 'ratio': .9}, index=dates)
    options.loc[dates[-21], 'ratio'] = 1.
    prices = pd.Series(np.linspace(1900., 2100., len(dates)), index=dates)
    return day, end, options, prices, rates


def test_real_release_uses_joint_decimal_endpoints_and_previous_twenty_exclude_today():
    day, end, options, prices, rates = observations()
    rates.loc[63, 'observation_date'] = end.strftime('%Y-%m-%d')
    facts = _facts(day, options, prices, rates.copy(), end)
    assert facts['breakeven_change'] == 0.
    assert facts['nominal_yield_change'] == facts['real_yield_change'] == .55
    assert facts['term_ratio'] == .9 and facts['prior_peak_ratio'] == 1.
    options.loc[day, ['vix', 'ratio']] = [95., 12.]
    prices.loc[day] = 100.
    assert facts == _facts(day, options, prices, rates.copy(), end)


def test_missing_rate_row_and_stale_us_close_preserve_unknowns():
    day, end, options, prices, rates = observations()
    rates.iloc[-1, -1] = np.nan
    facts = _facts(day, options.iloc[:-8], prices, rates, end)
    assert all(np.isnan(x) for x in facts.values())


def test_reject_an_observation_after_its_release_or_a_foreign_source_pool():
    day, end, options, prices, rates = observations()
    rates.loc[63, 'observation_date'] = day.strftime('%Y-%m-%d')
    with pytest.raises(EvidenceError, match='release boundary'):
        _facts(day, options, prices, rates, end)
    with pytest.raises(EvidenceError, match='financial scope'):
        source_refs({'offensive_macro_sources': {'archive': {}, 'manifest': {}}},
                    {'suite_pool': 'foreign', 'macro_source_contract': 'us_risk_indicators_v1'})

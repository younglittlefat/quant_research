"""Risk completeness and release visibility remain causal after reducing pandas work."""
import numpy as np
import pandas as pd

from quant_research_signals import aer, operators


def test_risk_marks_keep_missing_false_and_calendar_boundaries():
    dates = pd.bdate_range('2020-01-01', periods=63)
    history = pd.DataFrame({'A': .01, 'B': .02}, index=dates)
    marks = pd.DataFrame(True, columns=history.columns, index=dates, dtype='boolean')
    assert operators.complete_risk_window(history, marks, ['A'])
    marks.loc[dates[0], 'B'] = False
    assert operators.complete_risk_window(history, marks, ['A'])
    assert not operators.complete_risk_window(history, marks, ['B'])
    marks.loc[dates[0], 'B'] = pd.NA
    assert not operators.complete_risk_window(history, marks, ['A'])
    marks = marks.fillna(True)
    assert not operators.complete_risk_window(history.iloc[1:], marks.iloc[1:], ['A'])
    assert not operators.complete_risk_window(history, marks.iloc[::-1], ['A'])
    history.loc[dates[-1], 'A'] = np.inf
    assert not operators.complete_risk_window(history, marks, ['A'])


def test_repeated_release_visibility_preserves_ties_and_expiry():
    dates = pd.bdate_range('2020-01-01', periods=90)
    base = pd.DataFrame(.3, columns=['A', 'B'], index=dates[62:])
    returns = pd.DataFrame({'A': np.sin(np.arange(90))*.01,
                            'B': np.cos(np.arange(90))*.01}, index=dates)
    releases = pd.DataFrame({'available_at': [dates[62], dates[62], dates[69], pd.NaT],
                             'fraction': [.2, .8, .6, .1], 'source_sha256': ['a', 'b', 'c', 'missing']})
    def source(visible):
        row = visible.iloc[-1]
        return {'fraction': row.fraction, 'source_available_at': row.available_at,
                'source_sha256': row.source_sha256}
    result = aer.release_overlay({'base': base, 'returns': returns,
        'observed': returns.notna(), 'releases': releases}, source='releases', source_rule=source,
        carriers=('A', 'B'), control='fixed', fraction='fraction', order=['available_at'], count=1, age=5)
    for row in result.receipts['information'].itertuples():
        cutoff = row.formation_date+pd.Timedelta(hours=23, minutes=59)
        visible = releases.loc[releases.available_at.le(cutoff)].sort_values(['available_at']).tail(1)
        expired = visible.available_at.max() < cutoff-pd.Timedelta(days=5)
        assert row.warmup_base_fallback == expired
        if not expired:
            assert row.source_sha256 == visible.source_sha256.iloc[-1]
        else:
            pd.testing.assert_series_equal(result.targets['information'].loc[row.formation_date],
                                           base.loc[row.formation_date], check_exact=True)


def test_positional_windows_preserve_independent_calendars_and_column_order():
    dates = pd.bdate_range('2020-01-01', periods=80)
    returns = pd.DataFrame({'A': np.arange(80, dtype=float), 'B': np.arange(80)*.1}, index=dates)
    base = pd.DataFrame(.3, index=[dates[0]-pd.Timedelta(days=1), dates[62], dates[-1]], columns=['B', 'A'])
    for observed in (returns, returns.drop(index=dates[60]).notna()):
        for day, history, marks in operators.risk_windows(base, returns, observed):
            pd.testing.assert_frame_equal(history, returns.reindex(columns=base.columns).loc[:day].tail(63), check_exact=True)
            pd.testing.assert_frame_equal(marks, observed.reindex(columns=base.columns).loc[:day].tail(63), check_exact=True)

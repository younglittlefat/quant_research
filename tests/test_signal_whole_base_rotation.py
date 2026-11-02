"""Economic zero-role risk cap, loss of eligibility and causal append checks."""
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal

from quant_research_signals.aer import day_night_concordance, return_sign_continuity


def panels():
    days = pd.bdate_range('2024-01-01', periods=88)
    returns = pd.DataFrame({'A': .01+np.sin(np.arange(88))*.002,
                            'B': -.01+np.cos(np.arange(88))*.002}, index=days)
    base = pd.DataFrame({'A': .6, 'B': .2}, index=days[62:])
    return {'base': base, 'returns': returns, 'observed': returns.notna(),
            'day_returns': pd.DataFrame({'A': .02, 'B': -.01}, index=days),
            'night_returns': pd.DataFrame({'A': -.01, 'B': -.01}, index=days)}


def test_empty_information_role_forces_common_risk_to_zero():
    result = day_night_concordance(panels())
    assert all(frame.eq(0).all().all() for frame in result.targets.values())
    receipt = result.receipts['information']
    assert receipt.information_selected.isna().all()
    assert receipt.total_trend_selected.eq('A').all()
    assert receipt.common_exante_vol.eq(0).all()


def test_daily_observation_loss_clears_selection_before_scheduled_rebalance():
    values = panels()
    day = values['base'].index[1]
    values['observed'].loc[day, 'A'] = False
    result = return_sign_continuity(values)
    for target in result.targets.values():
        assert target.iloc[0].sum() > 0
        assert target.loc[day].eq(0).all()
    assert not bool(result.receipts['information'].loc[1, 'rebalance'])


def test_future_extension_leaves_both_rotation_prefixes_exact():
    full = panels()
    end = full['base'].index[8]
    prefix = {key: frame.loc[:end].copy() for key, frame in full.items()}
    for mechanism in (day_night_concordance, return_sign_continuity):
        before, after = mechanism(prefix), mechanism(full)
        for role in before.targets:
            assert_frame_equal(before.targets[role], after.targets[role].loc[:end], check_exact=True)
            rows = after.receipts[role].formation_date.le(end)
            assert_frame_equal(before.receipts[role], after.receipts[role].loc[rows], check_exact=True)

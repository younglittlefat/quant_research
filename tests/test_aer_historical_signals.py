"""Selected historical AER definitions keep their causal estimation and activity rules."""
from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import aer
from quant_research_signal_runtime import aer_inputs, aer_provider


def style_values():
    days = pd.bdate_range('2024-01-02', periods=125)
    x = np.sin(np.arange(len(days))*.31)*.004
    returns = pd.DataFrame({'159919.SZ': x, '510500.SH': .0002+1.3*x,
                            '510880.SH': -.0001+.8*x}, index=days)
    returns.loc[days[63]:, '510500.SH'] += .001
    returns.loc[days[63]:, '510880.SH'] -= .001
    return {'base': pd.DataFrame(1/3, index=days[82:105], columns=returns.columns),
            'returns': returns, 'observed': returns.notna()}


def test_style_fit_excludes_the_twenty_signal_observations():
    inputs = style_values()
    output = aer.style_estimated_continuation(inputs)
    first = output.receipts['information'].iloc[0]
    assert first['510500.SH_alpha'] == pytest.approx(.0002, abs=1e-15)
    assert first['510500.SH_beta'] == pytest.approx(1.3, abs=1e-15)
    assert first['510500.SH_error20'] == pytest.approx(.020, abs=1e-15)
    assert first['510880.SH_error20'] == pytest.approx(-.020, abs=1e-15)
    assert first.mid_share == .7
    assert output.implementation['participation'] == {'510500.SH': 'new_trade', '510880.SH': 'new_trade'}


def test_style_fixed_reference_retains_its_receipt_and_holding_roles():
    output = aer.style_estimated_continuation(style_values(), role='matched', fixed_reference=True)
    receipt = output.receipts['matched']
    assert receipt.mid_share.eq(.5).all()
    assert receipt.kind.eq('style_fixed_reference').all()
    assert receipt.role.eq('matched').all()
    assert output.implementation['participation'] == {'510500.SH': 'holding', '510880.SH': 'holding'}


def test_style_later_observations_do_not_change_an_earlier_signal():
    inputs = style_values()
    before = deepcopy(inputs)
    complete = aer.style_estimated_continuation(inputs)
    prefix = aer.style_estimated_continuation({**inputs, 'base': inputs['base'].iloc[:5]})
    pd.testing.assert_frame_equal(prefix.targets['information'], complete.targets['information'].iloc[:5], check_exact=True)
    pd.testing.assert_frame_equal(prefix.receipts['information'], complete.receipts['information'].iloc[:5], check_exact=True)
    for key in inputs:
        pd.testing.assert_frame_equal(inputs[key], before[key], check_exact=True)


def test_conditional_gold_keeps_eight_bad_and_eight_nonnegative_days():
    risk = pd.DataFrame({'511260.SH': [-.001]*7+[0.]*56,
                         '518880.SH': [.002]*7+[0.]*56})
    assert not aer._bond_bad_gold_signal(None, None, risk, None)[0]
    risk.loc[7, '511260.SH'] = -.001
    ready, choices, facts = aer._bond_bad_gold_signal(None, None, risk, None)
    assert ready and facts['TEN_negative_days'] == 8 and facts['TEN_nonnegative_days'] == 55
    assert choices['information'] == .1
    risk['511260.SH'] = -.001
    assert not aer._bond_bad_gold_signal(None, None, risk, None)[0]


def test_style_without_market_variation_preserves_the_source_failure():
    inputs = style_values()
    inputs['returns']['159919.SZ'] = .001
    with pytest.raises(ValueError, match='no source-ready formation'):
        aer.style_estimated_continuation(inputs)


def test_saved_base_comparison_selects_the_declared_official_sessions(tmp_path):
    days = pd.DatetimeIndex(pd.bdate_range('2024-01-02', periods=4).tolist())
    target = pd.DataFrame({'510500.SH': [.1, .2, .3, .4]}, index=days).rename_axis('formation_date')
    receipt = pd.DataFrame({'formation_date': days, 'gross': [.1, .2, .3, .4]})
    target_path, receipt_path = tmp_path/'targets.parquet', tmp_path/'receipt.parquet'
    target.reset_index().to_parquet(target_path, index=False)
    receipt.to_parquet(receipt_path, index=False)
    golden = {'targets_ref': aer_provider.reference(target_path),
              'receipt_ref': aer_provider.reference(receipt_path)}
    selected = target.iloc[1:3]
    details = {'receipt': receipt.iloc[1:3].reset_index(drop=True)}
    result = aer_inputs._golden(selected, details, golden, tmp_path, select_sessions=True)
    assert result['exact']
    assert result['selected_official_sessions'] == {'count': 2, 'first': '2024-01-03', 'last': '2024-01-04'}
    with pytest.raises(AssertionError):
        aer_inputs._golden(selected+.001, details, golden, tmp_path, select_sessions=True)

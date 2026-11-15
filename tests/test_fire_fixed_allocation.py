import numpy as np
import pandas as pd
import pytest

from quant_research_signals.fire import fixed_sleeve_allocation
from quant_research_signals.model import SignalError


def inputs():
    calendar = pd.bdate_range('2020-01-01', periods=6)
    rows = [{'formation_date': day, 'ts_code': code, 'target_weight': weight}
            for day in calendar for code, weight in [('600000.SH', .5), ('511010.SH', .25)]]
    return {'calendar': calendar, 'base_targets': pd.DataFrame(rows)}


def calculate(values, allocations=None):
    return fixed_sleeve_allocation(values, start='2020-01-03', end='2020-01-08',
        allocations=allocations or {'candidate': {'base_weight': .85,
                                    'sleeves': {'511010.SH': .10, '518880.SH': .05}}})


def test_lookthrough_combines_existing_sleeve_and_preserves_base_cash():
    result = calculate(inputs())
    actual = result.targets['candidate'].pivot(index='formation_date', columns='ts_code', values='target_weight')
    assert actual.columns.tolist() == ['511010.SH', '518880.SH', '600000.SH']
    np.testing.assert_array_equal(actual.to_numpy(), np.tile([.3125, .05, .425], (5, 1)))
    assert (1. - actual.sum(axis=1)).eq(.21250000000000002).all()
    assert result.details['candidate']['mode'] == 'deployed_daily_carry'
    assert result.role_implementation['candidate']['participation']['518880.SH'] == 'holding'
    assert result.explanation['return_proxy_equivalence_claimed'] is False


def test_future_target_changes_cannot_change_earlier_allocations_or_input():
    values = inputs()
    original = values['base_targets'].copy(deep=True)
    before = calculate(values).targets['candidate']
    pd.testing.assert_frame_equal(values['base_targets'], original, check_exact=True)
    values['base_targets'].loc[values['base_targets'].formation_date.eq('2020-01-08'), 'target_weight'] = .1
    after = calculate(values).targets['candidate']
    pd.testing.assert_frame_equal(before, after, check_exact=True)


def test_cash_start_during_a_source_gap_retains_last_known_base_target():
    from quant_research_signals.fire import crop_daily_carry_frame
    values = inputs()
    values['base_targets'] = values['base_targets'].loc[
        values['base_targets'].formation_date.eq('2020-01-01')]
    result = crop_daily_carry_frame(values['base_targets'], values['calendar'],
                                   start='2020-01-07', end='2020-01-08')
    pd.testing.assert_frame_equal(result, values['base_targets'], check_exact=True)
    calculated = fixed_sleeve_allocation(values, start='2020-01-07', end='2020-01-08',
        allocations={'candidate': {'base_weight': .85, 'sleeves': {'511010.SH': .10, '518880.SH': .05}}})
    assert calculated.targets['candidate'].formation_date.unique().tolist() == list(pd.to_datetime(['2020-01-03', '2020-01-06', '2020-01-07']))
    assert calculated.targets['candidate'].groupby('formation_date').target_weight.sum().eq(.7875).all()
    assert calculated.role_implementation['candidate']['signal_start'] == '2020-01-06'
    assert calculated.decisions.equals(pd.DatetimeIndex(['2020-01-03', '2020-01-06', '2020-01-07']))


@pytest.mark.parametrize('allocation', [
    {'base_weight': .95, 'sleeves': {'518880.SH': .10}},
    {'base_weight': .85, 'sleeves': {'518880.SH': -.10}},
    {'base_weight': np.nan, 'sleeves': {'518880.SH': .10}},
])
def test_unfunded_short_or_unknown_allocation_is_rejected(allocation):
    with pytest.raises(SignalError, match='fully funded'):
        calculate(inputs(), {'candidate': allocation})


def test_duplicate_base_rows_cannot_double_invest():
    values = inputs()
    values['base_targets'] = pd.concat([values['base_targets'], values['base_targets'].iloc[[0]]])
    with pytest.raises(SignalError, match='duplicate'):
        calculate(values)

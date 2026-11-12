import numpy as np
import pandas as pd
import pytest

from quant_research.core.cohort_evaluation import annual_comparison, annual_block_evidence, annual_benchmark_v1
from quant_research.core import evaluation
from quant_research.core.experiment import EvidenceError


STAT = {'min_sessions': 60, 'block_sessions': 20, 'bootstrap_draws': 100}


def pair(year, n, value):
    index = pd.bdate_range(f'{year}-01-02', periods=n)
    return pd.Series(value+np.sin(np.arange(n))*.001, index=index), pd.Series(.0001, index=index)


def test_weighted_annual_metrics_are_not_a_spliced_nav():
    annual = {'2020': pair(2020, 80, .001), '2021': pair(2021, 120, -.0002)}
    result = annual_comparison(annual, continuous=None, statistics=STAT)
    for key in ('annual_return_gap', 'volatility_increment'):
        expected = sum(result['annual'][name][key]*n for name, n in [('2020', 80), ('2021', 120)])/200
        assert result['weighted'][key] == expected
    assert result['continuous'] is None
    assert result['inference']['cohort_sessions'] == [80, 120]
    assert result['worst_annual_drawdown']['candidate'] == min(
        row['candidate']['max_drawdown'] for row in result['annual'].values())


def test_annual_statistics_reject_overlap_or_unmatched_sessions():
    a = pair(2020, 80, .001)
    with pytest.raises(ValueError, match='overlaps'):
        annual_comparison({'one': a, 'two': a}, continuous=None, statistics=STAT)
    with pytest.raises(ValueError, match='unmatched account calendars'):
        annual_comparison({'one': (a[0], a[1].iloc[1:])}, continuous=None, statistics=STAT)


def test_bootstrap_preserves_each_annual_sample_and_seed():
    # Every within-cohort sample has the same sum; a bootstrap crossing the annual
    # boundary would instead produce random weights on these two constants.
    values = [np.full(60, .01), np.full(100, -.01)]
    out = annual_block_evidence(values, block=20, draws=100)
    assert out == annual_block_evidence(values, block=20, draws=100)
    assert out['mean_excess_ci_low'] == pytest.approx(-.0025*252)
    assert out['mean_excess_ci_high'] == pytest.approx(-.0025*252)


def test_missing_continuous_account_cannot_pass_risk_qualification():
    a, b = pair(2020, 80, .001)
    mandate = {'statistics': STAT, 'criteria': {'min_annual_return_gap': -1., 'min_stress_return_gap': -1.,
        'max_volatility_increment': 1., 'max_drawdown_increment': 1., 'min_sharpe_gap': -1.}}
    result = annual_benchmark_v1({'y2020': {'candidate:normal': a, 'deployed:normal': b}},
        annual_names=['y2020'], continuous_name='continuous', mandate=mandate, variants=['normal'],
        roles=['candidate', 'deployed'], qualifications={})
    assert result['checks']['deployed:normal:drawdown'] is False
    assert result['judgment'] == 'historical_fail'
    assert result['deployment_allowed'] is False
    with pytest.raises(ValueError, match='incomplete'):
        annual_benchmark_v1({}, annual_names=['y2020'], continuous_name='continuous', mandate=mandate,
                            variants=['normal'], roles=['candidate', 'deployed'], qualifications={})


@pytest.mark.parametrize('values', [[], [np.ones(19)], [np.r_[np.ones(59), np.nan]]])
def test_bootstrap_rejects_invalid_evidence(values):
    with pytest.raises(ValueError):
        annual_block_evidence(values, block=20, draws=100)


@pytest.mark.parametrize('weight,expected', [(np.nextafter(.05, 0.), 0), (.05, 0), (np.nextafter(.05, 1.), 1)])
def test_annual_intervention_requires_strictly_more_than_five_percent(weight, expected):
    decisions = pd.DatetimeIndex(['2020-01-02'])
    candidate = pd.DataFrame({'asset': [weight]}, index=decisions)
    control = pd.DataFrame({'asset': [0.]}, index=decisions)
    assert evaluation.target_interventions(candidate, control, decisions, above=.05) == expected


@pytest.mark.parametrize('total', [11, 12])
def test_pooled_annual_gate_stops_at_eleven_and_passes_at_twelve(total):
    rule = {'rule': evaluation.TARGET_DIFFERENCE_GATE, 'pair': ['candidate', 'control:direct_parent'],
            'above': .05, 'minimum': 12, 'level': 'pooled', 'cohorts': ['2020', '2021'], 'on_shortfall': 'stop'}
    counts = {'2020': {'window': {'start': '2020-01-02', 'end': '2020-12-31'}, 'count': 6},
              '2021': {'window': {'start': '2021-01-04', 'end': '2021-12-31'}, 'count': total-6}}
    receipt = evaluation.pooled_gate_receipt('candidate', rule, counts)
    assert receipt['pooled']['total'] == total and receipt['pooled']['passed'] == (total == 12)
    _, enforce, _ = evaluation.CAMPAIGN_GATES[evaluation.TARGET_DIFFERENCE_GATE]
    for cohort, row in counts.items():
        if total == 11:
            with pytest.raises(EvidenceError, match='declared evidence gate not met'):
                enforce(row['count'], 'descriptive_comparison_v1', item='candidate', rule=rule,
                        receipt=receipt, cohort=cohort)
        else:
            assert enforce(row['count'], 'descriptive_comparison_v1', item='candidate', rule=rule,
                           receipt=receipt, cohort=cohort)['passed'] is True

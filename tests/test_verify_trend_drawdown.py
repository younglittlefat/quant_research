"""Threshold checks on verified trend review projections; no service replay."""

from copy import deepcopy
from math import nextafter

import pytest

from ops.backtest_service.verify_trend_drawdown import COHORTS, OPPONENT, OPPONENT_BY_COHORT, verify_goals


def review(*, annual=.30, continuous=.30, drawdown=None, sharpe=None):
    if drawdown is None:
        drawdown = -(abs(OPPONENT['max_drawdown']) - .05)
    if sharpe is None:
        sharpe = OPPONENT['sharpe'] + .10
    result = {'schema': 'trend_round_review_v1',
              'status': 'derived_from_collected_original_accounts',
              'cohorts': {}, 'candidates': {'TEST': {'candidate_role': 'candidate_01',
                                                     'direct_controls': ['incumbent'],
                                                     'continuous_normal': {},
                                                     'independent_annual': {}}}}
    for cohort in COHORTS:
        sessions = OPPONENT_BY_COHORT[cohort][0]
        metrics = {'sessions': sessions, 'annual_return': continuous if cohort == 'continuous' else annual,
                   'max_drawdown': drawdown, 'sharpe': sharpe}
        old_sessions, old_annual, old_drawdown, old_sharpe = OPPONENT_BY_COHORT[cohort]
        incumbent = {'sessions': old_sessions, 'annual_return': old_annual,
                     'max_drawdown': old_drawdown, 'sharpe': old_sharpe}
        result['cohorts'][cohort] = {
            'cohort': cohort, 'period': {'sessions': sessions, 'annualization_sessions': 252},
            'signed_evaluation_ref': {'path': 'signed-service/envelope.json', 'sha256': 'a' * 64},
            'original_account_manifests': {'candidate_01/normal': {'account_id': 'd' * 64,
                                                                   'manifest_sha256': 'b' * 64},
                                           'incumbent/normal': {'account_id': 'e' * 64,
                                                                'manifest_sha256': 'c' * 64}},
            'roles': {'candidate_01/normal': {'metrics_252': metrics},
                      'incumbent/normal': {'metrics_252': incumbent}}}
        if cohort == 'continuous':
            result['candidates']['TEST']['continuous_normal']['candidate'] = deepcopy(metrics)
        else:
            result['candidates']['TEST']['independent_annual'][cohort] = {'candidate': deepcopy(metrics)}
    return result


def outcome(source):
    return verify_goals(source)['candidates']['TEST']


def test_exact_boundaries_and_weighted_funded_sessions():
    row = outcome(review())
    assert row['passed'] and all(row['checks'].values())
    assert row['diagnostics']['session_weighted_independent_annual_return'] == .30
    assert row['diagnostics']['annual_cohort_sessions']['cash_start_2026'] == 221
    source = review(annual=.29, continuous=.31)
    source['cohorts']['cash_start_2020']['roles']['candidate_01/normal']['metrics_252']['annual_return'] = .35
    source['candidates']['TEST']['independent_annual']['cash_start_2020']['candidate']['annual_return'] = .35
    row = outcome(source)
    assert row['checks']['session_weighted_independent_annual_return'] is False
    assert row['diagnostics']['annual_sessions'] == 1676


def test_each_threshold_fails_independently_and_adjacent_values():
    base = review()
    for cohort, field, value, check in (
        ('continuous', 'annual_return', nextafter(.30, 0), 'continuous_annual_return'),
        ('cash_start_2026', 'annual_return', nextafter(.30, 0),
         'session_weighted_independent_annual_return'),
        ('continuous', 'max_drawdown', nextafter(-(abs(OPPONENT['max_drawdown']) - .05), -1),
         'continuous_max_drawdown'),
        ('continuous', 'sharpe', nextafter(OPPONENT['sharpe'] + .10, 0), 'continuous_sharpe'),
    ):
        source = deepcopy(base)
        source['cohorts'][cohort]['roles']['candidate_01/normal']['metrics_252'][field] = value
        projected = (source['candidates']['TEST']['continuous_normal']['candidate'] if cohort == 'continuous'
                     else source['candidates']['TEST']['independent_annual'][cohort]['candidate'])
        projected[field] = value
        assert outcome(source)['checks'][check] is False


def test_missing_receipt_or_cohort_and_wrong_drawdown_units_fail_closed():
    source = review()
    del source['cohorts']['cash_start_2026']
    with pytest.raises(ValueError, match='cohorts_incomplete'):
        verify_goals(source)
    source = review()
    del source['cohorts']['continuous']['original_account_manifests']['candidate_01/normal']
    with pytest.raises(ValueError, match='normal_receipt_missing:candidate_01'):
        verify_goals(source)
    source = review(drawdown=-41.92)
    with pytest.raises(ValueError, match='drawdown_units_invalid'):
        verify_goals(source)
    source = review()
    source['candidates']['TEST']['continuous_normal']['candidate']['annual_return'] = .8
    with pytest.raises(ValueError, match='normal_projection_differs'):
        verify_goals(source)
    source = review()
    source['cohorts']['cash_start_2024']['roles']['incumbent/normal']['metrics_252']['annual_return'] += .0001
    with pytest.raises(ValueError, match='incumbent_differs:cash_start_2024'):
        verify_goals(source)
    source = review()
    source['candidates']['TEST']['direct_controls'] = []
    with pytest.raises(ValueError, match='incumbent_direct_control_missing:TEST'):
        verify_goals(source)


def test_null_sharpe_is_failed_check():
    source = review()
    source['cohorts']['continuous']['roles']['candidate_01/normal']['metrics_252']['sharpe'] = None
    source['candidates']['TEST']['continuous_normal']['candidate']['sharpe'] = None
    assert outcome(source)['checks']['continuous_sharpe'] is False

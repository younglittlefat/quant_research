"""Check the drawdown study's frozen goal against an already verified trend review.

The input is the output of ``publish_trend_round.review``. That entry point
verifies service signatures and original account books before deriving metrics.
This module checks the projection and compares numbers; it never replays funds.
"""

from math import fsum, isfinite
import re


COHORTS = ('continuous', *(f'cash_start_{year}' for year in range(2020, 2027)))
OPPONENT = {
    'task_id': 'research-8f0f8f5e1f724c80af0203d95304ebfb',
    'item_id': 'TS82-05',
    'review_sha256': '32b700eb724114c915f1b3e42abdabb5022b35f626cdf987e02e5435f8739c93',
    'continuous_annual_return': 0.3067958159163975,
    'weighted_annual_return': 0.32318108953560915,
    'max_drawdown': -0.4692398870536264,
    'sharpe': 1.0659580434840308,
}

# Exact metrics_252 from the R82 signed-account review above. The current
# funded incumbent must reproduce every ordinary account before comparison.
OPPONENT_BY_COHORT = {
    'continuous': (1676, 0.3067958159163975, -0.4692398870536264, 1.0659580434840308),
    'cash_start_2020': (243, 0.4582333027120189, -0.1259497672499602, 1.682499773028121),
    'cash_start_2021': (243, 0.44746873311810664, -0.3914583157583119, 1.2785895258432254),
    'cash_start_2022': (242, 0.17603048317344228, -0.33520594704077233, 0.7313989909324526),
    'cash_start_2023': (242, 0.024910088929241514, -0.15595224081793424, 0.22788179015288626),
    'cash_start_2024': (242, 0.11371543280289131, -0.15800143829288182, 0.677404611334599),
    'cash_start_2025': (243, 0.8529711356011702, -0.1460942769935759, 2.3245041263805044),
    'cash_start_2026': (221, 0.17261163898971454, -0.34405397183402664, 0.6165624985723731),
}


def _need(condition, reason):
    if not condition:
        raise ValueError('trend_drawdown_' + reason)


def _number(value, reason, *, nullable=False):
    if value is None and nullable:
        return None
    _need(type(value) in (int, float) and isfinite(value), reason)
    return value


def _receipt(report, role):
    signed = report.get('signed_evaluation_ref', {})
    account = report.get('original_account_manifests', {}).get(f'{role}/normal', {})
    _need(isinstance(signed.get('path'), str) and
          re.fullmatch(r'[0-9a-f]{64}', signed.get('sha256', '')) is not None and
          re.fullmatch(r'[0-9a-f]{64}', account.get('account_id', '')) is not None and
          re.fullmatch(r'[0-9a-f]{64}', account.get('manifest_sha256', '')) is not None,
          'normal_receipt_missing:' + role)


def _account(review, item, cohort):
    candidate = review['candidates'][item]
    role = candidate['candidate_role']
    report = review['cohorts'][cohort]
    _need(report['cohort'] == cohort and report['period']['annualization_sessions'] == 252,
          'period_differs')
    _receipt(report, role)
    metrics = report['roles'][f'{role}/normal']['metrics_252']
    projected = (candidate['continuous_normal']['candidate'] if cohort == 'continuous'
                 else candidate['independent_annual'][cohort]['candidate'])
    _need(metrics == projected, 'normal_projection_differs')
    sessions = metrics['sessions']
    _need(type(sessions) is int and sessions >= 2 and
          sessions == report['period']['sessions'], 'sessions_differ')
    _number(metrics['annual_return'], 'annual_return_invalid')
    drawdown = _number(metrics['max_drawdown'], 'drawdown_invalid')
    _need(-1 <= drawdown <= 0, 'drawdown_units_invalid')
    if cohort == 'continuous':
        _number(metrics['sharpe'], 'sharpe_invalid', nullable=True)
    return metrics


def _verify_incumbent(review):
    for cohort in COHORTS:
        report = review['cohorts'][cohort]
        _receipt(report, 'incumbent')
        current = report['roles']['incumbent/normal']['metrics_252']
        expected = OPPONENT_BY_COHORT[cohort]
        actual = tuple(current[key] for key in ('sessions', 'annual_return', 'max_drawdown', 'sharpe'))
        _need(actual == expected, 'incumbent_differs:' + cohort)


def check_metrics(main, annual):
    """Compare eight already verified normal-account metrics to four cutoffs."""
    _need(set(annual) == set(COHORTS[1:]), 'annual_cohorts_incomplete')
    _number(main['annual_return'], 'annual_return_invalid')
    drawdown = _number(main['max_drawdown'], 'drawdown_invalid')
    _need(-1 <= drawdown <= 0, 'drawdown_units_invalid')
    sharpe = _number(main['sharpe'], 'sharpe_invalid', nullable=True)
    for row in annual.values():
        _number(row['annual_return'], 'annual_return_invalid')
        _need(type(row['sessions']) is int and row['sessions'] >= 2, 'sessions_differ')
    floor_return = .30
    ceiling_drawdown = abs(OPPONENT['max_drawdown']) - .05
    floor_sharpe = OPPONENT['sharpe'] + .10
    sessions = sum(row['sessions'] for row in annual.values())
    _need(sessions > 0, 'annual_sessions_missing')
    # Center on the frozen floor so an exact seven-year boundary stays exact.
    gap = fsum(row['sessions'] * (row['annual_return'] - floor_return)
               for row in annual.values()) / sessions
    weighted = floor_return + gap
    drawdown = abs(main['max_drawdown'])
    checks = {
        'continuous_annual_return': main['annual_return'] >= floor_return,
        'session_weighted_independent_annual_return': gap >= 0,
        'continuous_max_drawdown': drawdown <= ceiling_drawdown,
        'continuous_sharpe': sharpe is not None and sharpe >= floor_sharpe,
    }
    return {
        'checks': checks, 'passed': all(checks.values()),
        'diagnostics': {
            'continuous_annual_return': main['annual_return'],
            'session_weighted_independent_annual_return': weighted,
            'annual_sessions': sessions,
            'annual_cohort_sessions': {cohort: row['sessions'] for cohort, row in annual.items()},
            'continuous_max_drawdown_magnitude': drawdown,
            'continuous_sharpe': sharpe,
            'annual_return_floor': floor_return,
            'drawdown_magnitude_ceiling': ceiling_drawdown,
            'sharpe_floor': floor_sharpe,
            'drawdown_improvement_pp': (abs(OPPONENT['max_drawdown']) - drawdown) * 100,
            'sharpe_improvement': None if sharpe is None else sharpe - OPPONENT['sharpe'],
        },
    }


def verify_goals(review):
    """Return four checks per candidate from a signed review projection."""
    _need(review.get('schema') == 'trend_round_review_v1' and
          review.get('status') == 'derived_from_collected_original_accounts',
          'unverified_review')
    _need(set(review['cohorts']) == set(COHORTS), 'cohorts_incomplete')
    _need(bool(review['candidates']), 'candidates_missing')
    _verify_incumbent(review)
    results = {}
    for item in sorted(review['candidates']):
        candidate = review['candidates'][item]
        _need(candidate['candidate_role'] != 'incumbent' and
              'incumbent' in candidate['direct_controls'],
              'incumbent_direct_control_missing:' + item)
        main = _account(review, item, 'continuous')
        annual = {cohort: _account(review, item, cohort) for cohort in COHORTS[1:]}
        results[item] = check_metrics(main, annual)
    return {'schema': 'trend_drawdown_goal_check_v1', 'opponent': OPPONENT,
            'source': 'verified_trend_round_review_v1_normal_accounts', 'candidates': results}

"""Owner's nomination rule for comparable, after-cost continuous accounts."""
import math


def nomination_evidence(report, *, candidate_role=None, control_role=None):
    """Read current evidence or older receipt-level fields without inferring missing checks."""
    evidence = dict(report.get('nomination_evidence') or {})
    for field in ('formation_authenticated', 'formation_unauthenticated', 'prior_results_visible',
                  'parent_strategy', 'declared_universe', 'diagnostics_2020', 'noise_margin', 'stress_checks'):
        if field in report:
            evidence[field] = report[field]
    if 'diagnostics_2020' not in evidence and candidate_role and control_role:
        stress = report.get('stress_reference') or {}
        pair = stress.get('diagnostics_2020_by_role', {}).get(candidate_role, {}).get(control_role)
        if pair:
            evidence['diagnostics_2020'] = pair
    return evidence


def nomination_stresses(stress_checks, sessions):
    """Compare exact candidate/Base account pairs on both return and signed drawdown."""
    stress = {}
    for scenario in ('cost_2x', 'delay_1d'):
        pair = (stress_checks or {}).get(scenario) or {}
        left, right = pair.get('candidate') or {}, pair.get('control') or {}
        status = 'unverified'
        if all(metrics.get(k) is not None for metrics in (left, right)
               for k in ('total_return', 'max_drawdown', 'sessions')):
            nomination_decision(left, right)
            if left['sessions'] == sessions:
                inverted = left['total_return'] < right['total_return'] or left['max_drawdown'] < right['max_drawdown']
                status = 'inverted' if inverted else 'passed'
        stress[scenario] = status
    return stress


def nomination_decision(candidate, incumbent):
    """Both drawdowns are signed peak-to-trough returns (zero or negative)."""
    for metrics in (candidate, incumbent):
        for key in ('total_return', 'max_drawdown', 'sessions'):
            value = metrics.get(key)
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(f'Missing or invalid account metric: {key}')
        if (metrics['total_return'] < -1 or not -1 <= metrics['max_drawdown'] <= 0
                or metrics['sessions'] < 2 or int(metrics['sessions']) != metrics['sessions']):
            raise ValueError('Invalid continuous-account metrics')
    if candidate['sessions'] != incumbent['sessions']:
        raise ValueError('Candidate and deployed strategy have different session counts')
    return (candidate['total_return'] > incumbent['total_return']
            and candidate['max_drawdown'] >= incumbent['max_drawdown'])


def nomination_decision_v2(candidate, incumbent, *, noise_margin=None, stress_checks=None,
                           formation_authenticated=None, diagnostics_2020=None, receipt=None):
    """Apply A+C to a standard continuous-account pair.

    Stress cells cost_2x and delay_1d each contain candidate and control metrics.
    Diagnostics carry full_window and a C1..C10 flags mapping. C3 may supply
    bootstrap_se in the same cumulative-return units as the ordinary accounts.
    """
    legacy = nomination_decision(candidate, incumbent)
    excess = candidate['total_return'] - incumbent['total_return']
    drawdown = candidate['max_drawdown'] - incumbent['max_drawdown']
    reasons = []
    if excess <= 0:
        reasons.append('return_not_higher')
    if drawdown < 0:
        reasons.append('deeper_drawdown')
    if receipt:
        qualification = receipt.get('qualification') or receipt.get('evaluation', {}).get('qualification') or {}
        if formation_authenticated is None:
            formation_authenticated = qualification.get('formation_authenticated', receipt.get('formation_authenticated'))
        if any(source.get('formation_authenticated') is False
               or 'formation_unauthenticated' in (source.get('limitations') or {})
               for source in (receipt, qualification)):
            formation_authenticated = False
    if formation_authenticated is not True:
        reasons.append('formation_unauthenticated' if formation_authenticated is False else 'formation_unverified')

    diagnostics = diagnostics_2020 or {}
    flags = diagnostics.get('flags', diagnostics)
    flags = {f'C{i}': flags.get(f'C{i}', 'unverified') for i in range(1, 11)}
    statuses = [value.get('status') if isinstance(value, dict) and 'status' in value else value
                for value in flags.values()]
    full = (diagnostics.get('full_window') is True and
            diagnostics.get('start', '2020-01-02') == '2020-01-02' and
            diagnostics.get('sessions', candidate['sessions']) == candidate['sessions'] and
            all(value not in (None, 'unverified', 'unavailable', 'failed', 'not_run') for value in statuses))
    if not full:
        reasons.append('diagnostics_2020_unverified')
    def field(check, name):
        return flags[check].get(name) if isinstance(flags[check], dict) else None

    thresholds = [v for v in (noise_margin, field('C3', 'bootstrap_se')) if v is not None]
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in thresholds):
        raise ValueError('Invalid C3 noise margin')
    noise_margin = max(thresholds, default=None)
    if noise_margin is None:
        reasons.append('noise_margin_unverified')
    elif excess <= noise_margin:
        reasons.append('within_noise_margin')

    stress = nomination_stresses({**(field('C3', 'stress_checks') or {}), **(stress_checks or {})},
                                 candidate['sessions'])
    for scenario, status in stress.items():
        if status != 'passed':
            reasons.append(f'{scenario}_{status}')
    if isinstance(flags['C3'], dict) and 'within_noise_margin' in flags['C3']:
        flags['C3'] = {**flags['C3'], 'stress_status': stress, 'status': 'flagged'
                       if flags['C3']['within_noise_margin'] or 'inverted' in stress.values() else 'observed'}
    for check, reason in (('C9', 'cashflow_conservation_failed'), ('C10', 'asymmetric_data_adjudication')):
        if field(check, 'status') in ('failed', 'flagged') or flags[check] in ('failed', 'flagged'):
            reasons.append(reason)
    se = field('C3', 'bootstrap_se')
    if se is None:
        se = noise_margin
    return {'qualified': not reasons, 'legacy_performance_match': legacy, 'reasons': reasons,
            'unrounded_return_margin': excess, 'unrounded_drawdown_margin': drawdown,
            'noise_margin': noise_margin, 'stress_status': stress,
            'diagnostic_badges': {'full_window': full, 'flags': flags, 'margin_se_ratio': excess/se if se else None,
                                  'patch_depth': field('C6', 'patch_depth'),
                                  'derisk_equivalent': field('C8', 'derisk_equivalent'),
                                  'top_asset_share': field('C2', 'top_asset_share'),
                                  'top_year_share': field('C2', 'top_year_share'), 'stress_status': stress}}

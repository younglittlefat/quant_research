"""Annual independent-account evidence; never construct a fictitious continuous NAV.

Annual return/volatility/Sharpe gaps are weighted by actual matched sessions. Drawdown
qualification uses the separately replayed continuous account; annual drawdowns remain
visible. Bootstrap samples stay inside each annual cohort, preserving its sample size.
"""
import numpy as np
from .evaluation import paired_metrics
from .experiment import EvidenceError


def _require(value, message):
    if not value:
        raise EvidenceError('cohort_evaluation', message)


def annual_block_evidence(excess, *, block, draws, seed=731):
    _require(type(block) is int and block > 0 and type(draws) is int and draws > 0,
             'positive integer block and draws required')
    values = [np.asarray(value, dtype=float) for value in excess]
    _require(values and all(x.ndim == 1 and len(x) >= block and np.isfinite(x).all() for x in values),
             'each included annual cohort needs one complete finite block')
    rng, total = np.random.default_rng(seed), sum(map(len, values))
    sampled = np.zeros(draws)
    for x in values:
        for first in range(0, draws, 100):
            size = min(100, draws-first)
            starts = rng.integers(0, len(x), size=(size, int(np.ceil(len(x)/block))))
            indices = (starts[..., None]+np.arange(block)) % len(x)
            sampled[first:first+size] += x[indices.reshape(size, -1)[:, :len(x)]].sum(axis=1)
    sampled /= total
    observed = sum(float(x.sum()) for x in values)/total
    return {'mean_excess_annualized': observed*252,
            'mean_excess_ci_low': float(np.quantile(sampled, .025)*252),
            'mean_excess_ci_high': float(np.quantile(sampled, .975)*252),
            'one_sided_p': float((1+np.sum(sampled-observed >= observed))/(draws+1)),
            'block_sessions': block, 'bootstrap_draws': draws, 'seed': seed,
            'cohort_sessions': [len(x) for x in values],
            'sample_status': 'historically viewed exploratory annual accounts; not independent OOS'}


def annual_comparison(annual, *, continuous, statistics):
    """annual maps names to (candidate_returns, comparison_returns), both dated Series."""
    _require(annual, 'annual comparisons cannot be empty')
    rows, seen, excess = {}, set(), []
    for name, (candidate, control) in annual.items():
        _require(candidate.index.is_unique and candidate.index.is_monotonic_increasing,
                 'annual account dates must be unique and ordered')
        _require(len(set(candidate.index.year)) == 1, 'an annual cohort cannot cross calendar years')
        _require(not seen.intersection(candidate.index), 'annual evidence overlaps')
        seen.update(candidate.index)
        row = paired_metrics(candidate, control)
        a, b = row['candidate']['sharpe'], row['control']['sharpe']
        row['sharpe_gap'] = a-b if a is not None and b is not None else None
        rows[name] = row
        excess.append((candidate-control).to_numpy())
    total = sum(row['candidate']['sessions'] for row in rows.values())
    weighted = {}
    for key in ('annual_return_gap', 'volatility_increment', 'sharpe_gap'):
        weighted[key] = (sum(row[key]*row['candidate']['sessions'] for row in rows.values())/total
                         if all(row[key] is not None for row in rows.values()) else None)
    continuous_result = paired_metrics(*continuous) if continuous is not None else None
    enough = total >= statistics['min_sessions'] and all(len(x) >= statistics['block_sessions'] for x in excess)
    inference = (annual_block_evidence(excess, block=statistics['block_sessions'], draws=statistics['bootstrap_draws'])
                 if enough else {'status': 'unavailable', 'reason': 'insufficient annual dependent sample'})
    return {'annual': rows, 'sessions': total, 'weighting': 'matched_trading_sessions', 'weighted': weighted,
            'worst_annual_drawdown': {role: min(row[role]['max_drawdown'] for row in rows.values())
                                      for role in ('candidate', 'control')},
            'continuous': continuous_result, 'enough_sessions': enough, 'inference': inference}


def annual_benchmark_v1(cohorts, *, annual_names, continuous_name, mandate, variants, roles, qualifications,
                        qualify=None):
    """Judge frozen annual evidence; each cohort maps role:scenario to verified daily returns.

    Missing annual cohorts are not silently dropped, missing continuous books cannot pass
    drawdown, and any required qualification failure is retained. Control comparisons are
    descriptive as in benchmark_trial_v1. The frozen mandate supplies every threshold.
    """
    _require(annual_names and len(set(annual_names)) == len(annual_names), 'distinct annual cohorts required')
    _require(continuous_name not in annual_names, 'continuous cohort cannot also be annual evidence')
    missing = [name for name in annual_names if name not in cohorts]
    _require(not missing, 'annual evidence is incomplete: '+str(missing))
    comparisons, checks = {}, {}
    stat, criteria = mandate['statistics'], mandate['criteria']
    for role in roles:
        if role == 'candidate':
            continue
        comparisons[role] = {}
        for variant in variants:
            names = ('candidate:'+variant, role+':'+variant)
            annual = {name: tuple(cohorts[name][key] for key in names) for name in annual_names}
            whole = cohorts.get(continuous_name)
            row = annual_comparison(annual, continuous=tuple(whole[key] for key in names) if whole else None,
                                    statistics=stat)
            comparisons[role][variant] = row
            if role.startswith('control:') or role == 'mechanism_control':
                continue
            prefix = role+':'+variant+':'
            checks[prefix+'sessions'] = row['enough_sessions']
            checks[prefix+'return'] = row['weighted']['annual_return_gap'] >= criteria[
                'min_annual_return_gap' if variant == 'normal' else 'min_stress_return_gap']
            checks[prefix+'volatility'] = row['weighted']['volatility_increment'] <= criteria['max_volatility_increment']
            checks[prefix+'drawdown'] = (row['continuous'] is not None and
                                         row['continuous']['drawdown_increment'] <= criteria['max_drawdown_increment'])
            if variant == 'normal':
                gap = row['weighted']['sharpe_gap']
                checks[prefix+'sharpe'] = gap is not None and gap >= criteria['min_sharpe_gap']
    from .evaluation import BENCHMARK_REQUIRED_QUALIFICATION
    pooled = qualify(comparisons) if qualify is not None else {}
    required = set(BENCHMARK_REQUIRED_QUALIFICATION) | set(pooled.get('checks', {}))
    for key in sorted(required):
        checks['qualification:'+key] = pooled.get('checks', {}).get(key) is True
    return {'schema': 'annual_benchmark_v1', 'annual_cohorts': list(annual_names),
            'continuous_cohort': continuous_name, 'comparisons': comparisons, 'checks': checks,
            'judgment': 'historical_pass' if all(checks.values()) else 'historical_fail',
            'deployment_allowed': False, 'cohort_results': 'descriptive',
            'qualification': pooled, 'cohort_qualifications_descriptive': qualifications}

"""Owner's nomination rule for comparable, after-cost continuous accounts."""
import math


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

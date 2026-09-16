"""The AER efficiency target receipt; no return data or qualification changes."""
from ..continuity.contracts import require


def activity(base, target):
    require(base.index.equals(target.index) and base.columns.equals(target.columns), 'target and Base coordinates differ')
    require(not base.isna().any().any() and not target.isna().any().any(), 'target activity has missing weights')
    active = target - base
    sampled = active.iloc[::20]
    changed = sampled.sub(sampled.shift().fillna(0.)).abs().sum(axis=1).gt(.01)
    changed &= sampled.abs().sum(axis=1).gt(.01)
    return {'interventions': int(changed.sum()),
            'active_days': int(active.abs().sum(axis=1).gt(.01).sum()),
            'maximum_l1_weight_gap': float(active.abs().sum(axis=1).max()),
            'gross_max': float(target.sum(axis=1).max()),
            'gross_exceeds_base_days': int(target.sum(axis=1).gt(base.sum(axis=1)+1e-10).sum()),
            'negative_cells': int(target.lt(-1e-12).sum().sum())}


def verify_activity(base, target, expected):
    actual = activity(base, target)
    require(actual == expected, 'AER activity receipt differs; fields and economic meaning must match')
    return actual

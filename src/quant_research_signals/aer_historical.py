"""Frozen AER duration and equity-style rules, with single-carrier controls."""

import numpy as np
import pandas as pd

from .model import require


FIVE_YEAR = '511010.SH'
TEN_YEAR = '511260.SH'
GROWTH = '159915.SZ'
DIVIDEND = '510880.SH'

_DURATION_OBSERVED = (
    '159919.SZ', '510300.SH', DIVIDEND, FIVE_YEAR, TEN_YEAR, '512480.SH',
    '512880.SH', '512800.SH', '512660.SH', '159928.SZ', '512170.SH',
)
_STYLE_OBSERVED = (
    '159919.SZ', '518880.SH', TEN_YEAR, FIVE_YEAR, '515210.SH', '515220.SH',
    DIVIDEND, GROWTH, '159920.SZ',
)


def _drawdown(returns):
    wealth = (1.0 + returns).cumprod()
    return float(wealth.iloc[-1] / max(1.0, float(wealth.max())) - 1.0)


def _duration(history, gross, current):
    five, ten = _drawdown(history[FIVE_YEAR]), _drawdown(history[TEN_YEAR])
    parent = FIVE_YEAR if ten < five else TEN_YEAR
    other = FIVE_YEAR if current == TEN_YEAR else TEN_YEAR
    improvement = five - ten if current == TEN_YEAR else ten - five
    hurdle = 2.0 * (0.0017 + max(0.0003, 5.0 / (50000.0 * gross))) if gross > 0 else float('inf')
    switch = improvement > hurdle
    selected = other if switch else current
    return selected, {selected: 1.0}, {parent: 1.0}, {
        'bond5_drawdown63': five, 'bond10_drawdown63': ten, 'cost_hurdle': hurdle,
        'switch': bool(switch), 'selected': selected, 'parent': parent,
    }


def _style(history, gross, current):
    growth = float(history[GROWTH].tail(20).std(ddof=1))
    dividend = float(history[DIVIDEND].tail(20).std(ddof=1))
    selected = GROWTH if growth <= dividend else DIVIDEND
    return current, {selected: 1.0}, {GROWTH: 0.5, DIVIDEND: 0.5}, {
        'growth_vol20': growth, 'dividend_vol20': dividend, 'selected': selected,
        'parent': 'static_style_half',
    }


def _generate(base, returns, observed, *, selector, required, fixed):
    roles = ('information', 'matched', *fixed)
    outputs = {role: base * 0.0 for role in roles}
    original_rows, control_rows = [], {role: [] for role in fixed}
    current = TEN_YEAR
    for date in base.index:
        b = base.loc[date].to_numpy(float)
        gross = float(b.sum())
        risk = returns.loc[:date].tail(63).reindex(columns=base.columns)
        needed = set(required) | set(base.columns[b > 0])
        seen = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
        ready = len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.all().all()
        row = {'formation_date': date, 'risk_ready': bool(ready),
               'base_fallback': not ready, 'base_gross': gross}
        controls = {role: dict(row) for role in fixed}
        if not ready:
            for role in roles:
                outputs[role].loc[date] = b
        else:
            current, information, matched, facts = selector(risk, gross, current)
            covariance = risk.cov().to_numpy()
            ceiling = max(0.0, float(b @ covariance @ b))
            row.update(facts, base_variance=ceiling)
            allocations = {'information': information, 'matched': matched,
                           **{role: {code: 1.0} for role, code in fixed.items()}}
            for role, raw in allocations.items():
                weights = np.zeros(len(b))
                for code, fraction in raw.items():
                    weights[base.columns.get_loc(code)] = gross * float(fraction)
                variance = max(0.0, float(weights @ covariance @ weights))
                scale = min(1.0, np.sqrt(ceiling / variance)) if variance > 1e-28 else 0.0
                target = weights * scale
                final_variance = float(target @ covariance @ target)
                require(np.isfinite(target).all() and target.min() >= 0 and
                        target.sum() <= gross + 1e-10, 'invalid allocation')
                require(final_variance <= ceiling + 1e-12, 'Base covariance ceiling violated')
                outputs[role].loc[date] = target
                evidence = controls.get(role, row)
                if role in fixed:
                    evidence.update(selected=fixed[role], base_variance=ceiling)
                evidence.update({role + '_scale': float(scale), role + '_variance': final_variance,
                                 role + '_gross': float(target.sum()), role + '_raw': str(raw)})
        original_rows.append(row)
        for role, records in control_rows.items():
            records.append(controls[role])
    original = pd.DataFrame(original_rows)
    receipts = {'information': original, 'matched': original.copy(),
                **{role: pd.DataFrame(rows) for role, rows in control_rows.items()}}
    return outputs, receipts


def duration_cost_hurdle(base, returns, observed):
    """Start each cohort with the ten-year selection and the original switching hurdle."""
    return _generate(base, returns, observed, selector=_duration, required=_DURATION_OBSERVED,
                     fixed={'fixed_five_year': FIVE_YEAR, 'fixed_ten_year': TEN_YEAR})


def style_volatility_regime(base, returns, observed):
    """Select the lower trailing sample volatility with the original growth tie break."""
    return _generate(base, returns, observed, selector=_style, required=_STYLE_OBSERVED,
                     fixed={'fixed_dividend': DIVIDEND})

"""Frozen macro offense targets for the nine-market trend pool (Round 80)."""

import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend_growth import (
    GROWTH, SP500, growth_class_target, equal_growth_target, rank_growth_scores, run_growth_policy,
)
from quant_research_signals.trend_global_rotation import GROUPS


NONFERROUS = '159980.SZ'
ENERGY_CHEMICAL = '159981.SZ'
_MACRO_COLUMNS = (
    'term_ratio', 'prior_peak_ratio', 'real_yield_change',
    'nominal_yield_change', 'breakeven_change', 'insurance_vix',
    'realized_vol21',
)


def _macro_row(view, day):
    panel = view['macro_facts']
    require(isinstance(panel, pd.DataFrame) and isinstance(panel.index, pd.DatetimeIndex)
            and panel.index.is_unique and panel.index.is_monotonic_increasing
            and set(_MACRO_COLUMNS).issubset(panel.columns), 'invalid macro facts panel')
    return panel.loc[day] if day in panel.index else pd.Series(dtype=float)


def _number(row, name, *, positive=False, nonnegative=False):
    value = row.get(name, np.nan)
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(value) or (positive and value <= 0) or (nonnegative and value < 0):
        return None
    return value


def _momentum(state, day, length, code):
    value = state['momentum'][length].at[day, code]
    return float(value) if pd.notna(value) and np.isfinite(value) else None


def _growth_positive(state, day, length):
    score = _momentum(state, day, length, GROWTH)
    return score is not None and score > 0


def _term_price(state, day):
    growth = _momentum(state, day, 126, GROWTH)
    sp500 = _momentum(state, day, 126, SP500)
    return growth is not None and sp500 is not None and growth > 0 and growth > sp500


def _normal_term(view, day):
    ratio = _number(_macro_row(view, day), 'term_ratio', positive=True)
    return ratio is not None and ratio < 1


def _panic_release(view, day):
    row = _macro_row(view, day)
    ratio = _number(row, 'term_ratio', positive=True)
    peak = _number(row, 'prior_peak_ratio', positive=True)
    return ratio is not None and peak is not None and ratio < 1 and peak >= 1


def _rate_pair(view, day):
    row = _macro_row(view, day)
    real = _number(row, 'real_yield_change')
    nominal = _number(row, 'nominal_yield_change')
    return real, nominal


def _real_declines(view, day):
    real, nominal = _rate_pair(view, day)
    return real is not None and nominal is not None and real < 0


def _nominal_declines(view, day):
    real, nominal = _rate_pair(view, day)
    return real is not None and nominal is not None and nominal < 0


def _breakeven_rises(view, day):
    real, nominal = _rate_pair(view, day)
    breakeven = _number(_macro_row(view, day), 'breakeven_change')
    return real is not None and nominal is not None and breakeven is not None and breakeven > 0


def _insurance_exceeds_realized(view, day):
    row = _macro_row(view, day)
    implied = _number(row, 'insurance_vix', positive=True)
    realized = _number(row, 'realized_vol21', nonnegative=True)
    return implied is not None and realized is not None and implied > realized


def rank_commodities(state, day):
    scores = state['momentum'][126].loc[day, [NONFERROUS, ENERGY_CHEMICAL]]
    return tuple(rank_growth_scores(scores))


def _switch(state, day, triggered, selected, *, mechanism):
    parent, parent_facts = growth_class_target(state, day, GROUPS)
    target = equal_growth_target(selected) if triggered else parent
    return target, {
        'mechanism': mechanism, 'trigger': bool(triggered),
        'selected': tuple(selected) if triggered else tuple(parent_facts['selected']),
        'parent_winning_class': parent_facts['winning_class'],
    }


def trend_macro_term_lead(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        triggered = _term_price(state, day) and _normal_term(view, day)
        return _switch(state, day, triggered, (GROWTH,), mechanism='term_lead')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_relative_only(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        return _switch(state, day, _term_price(state, day), (GROWTH,), mechanism='relative_only')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_term_sp500(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        triggered = _term_price(state, day) and _normal_term(view, day)
        return _switch(state, day, triggered, (SP500,), mechanism='term_sp500')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_panic_release(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        triggered = _growth_positive(state, day, 20) and _panic_release(view, day)
        return _switch(state, day, triggered, (GROWTH,), mechanism='panic_release')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_panic_sp500(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        triggered = _growth_positive(state, day, 20) and _panic_release(view, day)
        return _switch(state, day, triggered, (SP500,), mechanism='panic_sp500')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_recent_positive(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        return _switch(state, day, _growth_positive(state, day, 20), (GROWTH,),
                       mechanism='recent_positive')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_real_discount(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        triggered = _growth_positive(state, day, 126) and _real_declines(view, day)
        return _switch(state, day, triggered, (GROWTH,), mechanism='real_discount')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_nominal_discount(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        triggered = _growth_positive(state, day, 126) and _nominal_declines(view, day)
        return _switch(state, day, triggered, (GROWTH,), mechanism='nominal_discount')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_price_growth126(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        return _switch(state, day, _growth_positive(state, day, 126), (GROWTH,),
                       mechanism='price_growth126')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_inflation_cyclicals(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        ranked = rank_commodities(state, day)
        triggered = bool(ranked) and _breakeven_rises(view, day)
        return _switch(state, day, triggered, ranked[:1], mechanism='inflation_cyclicals')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_inflation_equal(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        ranked = rank_commodities(state, day)
        triggered = bool(ranked) and _breakeven_rises(view, day)
        return _switch(state, day, triggered, ranked, mechanism='inflation_equal')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_cyclical_price(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        ranked = rank_commodities(state, day)
        return _switch(state, day, bool(ranked), ranked[:1], mechanism='cyclical_price')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_insurance_premium(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        triggered = _growth_positive(state, day, 63) and _insurance_exceeds_realized(view, day)
        return _switch(state, day, triggered, (GROWTH,), mechanism='insurance_premium')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_premium_sp500(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        triggered = _growth_positive(state, day, 63) and _insurance_exceeds_realized(view, day)
        return _switch(state, day, triggered, (SP500,), mechanism='premium_sp500')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


def trend_macro_growth_price63(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def policy(view, state, day):
        return _switch(state, day, _growth_positive(state, day, 63), (GROWTH,),
                       mechanism='growth_price63')
    return run_growth_policy(values, policy, role=role, policy_config_sha256=policy_config_sha256,
                    source_gate_sha256=source_gate_sha256)


MACRO_RULES = (
    trend_macro_term_lead, trend_macro_relative_only, trend_macro_term_sp500,
    trend_macro_panic_release, trend_macro_panic_sp500, trend_macro_recent_positive,
    trend_macro_real_discount, trend_macro_nominal_discount, trend_macro_price_growth126,
    trend_macro_inflation_cyclicals, trend_macro_inflation_equal, trend_macro_cyclical_price,
    trend_macro_insurance_premium, trend_macro_premium_sp500, trend_macro_growth_price63,
)

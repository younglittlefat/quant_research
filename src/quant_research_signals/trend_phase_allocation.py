"""Frozen R69 close-observed phase, recovery, dependence, and allocation rules."""

import numpy as np
import pandas as pd

from quant_research_signals.model import require
from quant_research_signals.trend import live_risk_cap
from quant_research_signals.trend_recovery_allocation import _add_unheld
from quant_research_signals.trend_spiral import (
    SYMBOLS, allocate_trend_weights, _budget_limited, _budget_trace, calculate_trend_targets,
    _capped_waterfill, _close_acceptance, _empty, _low_selection,
    _source_panels, trend58_parent,
)


def _phase_scores(view, day):
    """Five 63-return opinions ending at the current and four earlier weekly closes."""
    index = view['prices'].index
    end = index.get_loc(day)
    scores = pd.DataFrame(np.nan, index=range(5), columns=SYMBOLS)
    ready = pd.Series(False, index=SYMBOLS)
    if end < 83:
        return scores, ready
    for phase in range(5):
        stop = end - 5 * phase
        dates = index[stop - 62:stop + 1]
        returns = view['returns'].loc[dates, SYMBOLS]
        amount = view['amount'].loc[dates, SYMBOLS]
        valid = (np.isfinite(returns).all() & np.isfinite(amount).all()
                 & amount.ge(0).all() & amount.sum().gt(0))
        value = (returns * amount).sum() / amount.sum().where(amount.sum().gt(0))
        scores.loc[phase, valid.index[valid]] = value.loc[valid]
    sigma = view['sigma'].loc[day]
    ready = (np.isfinite(scores).all() & np.isfinite(sigma) & sigma.gt(0))
    return scores, ready


def _phase_policy(values, selector, *, role, policy_config_sha256, source_gate_sha256):
    def rule(view, day):
        scores, ready = _phase_scores(view, day)
        chosen = ready & selector(scores)
        return allocate_trend_weights(view, day, chosen), {
            'ready_count': int(ready.sum()), 'selected_count': int(chosen.sum()),
            'positive_opinion_counts': scores.gt(0).sum().to_dict(),
        }
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_phase_vote(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _phase_policy(values, lambda scores: scores.gt(0).sum().ge(3), role=role,
                         policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)


def trend_phase_current(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _phase_policy(values, lambda scores: scores.loc[0].gt(0), role=role,
                         policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)


def trend_phase_mean(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _phase_policy(values, lambda scores: scores.mean().gt(0), role=role,
                         policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256)


def _pullback(view, day, *, require_recent_fall):
    parent, _, _, _ = trend58_parent(view, day)
    prices = view['prices'].loc[:day].tail(253)
    if len(prices) != 253:
        return parent, {'history_ready_count': 0, 'added_count': 0,
                        'risk_feasible_increment': 0., 'parent_gross': float(parent.sum())}
    ready = np.isfinite(prices).all() & prices.gt(0).all()
    sigma = view['sigma'].loc[day]
    chosen = (parent.eq(0) & ready & np.isfinite(sigma) & sigma.gt(0)
              & prices.iloc[-22].gt(prices.iloc[0]))
    if require_recent_fall:
        chosen &= prices.iloc[-1].lt(prices.iloc[-22])
    target, facts = _add_unheld(view, day, parent, chosen)
    return target, {**facts, 'history_ready_count': int(ready.sum()),
                    'parent_gross': float(parent.sum()), 'candidate_gross': float(target.sum())}


def trend_long_pullback(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _pullback(view, day, require_recent_fall=True)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_pullback_long_only(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _pullback(view, day, require_recent_fall=False)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _majority_probability(probabilities):
    """Exact Poisson-binomial probability of strictly more than half successes."""
    distribution = np.array([1.])
    for probability in probabilities:
        require(np.isfinite(probability) and 0 <= probability <= 1,
                'invalid independent marginal probability')
        next_distribution = np.zeros(len(distribution) + 1)
        next_distribution[:-1] += distribution * (1 - probability)
        next_distribution[1:] += distribution * probability
        distribution = next_distribution
    return float(distribution[len(probabilities) // 2 + 1:].sum())


def _excess_k(view, day, *, positive):
    parent, _, _, _ = trend58_parent(view, day)
    held = parent.index[parent.gt(0)]
    facts = {'held_count': len(held), 'observed_majority_frequency': 0.,
             'independent_majority_probability': 0., 'current_k': 0.}
    if len(held) < 3:
        return parent, 0., facts
    history = view['returns'].loc[:day, held].tail(63)
    if len(history) != 63 or not np.isfinite(history).all().all():
        return parent, 0., facts
    events = history.gt(0) if positive else history.lt(0)
    q = events.mean().to_numpy()
    observed = float(events.sum(axis=1).ge(len(held) // 2 + 1).mean())
    expected = _majority_probability(q)
    k = (min(1., max(0., (observed - expected) / (1 - expected)))
         if expected < 1 else 0.)
    return parent, k, {**facts, 'observed_majority_frequency': observed,
                       'independent_majority_probability': expected, 'current_k': k}


def _excess_policy(values, *, positive, lagged, role, policy_config_sha256, source_gate_sha256):
    previous_k = 0.
    def rule(view, day):
        nonlocal previous_k
        parent, current_k, facts = _excess_k(view, day, positive=positive)
        applied = previous_k if lagged else current_k
        previous_k = current_k
        target = parent * (1 - applied)
        return target, {**facts, 'applied_k': applied, 'parent_gross': float(parent.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_excess_coloss(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _excess_policy(values, positive=False, lagged=False, role=role,
                          policy_config_sha256=policy_config_sha256,
                          source_gate_sha256=source_gate_sha256)


def trend_excess_coloss_lag(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _excess_policy(values, positive=False, lagged=True, role=role,
                          policy_config_sha256=policy_config_sha256,
                          source_gate_sha256=source_gate_sha256)


def trend_excess_cogain(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _excess_policy(values, positive=True, lagged=False, role=role,
                          policy_config_sha256=policy_config_sha256,
                          source_gate_sha256=source_gate_sha256)


def _gap_histories(view, day, held):
    prices = view['prices'].loc[:day, held].tail(64)
    if len(prices) != 64 or not np.isfinite(prices).all().all() or not prices.gt(0).all().all():
        return None
    raw, opened = _source_panels(view, 'raw_close', 'observed_open')
    raw, opened = raw.loc[prices.index, held], opened.loc[prices.index, held]
    if (not np.isfinite(raw.iloc[1:]).all().all() or not raw.iloc[1:].gt(0).all().all()
            or not np.isfinite(opened.iloc[1:]).all().all()
            or not opened.iloc[1:].gt(0).all().all()):
        return None
    factor = prices.iloc[1:] / raw.iloc[1:]
    previous = prices.shift(1).iloc[1:]
    with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
        gap = np.log(opened.iloc[1:] * factor / previous)
        intraday = np.log(raw.iloc[1:] / opened.iloc[1:])
    if not np.isfinite(gap).all().all() or not np.isfinite(intraday).all().all():
        return None
    return gap, intraday


def _gap_tail_target(view, day, measure):
    parent, _, _, _ = trend58_parent(view, day)
    held = parent.index[parent.gt(0)]
    if not len(held):
        return parent, {'history_ready': False, 'positive_tail_count': 0,
                        'parent_gross': 0., 'candidate_gross': 0.}
    histories = _gap_histories(view, day, held)
    if histories is None:
        return parent, {'history_ready': False, 'positive_tail_count': 0,
                        'parent_gross': float(parent.sum()), 'candidate_gross': float(parent.sum())}
    series = measure(*histories)
    tail = pd.Series({code: max(0., -float(series[code].nsmallest(7).mean())) for code in held})
    positive = tail[tail.gt(0)]
    if positive.empty:
        return parent, {'history_ready': True, 'positive_tail_count': 0,
                        'parent_gross': float(parent.sum()), 'candidate_gross': float(parent.sum())}
    denominator = float(positive.median())
    score = 1 / view['sigma'].loc[day, held] / (1 + tail / denominator)
    require(np.isfinite(score).all() and score.gt(0).all(), 'invalid tail allocation score')
    target = _empty(view)
    target.loc[held] = _capped_waterfill(score, float(parent.sum()))
    target = live_risk_cap(target, view, day)
    return target, {'history_ready': True, 'positive_tail_count': len(positive),
                    'tail': tail.to_dict(), 'parent_gross': float(parent.sum()),
                    'candidate_gross': float(target.sum())}


def trend_gap_tail_allocation(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _gap_tail_target(view, day, lambda gap, intraday: gap)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_intraday_tail_allocation(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _gap_tail_target(view, day, lambda gap, intraday: intraday)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_gap_budgeted_parent(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        candidate, facts = _gap_tail_target(view, day, lambda gap, intraday: gap)
        parent, _, _, _ = trend58_parent(view, day)
        target = _budget_limited(view, day, parent, float(candidate.sum()))
        return target, {**facts, **_budget_trace(candidate, target)}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _flow_options(view, day):
    low, _, low_facts = _low_selection(view, day, downside=False)
    k = int(low.sum())
    empty = pd.Series(False, index=SYMBOLS)
    if not low_facts['history_ready'] or k == 0:
        return empty, empty, empty, {'low_slot_count': k, 'common_ready_count': 0}
    accepted, score, _, acceptance_facts = _close_acceptance(view, day)
    if not acceptance_facts['history_ready']:
        return empty, empty, empty, {'low_slot_count': k, 'common_ready_count': 0}
    correlation = pd.Series(low_facts['score'], index=SYMBOLS)
    common = accepted & np.isfinite(correlation)
    order = {symbol: i for i, symbol in enumerate(SYMBOLS)}
    corr_rank = sorted((symbol for symbol in SYMBOLS if common[symbol]),
                       key=lambda symbol: (correlation[symbol], order[symbol]))
    positive = [symbol for symbol in corr_rank if np.isfinite(score[symbol]) and score[symbol] > 0]
    score_rank = sorted(positive, key=lambda symbol: (-score[symbol], order[symbol]))
    candidate, corr_only, score_only = empty.copy(), empty.copy(), empty.copy()
    candidate.loc[positive[:k]] = True
    corr_only.loc[corr_rank[:k]] = True
    score_only.loc[score_rank[:k]] = True
    return candidate, corr_only, score_only, {
        'low_slot_count': k, 'common_ready_count': int(common.sum()),
        'positive_acceptance_count': len(positive),
    }


def trend_flow_diversifiers(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        chosen, _, _, facts = _flow_options(view, day)
        return allocate_trend_weights(view, day, chosen), {**facts, 'selected_count': int(chosen.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_flow_corr_only(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        chosen, corr_only, _, facts = _flow_options(view, day)
        candidate = allocate_trend_weights(view, day, chosen)
        reference = allocate_trend_weights(view, day, corr_only)
        target = _budget_limited(view, day, reference, float(candidate.sum()))
        return target, {**facts, **_budget_trace(candidate, target),
                        'selected_count': int(corr_only.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend_flow_score_only(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        chosen, _, score_only, facts = _flow_options(view, day)
        candidate = allocate_trend_weights(view, day, chosen)
        reference = allocate_trend_weights(view, day, score_only)
        target = _budget_limited(view, day, reference, float(candidate.sum()))
        return target, {**facts, **_budget_trace(candidate, target),
                        'selected_count': int(score_only.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


R69_FUNCTIONS = (
    trend_phase_vote, trend_phase_current, trend_phase_mean,
    trend_long_pullback, trend_pullback_long_only,
    trend_excess_coloss, trend_excess_coloss_lag, trend_excess_cogain,
    trend_gap_tail_allocation, trend_intraday_tail_allocation,
    trend_gap_budgeted_parent, trend_flow_diversifiers,
    trend_flow_corr_only, trend_flow_score_only,
)

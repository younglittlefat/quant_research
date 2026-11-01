"""Cross-asset close-observed allocations; account execution remains external."""
import numpy as np
import pandas as pd


def eligibility(values, day, arm):
    from quant_research_signals.model import require
    require(arm in ('trend', 'cash', 'no_trend'), 'unknown trend arm')
    valid = values['momentum'].loc[day].notna() & values['sigma'].loc[day].gt(0)
    if arm == 'trend':
        valid &= values['momentum'].loc[day].gt(0)
    elif arm == 'cash':
        valid[:] = False
    return valid


def live_risk_cap(weights, values, day):
    from quant_research_signals.model import require
    live = weights[weights > 0]
    if live.empty:
        return weights
    history = values['returns'].loc[:day, live.index].tail(63)
    require(len(history) == 63 and history.notna().all().all(), 'risk history incomplete')
    from quant_research_signals.operators import covariance_sigma
    vol = covariance_sigma(live.to_numpy(), history.cov().to_numpy()*252)
    return weights*min(1., .045/vol) if vol else weights*0.


def weighted_target(values, day, valid, score):
    from quant_research_signals.trend import live_risk_cap
    target = pd.Series(0., index=list(values['prices'].columns))
    if valid.any():
        target.loc[valid.index[valid]] = .75*(score/score.sum()).clip(upper=.25)
        target = live_risk_cap(target, values, day)
    return target


def standard_target(values, day, arm, model):
    from quant_research_signals.trend import eligibility, weighted_target, live_risk_cap
    from quant_research_signals.model import require
    valid = eligibility(values, day, arm)
    feature = {'downside_budget': 'downside', 'tail_budget': 'tail', 'ulcer_budget': 'ulcer',
               'liquidity_budget': 'liquidity'}.get(model)
    if feature:
        valid &= values[feature].loc[day].gt(0)
    eligible = valid.index[valid]
    score = 1/values['sigma'].loc[day, eligible]
    if model in ('downside_budget', 'tail_budget', 'ulcer_budget'):
        score = 1/values[feature].loc[day, eligible]
    elif model == 'liquidity_budget':
        score = score*np.sqrt(values['liquidity'].loc[day, eligible])
    elif model == 'correlation_budget' and len(eligible):
        history = values['returns'].loc[:day, eligible].tail(63)
        require(history.notna().all().all(), 'correlation history incomplete')
        corr = history.corr()
        require(np.isfinite(corr.to_numpy()).all(), 'invalid correlation')
        score = score/corr.clip(lower=0).sum(axis=1)
    if model == 'class_budget':
        raw = pd.Series(0., index=eligible)
        symbols = list(values['prices'].columns)
        for group in (symbols[:3], symbols[3:]):
            members = [s for s in eligible if s in group]
            if members:
                raw.loc[members] = .5*score.loc[members]/score.loc[members].sum()
        target = pd.Series(0., index=symbols)
        target.loc[eligible] = .75*raw.clip(upper=.25)
        return valid, live_risk_cap(target, values, day)
    return valid, weighted_target(values, day, valid, score)


def allocation_policy(values, *, arm, model, policy_config_sha256, source_gate_sha256,
                      target_rule, trace=False, daily_parent=False):
    from quant_research_signals.model import Calculation
    from quant_research_signals.trend import live_risk_cap
    sessions, symbols = values['sessions'], list(values['prices'].columns)
    schedule = sessions[:-1] if model == 'phase_ensemble' or daily_parent else sessions[:-1:20]
    weights = pd.DataFrame(np.nan, index=sessions, columns=symbols)
    previous, sleeves, decisions, traces = pd.Series(0., index=symbols), None, [], []
    for i, day in enumerate(schedule):
        valid, desired = target_rule(values, day, arm, model)
        current, skipped = desired, False
        l1 = float((desired-previous).abs().sum())
        if model == 'phase_ensemble':
            if sleeves is None:
                sleeves = np.tile(current.to_numpy(), (20, 1))
            sleeves[i % 20] = current.to_numpy()
            current = live_risk_cap(pd.Series(sleeves.mean(axis=0), index=symbols), values, day)
        elif model == 'turnover_band':
            safe = live_risk_cap(previous.where(valid, 0.), values, day)
            l1 = float((desired-safe).abs().sum())
            if l1 < .05:
                current = safe
                skipped = bool(np.array_equal(current.to_numpy(), previous.to_numpy()))
        if not skipped:
            decisions.append(day)
        weights.loc[day] = current
        traces.append({'formation_date': day, 'eligible_count': int(valid.sum()), 'gross_target': float(current.sum()),
                       'l1_to_safe_prior_target': l1, 'rebalance_skipped': skipped})
        previous = current.copy()
    receipt = pd.DataFrame({'formation_date': sessions, 'decision_mode': 'declared_target_policy',
        'policy_config_sha256': policy_config_sha256, 'source_gate_sha256': source_gate_sha256})
    receipt['model'], receipt['arm'] = model, arm
    details = {'decision_mode': 'declared_target_policy'}
    if trace:
        details['formation_trace'] = pd.DataFrame(traces)
    else:
        receipt['clock'] = 'T-close observations, next raw-open; no future fitted returns'
    return Calculation({arm: weights.ffill().fillna(0.)}, pd.DatetimeIndex(decisions), {arm: receipt}, {},
                       {'model': model}, {arm: details})


def allocation(values, *, arm, model, policy_config_sha256, source_gate_sha256, trace=False, daily_parent=False):
    from quant_research_signals.trend import allocation_policy, standard_target
    from quant_research_signals.model import require
    require(model in ('parent', 'class_budget', 'downside_budget', 'correlation_budget', 'phase_ensemble',
                      'tail_budget', 'ulcer_budget', 'liquidity_budget', 'turnover_band'), 'unknown training allocation')
    return allocation_policy(values, arm=arm, model=model, policy_config_sha256=policy_config_sha256,
                             source_gate_sha256=source_gate_sha256, target_rule=standard_target,
                             trace=trace, daily_parent=daily_parent)


def absolute_momentum(values, *, arm, policy_config_sha256, source_gate_sha256):
    from quant_research_signals.model import Calculation, require
    from quant_research_signals.operators import absolute_risk_cap
    require(arm in ('trend', 'cash', 'no_trend'), 'unknown frozen arm')
    sessions, prices = values['sessions'], values['prices']
    momentum, volatility = values['momentum'], values['sigma']
    decisions = sessions[:-1:20]
    weights = pd.DataFrame(np.nan, index=sessions, columns=list(prices.columns))
    for day in decisions:
        valid = momentum.loc[day].notna() & volatility.loc[day].gt(0)
        if arm == 'trend':
            valid &= momentum.loc[day].gt(0)
        elif arm == 'cash':
            valid[:] = False
        eligible = valid.index[valid]
        target = pd.Series(0., index=prices.columns)
        if len(eligible):
            inverse = 1/volatility.loc[day, eligible]
            raw = (inverse/inverse.sum()).clip(upper=.25)*.75
            target.loc[eligible] = absolute_risk_cap(raw, values['returns'], day)
        weights.loc[day] = target
    receipt = pd.DataFrame({'formation_date': sessions, 'decision_mode': 'declared_target_policy',
        'policy_config_sha256': policy_config_sha256, 'source_gate_sha256': source_gate_sha256,
        'signal_clock': 'T-close 23:59; 252-session trend; 63-session risk; next raw-open', 'arm': arm})
    return Calculation({arm: weights.ffill().fillna(0.)}, decisions, {arm: receipt}, {},
                       {'scope': 'admitted historical price observations'},
                       {arm: {'decision_mode': 'declared_target_policy'}})


def session_absorption(values, *, arm, policy_config_sha256, source_gate_sha256):
    """The historical signed overnight/intraday correlation allocation."""
    from quant_research_signals.model import Calculation, require
    from quant_research_signals.trend import live_risk_cap, weighted_target
    require(arm in ('trend', 'no_trend', 'cash', 'reverse'), 'unknown session absorption arm')
    sessions, symbols = values['sessions'], list(values['prices'].columns)
    signal, sigma = values['session_absorption'], values['sigma']
    weights = pd.DataFrame(np.nan, index=sessions, columns=symbols)
    decisions, trace = [], []
    for day in sessions[:-1:20]:
        valid = sigma.loc[day].gt(0) & signal.loc[day].notna()
        chosen = valid & (signal.loc[day].lt(0) if arm == 'reverse' else signal.loc[day].gt(0))
        eligible = chosen.index[chosen]
        target = weighted_target(values, day, chosen, 1/sigma.loc[day, eligible])
        if arm == 'cash':
            target *= 0
        elif arm == 'no_trend':
            eligible = valid.index[valid]
            neutral = weighted_target(values, day, valid, 1/sigma.loc[day, eligible])
            target = (live_risk_cap((neutral*target.sum()/neutral.sum()).clip(upper=.1875), values, day)
                      if neutral.sum() > 0 else neutral)
        weights.loc[day] = target
        decisions.append(day)
        trace.append({'date': day, 'target_gross': float(target.sum()),
                      'selected_assets': int((target > 0).sum()), 'valid_assets': int(valid.sum()),
                      'signal': signal.loc[day].to_dict()})
    receipt = pd.DataFrame({'formation_date': sessions, 'decision_mode': 'declared_target_policy',
        'policy_config_sha256': policy_config_sha256, 'source_gate_sha256': source_gate_sha256})
    receipt['model'], receipt['arm'] = 'session_absorption', arm
    receipt['signal_clock'] = 'T close information, next raw open; no Base warm-up'
    receipt['optional_assets_reason'] = ('Each rule selects any qualifying macro7 carrier; no individual ETF or asset class '
                                         'is an indispensable leg. No fixed allocation or hedge claims.')
    implementation = {'signal_start': str(sessions[0].date()), 'required_instruments': []}
    return Calculation({arm: weights.ffill().fillna(0.)}, pd.DatetimeIndex(decisions), {arm: receipt},
                       implementation, {'model': 'session_absorption'},
                       {arm: {'decision_mode': 'declared_target_policy', 'formation_trace': pd.DataFrame(trace)}})

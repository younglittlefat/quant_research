"""Cross-asset close-observed allocations; account execution remains external."""
import numpy as np
import pandas as pd


def _component_members(order, clusters):
    selected, counts = [], {}
    for column in order:
        if len(selected) >= 20:
            break
        group = int(clusters[column])
        if group >= 0 and counts.get(group, 0) >= 2:
            continue
        selected.append(column)
        if group >= 0:
            counts[group] = counts.get(group, 0)+1
    return selected


def _component_limits(weights, clusters):
    """Frozen downward caps, with pool order breaking equal-weight ties."""
    weights = np.asarray(weights, dtype=float)
    order = sorted(np.flatnonzero(weights > 0), key=lambda column: (-weights[column], column))
    selected = _component_members(order, clusters)
    result = np.zeros_like(weights)
    result[selected] = np.minimum(weights[selected], .15)
    for group in np.unique(clusters):
        if group < 0:
            continue
        members = clusters == group
        total = float(result[members].sum())
        if total > .30:
            result[members] *= .30/total
    total = float(result.sum())
    if total > .95:
        result *= .95/total
    return result


def _component_episodes(mixed, all_long, all_flat):
    rows, columns = mixed.shape
    episode = np.zeros((rows, columns), dtype=int)
    starts = np.zeros_like(mixed)
    recovery = np.zeros_like(episode)
    recovery_day = np.zeros_like(episode)
    for column in range(columns):
        number, active, recovered, age = 0, 0, 0, 5
        for row in range(rows):
            if mixed[row, column] and not active:
                number += 1
                active = number
                starts[row, column] = True
            episode[row, column] = active
            if active and (all_long[row, column] or all_flat[row, column]):
                if all_long[row, column]:
                    recovered, age = active, 0
                active = 0
            if age < 5:
                recovery[row, column] = recovered
                recovery_day[row, column] = age+1
                age += 1
    return {"episode": episode, "episode_start": starts,
            "recovery_episode": recovery, "recovery_day": recovery_day}


def component_inputs(frames, *, sessions, component_config, symbols):
    """Prepare this cohort's state and allocations from already projected bars."""
    from quant_research_signals.model import require
    from quant_research_signals.trend_components import component_state
    from quant_research_signals.trend_deployed import momentum_scores, cluster_assignments
    sessions = pd.DatetimeIndex(sessions)
    require(len(sessions) > 0 and sessions.is_unique and sessions.is_monotonic_increasing,
            'invalid component cohort sessions')
    components = component_config['production']['manifest']['family_mix_config']['components']
    require([(c['strategy'], c['weight']) for c in components] ==
            [('macd_cross', .56), ('supertrend', .24), ('aroon_hybrid', .20)],
            'component strategies or weights differ from the frozen policy')
    shape = len(sessions), len(symbols)
    intent = np.full((shape[0], 3, shape[1]), np.nan)
    observed = np.zeros(shape, dtype=bool)
    sigma = np.full(shape, np.nan)
    prices = np.full(shape, np.nan)
    clusters = np.full(shape, -1, dtype=int)
    parent = np.zeros(shape)
    macd_parent = np.zeros(shape)
    last_states = {}
    for row, day in enumerate(sessions):
        start = day-pd.Timedelta(days=500)
        window = {symbol: frame.loc[start:day] for symbol, frame in frames.items()
                  if not frame.loc[start:day].empty}
        for column, symbol in enumerate(symbols):
            if symbol not in window:
                continue
            frame = window[symbol]
            latest = frame.index[-1]
            observed[row, column] = latest == day
            prices[row, column] = float(frame.close.iloc[-1])
            if symbol not in last_states or last_states[symbol][0] != latest:
                states = [component_state(c['strategy'], frames[symbol], latest, c) for c in components]
                last_states[symbol] = latest, states
            for component, state in enumerate(last_states[symbol][1]):
                if state['ready']:
                    intent[row, component, column] = float(state['intended_position'])
            changes = frame.close.pct_change().dropna()
            if not changes.empty:
                volatility = changes.ewm(alpha=.06, adjust=False).std().iloc[-1]
                sigma[row, column] = .0001 if pd.isna(volatility) or volatility < .0001 else volatility
        if not window:
            continue
        if any(len(frame) >= 31 for frame in window.values()):
            groups = cluster_assignments(window, window=60, threshold=.5, method='average')
            clusters[row] = [groups.get(symbol, -1) for symbol in symbols]
        scores = momentum_scores(window, day, {'20d': .3, '60d': .4, '120d': .3})
        if scores.empty:
            continue
        score = dict(zip(scores.symbol, scores.raw_score))
        order = sorted((i for i, symbol in enumerate(symbols) if symbol in score),
                       key=lambda i: (-score[symbols[i]], i))[:10]
        sleeves = []
        for component in range(3):
            eligible = [i for i in order if intent[row, component, i] == 1 and np.isfinite(sigma[row, i])]
            selected = _component_members(eligible, clusters[row])
            weights = np.zeros(shape[1])
            if selected:
                inverse = 1/sigma[row, selected]
                weights[selected] = inverse/inverse.sum()
            sleeves.append(_component_limits(weights, clusters[row]))
        macd_parent[row] = sleeves[0]
        parent[row] = _component_limits(np.asarray([.56, .24, .20]) @ np.asarray(sleeves), clusters[row])
    ready = np.isfinite(intent).all(axis=1)
    all_long = ready & (intent == 1).all(axis=1)
    all_flat = ready & (intent == 0).all(axis=1)
    support = np.einsum('c,rcs->rs', np.asarray([.56, .24, .20]), intent)
    mixed = ready & ~all_long & ~all_flat
    data = {'sessions': sessions, 'symbols': list(symbols), 'parent': parent, 'macd_parent': macd_parent,
            'intent': intent, 'all_ready': ready, 'support': support, 'mixed': mixed,
            'all_long': all_long, 'all_flat': all_flat, 'observed': observed,
            'stale': np.isfinite(intent).any(axis=1) & ~observed, 'sigma': sigma,
            'prices': prices, 'clusters': clusters}
    data.update(_component_episodes(mixed, all_long, all_flat))
    return {'component_data': data}


def _component_result(values, weights, arm, policy_config_sha256, source_gate_sha256, *, policy, extra=None):
    from quant_research_signals.model import Calculation
    data = values['component_data']
    sessions, symbols = data['sessions'], data['symbols']
    targets = pd.DataFrame(weights, index=sessions, columns=symbols)
    receipt = pd.DataFrame({'formation_date': sessions, 'decision_mode': 'declared_target_policy',
                            'policy_config_sha256': policy_config_sha256,
                            'source_gate_sha256': source_gate_sha256, 'component_policy': policy})
    trace = {'formation_date': np.repeat(sessions.to_numpy(), len(symbols)),
             'ts_code': np.tile(symbols, len(sessions)), 'parent_target': data['parent'].ravel(),
             'target_weight': np.asarray(weights).ravel()}
    for key in ('all_ready', 'support', 'mixed', 'all_long', 'all_flat', 'observed', 'stale',
                'episode', 'episode_start', 'recovery_episode', 'recovery_day'):
        trace[key] = data[key].ravel()
    for component, name in enumerate(('macd_intent', 'supertrend_intent', 'aroon_intent')):
        trace[name] = data['intent'][:, component, :].ravel()
    for key, value in (extra or {}).items():
        trace[key] = value.ravel()
    return Calculation({arm: targets}, sessions[:-1], {arm: receipt},
                       {'version': 2, 'signal_start': str(sessions[0].date()),
                        'required_instruments': [], 'participation': {}},
                       {'component_policy': policy},
                       {arm: {'decision_mode': 'declared_target_policy', 'formation_trace': pd.DataFrame(trace)}})


def component_state_parent(values, *, arm, policy_config_sha256, source_gate_sha256):
    return _component_result(values, values['component_data']['parent'].copy(), arm,
                             policy_config_sha256, source_gate_sha256, policy='component_state_parent')


def component_half_budget(values, *, arm, policy_config_sha256, source_gate_sha256):
    return _component_result(values, .5*values['component_data']['parent'], arm,
                             policy_config_sha256, source_gate_sha256, policy='component_half_budget')


def component_cash_reference(values, *, arm, policy_config_sha256, source_gate_sha256):
    return _component_result(values, np.zeros_like(values['component_data']['parent']), arm,
                             policy_config_sha256, source_gate_sha256, policy='component_cash_reference')


def _component_cash_weights(data):
    return data['parent']*np.where(data['mixed'], data['support'], 1.)


def disagreement_cash(values, *, arm, policy_config_sha256, source_gate_sha256):
    return _component_result(values, _component_cash_weights(values['component_data']), arm,
                             policy_config_sha256, source_gate_sha256, policy='disagreement_cash')


def _component_held_targets(data, updates):
    result = np.zeros_like(data['parent'])
    previous = np.zeros(len(data['symbols']))
    for row in range(len(result)):
        previous = _component_limits(np.where(updates[row], data['parent'][row], previous), data['clusters'][row])
        result[row] = previous
    return result


def disagreement_inertia(values, *, arm, policy_config_sha256, source_gate_sha256):
    data = values['component_data']
    weights = _component_held_targets(data, data['all_ready'] & ~data['mixed'])
    return _component_result(values, weights, arm, policy_config_sha256, source_gate_sha256,
                             policy='disagreement_inertia')


def component_calendar_inertia(values, *, arm, policy_config_sha256, source_gate_sha256):
    data = values['component_data']
    updates = np.broadcast_to((np.arange(len(data['sessions'])) % 5 == 0)[:, None], data['parent'].shape)
    weights = _component_held_targets(data, updates)
    return _component_result(values, weights, arm, policy_config_sha256, source_gate_sha256,
                             policy='component_calendar_inertia')


def core_permission(values, *, arm, policy_config_sha256, source_gate_sha256):
    data = values['component_data']
    weights = np.zeros_like(data['parent'])
    previous = np.zeros(len(data['symbols']))
    for row in range(len(weights)):
        permitted = np.where(data['intent'][row, 0] == 1, data['parent'][row], 0.)
        desired = np.where(data['all_ready'][row], permitted, np.minimum(previous, data['parent'][row]))
        previous = _component_limits(desired, data['clusters'][row])
        weights[row] = previous
    return _component_result(values, weights, arm, policy_config_sha256, source_gate_sha256,
                             policy='core_permission')


def component_macd_only(values, *, arm, policy_config_sha256, source_gate_sha256):
    return _component_result(values, values['component_data']['macd_parent'].copy(), arm,
                             policy_config_sha256, source_gate_sha256, policy='component_macd_only')


def _component_price_targets(data, *, consensus_recovery):
    weights = np.zeros_like(data['parent'])
    anchors = np.full_like(weights, np.nan)
    blocked_trace = np.zeros_like(data['mixed'])
    anchor = np.full(len(data['symbols']), np.nan)
    blocked = np.zeros(len(data['symbols']), dtype=bool)
    for row in range(len(weights)):
        for column in range(len(anchor)):
            if not data['observed'][row, column]:
                continue
            price = data['prices'][row, column]
            if data['all_flat'][row, column]:
                anchor[column], blocked[column] = np.nan, False
                continue
            if data['mixed'][row, column] and np.isnan(anchor[column]):
                anchor[column] = price
            if np.isnan(anchor[column]):
                continue
            if data['all_long'][row, column] and price >= anchor[column]:
                anchor[column], blocked[column] = np.nan, False
            elif price < anchor[column]:
                blocked[column] = True
            elif not consensus_recovery:
                blocked[column] = False
        weights[row] = _component_limits(np.where(blocked, 0., data['parent'][row]), data['clusters'][row])
        anchors[row], blocked_trace[row] = anchor, blocked
    return weights, {'price_anchor': anchors, 'price_blocked': blocked_trace}


def conflict_price(values, *, arm, policy_config_sha256, source_gate_sha256):
    weights, extra = _component_price_targets(values['component_data'], consensus_recovery=True)
    return _component_result(values, weights, arm, policy_config_sha256, source_gate_sha256,
                             policy='conflict_price', extra=extra)


def conflict_anchor_only(values, *, arm, policy_config_sha256, source_gate_sha256):
    weights, extra = _component_price_targets(values['component_data'], consensus_recovery=False)
    return _component_result(values, weights, arm, policy_config_sha256, source_gate_sha256,
                             policy='conflict_anchor_only', extra=extra)


def _component_transfer_targets(data, recipients):
    weights = _component_cash_weights(data)
    for row in range(len(weights)):
        released = float((data['parent'][row]-weights[row]).sum())
        selected = recipients[row] & (data['parent'][row] > 0)
        if released > 0 and selected.any():
            inverse = 1/data['sigma'][row, selected]
            weights[row, selected] += released*inverse/inverse.sum()
        weights[row] = _component_limits(weights[row], data['clusters'][row])
    return weights


def consensus_transfer(values, *, arm, policy_config_sha256, source_gate_sha256):
    weights = _component_transfer_targets(values['component_data'], values['component_data']['all_long'])
    return _component_result(values, weights, arm, policy_config_sha256, source_gate_sha256,
                             policy='consensus_transfer')


def component_simple_transfer(values, *, arm, policy_config_sha256, source_gate_sha256):
    data = values['component_data']
    weights = _component_transfer_targets(data, np.ones_like(data['mixed']))
    return _component_result(values, weights, arm, policy_config_sha256, source_gate_sha256,
                             policy='component_simple_transfer')


def confirmation_inputs(values, *, symbols, assets, window, initial_cash, features):
    """Original imported trend panels, with warm-up separate from the cash account."""
    from quant_research_signals.model import require
    require(set(features) <= {'credit_confirmation', 'hedge_break'} and features,
            'unsupported historical trend confirmation feature')
    gate, runtime = values['admission'], values['runtime']
    require(gate['status'] == 'passed' and gate['source_gate_before_candidate_design'],
            'trend execution sources were not admitted')
    require(gate['initial_cash'] == initial_cash and set(assets) <= set(gate['ready_symbols']),
            'historical trend capital or assets differ from admission')
    sessions = pd.DatetimeIndex(pd.to_datetime(runtime['dates']))
    require(window == {'start': str(sessions[0].date()), 'end': str(sessions[-1].date())},
            'historical trend account window differs')
    q = values['signal_quotes'].copy()
    q.trade_date = pd.to_datetime(q.trade_date)
    require(not q.duplicated(['trade_date', 'ts_code']).any(), 'duplicate historical signal quote')
    calendar = pd.DatetimeIndex(sorted(q.trade_date.unique()))
    codes = sorted(q.ts_code.unique())
    require(codes == sorted(symbols) and set(codes) <= set(assets), 'historical signal universe differs')
    require(sessions.isin(calendar).all(), 'signal history omits account sessions')
    def pivot(field):
        return q.pivot(index='trade_date', columns='ts_code', values=field).reindex(index=calendar, columns=codes)
    total = pivot('total_return_index')
    returns = total.pct_change(fill_method=None)
    momentum = total/total.shift(63)-1
    volatility = returns.rolling(63, min_periods=40).std()*np.sqrt(252)
    eligible = pivot('eligible').eq(True) & momentum.notna() & pivot('adv20_cny').gt(1e6)
    family = q.groupby('ts_code').family.first().reindex(codes)
    result = {'calendar': calendar, 'codes': codes, 'family': family, 'features': {}, 'eligible': eligible,
              'mom': momentum, 'mom126': total/total.shift(126)-1,
              'score': momentum/volatility.clip(lower=.03)}
    if 'credit_confirmation' in features:
        source = values['margin']
        def aligned(field):
            frame = source[['available_at', field]].dropna().copy()
            frame.available_at = pd.to_datetime(frame.available_at)
            frame = frame.sort_values('available_at').drop_duplicates('available_at', keep='last')
            left = pd.DataFrame({'cutoff': calendar+pd.Timedelta(hours=23, minutes=59)})
            joined = pd.merge_asof(left, frame, left_on='cutoff', right_on='available_at', direction='backward')
            stale = (joined.cutoff-joined.available_at) > pd.Timedelta(days=10)
            return pd.Series(joined[field].mask(stale).to_numpy(float), index=calendar)
        credit = (aligned('rzmre')-aligned('rzche')).rolling(20).sum()/aligned('rzye')
        foreign = {'de_equity', 'fr_equity', 'us_equity', 'jp_equity', 'hk_equity', 'gold',
                   'govt_10y', 'govt_5y', 'soymeal_futures', 'industrial_futures', 'energy_chem_futures'}
        exposure = {name: .25 for name in family.unique() if name not in foreign and name not in ('broker', 'bank')}
        exposure.update(broker=1., bank=.5)
        result['features']['credit_confirmation'] = pd.DataFrame(
            np.outer(credit.to_numpy(), family.map(exposure).fillna(0).to_numpy()), index=calendar, columns=codes)
    if 'hedge_break' in features:
        broad = returns.loc[:, family.eq('cn_large300').to_numpy()].mean(axis=1)
        result['features']['hedge_break'] = -returns.rolling(63, min_periods=40).corr(broad)
    return result


def confirmation_allocation(values, *, key, direction, start, end):
    """One original five-session confirmation role through the shared pure selection."""
    from dataclasses import replace
    from quant_research_signals.model import require
    from quant_research_signals.native import trend_confirmation
    require(key in ('credit_confirmation', 'hedge_break') and direction in (-1, 0, 1),
            'unsupported historical trend confirmation role')
    role = {1: 'candidate', 0: 'control', -1: 'reverse'}[direction]
    calculation = trend_confirmation(values, key=key, roles=((role, direction),), start=start, end=end)
    require('510190.SH' not in calculation.targets[role] or calculation.targets[role]['510190.SH'].eq(0).all(),
            'unquoted original carrier can be held')
    return replace(calculation, details={role: {'decision_mode': 'declared_target_policy'}},
                   implementation={'version': 2, 'signal_start': str(calculation.decisions[0].date()),
                                   'required_instruments': [], 'participation': {}})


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



def trend_target(values, day, arm, model):
    from quant_research_signals.trend import eligibility, weighted_target, standard_target
    from quant_research_signals.model import require
    require(model in ('strength_budget', 'breadth_budget'), 'unknown trend holdout')
    if model == 'strength_budget':
        valid = eligibility(values, day, arm)
        eligible = valid.index[valid]
        score = 1/values['sigma'].loc[day, eligible]
        if arm == 'trend':
            score = score*values['momentum'].loc[day, eligible]
        return valid, weighted_target(values, day, valid, score)
    valid, target = standard_target(values, day, arm, 'parent')
    if valid.any():
        target *= int(valid.sum())/len(valid)
    return valid, target



def strength_breadth_allocation(values, *, arm, model, policy_config_sha256, source_gate_sha256, trace=False, daily_parent=False):
    from quant_research_signals.trend import allocation_policy
    from quant_research_signals.trend import trend_target
    return allocation_policy(values, arm=arm, model=model, policy_config_sha256=policy_config_sha256,
        source_gate_sha256=source_gate_sha256, target_rule=trend_target, trace=trace, daily_parent=daily_parent)



def _complete_formation_history(values, day, *panels):
    """All declared carriers have the genuine return anchors needed at formation."""
    returns = values['returns'].loc[:day, values['prices'].columns].tail(63)
    return (len(returns) == 63 and returns.notna().all().all() and
            all(panel.loc[day, values['prices'].columns].notna().all() for panel in panels))


def relative_path(values, *, arm, model, policy_config_sha256, source_gate_sha256,
                  cash_until_complete_history=False):
    """Relative path and relief rules using the frozen shared allocation lifecycle."""
    from dataclasses import replace
    from quant_research_signals.model import require
    from quant_research_signals.trend import allocation_policy, weighted_target, live_risk_cap
    require(model in ('path_efficiency', 'relief_downside', 'relief_direction'), 'unknown relative-path formula')
    require(arm in ('trend', 'no_trend', 'cash', 'reverse', 'simple'), 'unknown relative-path arm')
    prices, returns, sigma = values['prices'], values['returns'], values['sigma']
    ret63 = prices/prices.shift(63)-1
    if model == 'path_efficiency':
        signal = returns.rolling(63, min_periods=63).sum()/returns.abs().rolling(63, min_periods=63).sum()
        signal = signal.sub(signal.median(axis=1), axis=0)
        denominator = sigma
    else:
        signal = returns.shift(21).rolling(63, min_periods=63).std()-returns.rolling(21, min_periods=21).std()
        denominator = (sigma if model == 'relief_direction' else
                       np.sqrt(returns.clip(upper=0).pow(2).rolling(63, min_periods=63).mean()*252))
    if model == 'relief_direction':
        require({'close', 'high', 'low', 'amount_cny'} <= set(values['quotes']), 'original parent price fields missing')
    records, signal_start = [], [None]
    def target_rule(view, day, role, formula):
        if cash_until_complete_history:
            ready = _complete_formation_history(values, day, sigma, ret63, signal, denominator)
            if signal_start[0] is None:
                if not ready:
                    records.append({'date': day, 'target_gross': 0., 'selected_assets': 0,
                                    'valid_assets': 0, 'signal': {}, 'history_ready': False})
                    return pd.Series(False, index=prices.columns), pd.Series(0., index=prices.columns)
                signal_start[0] = day
            require(ready, 'complete formation history lost after first ready date')
        history = returns.loc[:day, prices.columns].tail(63)
        if formula != 'relief_direction':
            require(len(history) == 63 and history.notna().all().all(), 'correlation window unavailable')
        valid = sigma.loc[day].gt(0) & ret63.loc[day].notna() & signal.loc[day].notna()
        if formula == 'relief_direction':
            chosen = valid & (signal.loc[day].lt(0) if role == 'reverse' else
                              signal.loc[day].gt(0) & (True if role == 'simple' else ret63.loc[day].gt(0)))
        elif formula == 'relief_downside':
            valid &= denominator.loc[day].gt(0)
            chosen = valid & signal.loc[day].gt(0) & (ret63.loc[day].lt(0) if role == 'reverse' else ret63.loc[day].gt(0))
        else:
            chosen = valid & (signal.loc[day].lt(0) if role == 'reverse' else signal.loc[day].gt(0))
        score = 1/denominator.loc[day]
        require(score.loc[chosen].notna().all() and score.loc[chosen].gt(0).all(), 'allocation score unavailable')
        weight = weighted_target(view, day, chosen, score.loc[chosen])
        if role == 'cash':
            weight *= 0
        elif role == 'no_trend':
            require(score.loc[valid].notna().all() and score.loc[valid].gt(0).all(), 'allocation score unavailable')
            neutral = weighted_target(view, day, valid, score.loc[valid])
            weight = (live_risk_cap((neutral*weight.sum()/neutral.sum()).clip(upper=.1875), view, day)
                      if neutral.sum() > 0 else neutral)
        records.append({'date': day, 'target_gross': float(weight.sum()), 'selected_assets': int((weight > 0).sum()),
                        'valid_assets': int(valid.sum()), 'signal': signal.loc[day].to_dict(),
                        'history_ready': True})
        return valid, weight
    result = allocation_policy(values, arm=arm, model=model, policy_config_sha256=policy_config_sha256,
        source_gate_sha256=source_gate_sha256, target_rule=target_rule, trace=True)
    receipt = result.receipts[arm].copy()
    receipt['signal_clock'] = 'T close to next raw open'
    receipt['optional_assets_reason'] = 'All seven macro ETF carriers are optional; the rule selects a conditional subset or a whole-pool regime.'
    if model == 'relief_direction':
        receipt['signal_clock'] = 'T close to next raw open; no Base warm-up'
        receipt['optional_assets_reason'] = 'Each rule conditionally selects among seven optional macro ETF carriers; no one instrument is required for the hypothesis.'
    require(not cash_until_complete_history or signal_start[0] is not None,
            'no complete formation history in account window')
    declaration = {'version': 2, 'signal_start': str((signal_start[0] if cash_until_complete_history
                                                     else values['sessions'][0]).date()),
                   'required_instruments': [], 'participation': {}}
    return replace(result, receipts={arm: receipt}, implementation=declaration,
        details={arm: {'decision_mode': 'declared_target_policy', 'formation_trace': pd.DataFrame(records)}})



def cross_asset_gate(values, *, arm, model, policy_config_sha256, source_gate_sha256,
                     cash_until_complete_history=False):
    from dataclasses import replace
    from quant_research_signals.model import require
    from quant_research_signals.trend import allocation_policy, weighted_target, live_risk_cap
    require(model in ('breadth_gate', 'low_correlation'), 'unknown cross-asset gate')
    require(arm in ('trend', 'cash', 'no_trend', 'reverse', 'simple'), 'unknown gate arm')
    prices, returns, sigma = values['prices'], values['returns'], values['sigma']
    ret63, records, signal_start = prices/prices.shift(63)-1, [], [None]
    def target_rule(view, day, role, formula):
        if cash_until_complete_history:
            ready = _complete_formation_history(values, day, sigma, ret63)
            if signal_start[0] is None:
                if not ready:
                    records.append({'date': day, 'target_gross': 0., 'selected_assets': 0,
                                    'valid_assets': 0, 'signal': {}, 'history_ready': False})
                    return pd.Series(False, index=prices.columns), pd.Series(0., index=prices.columns)
                signal_start[0] = day
            require(ready, 'complete formation history lost after first ready date')
        history = returns.loc[:day, prices.columns].tail(63)
        require(len(history) == 63 and history.notna().all().all(), 'correlation window unavailable')
        valid = sigma.loc[day].gt(0) & ret63.loc[day].notna()
        signal = ret63.loc[day]
        if formula == 'breadth_gate':
            breadth = int(signal.gt(0).sum())
            chosen = valid & (True if role == 'simple' else breadth < 4 if role == 'reverse' else breadth >= 4)
        else:
            signal = history.corr().abs().where(~np.eye(len(prices.columns), dtype=bool)).mean(axis=1)
            chosen = valid & (signal.gt(signal.loc[valid].median()) if role == 'reverse' else
                              signal.lt(signal.loc[valid].median()))
        score = 1/sigma.loc[day]
        weight = weighted_target(view, day, chosen, score.loc[chosen])
        if role == 'cash':
            weight *= 0
        elif role == 'no_trend':
            neutral = weighted_target(view, day, valid, score.loc[valid])
            weight = live_risk_cap((neutral*weight.sum()/neutral.sum()).clip(upper=.1875), view, day) if neutral.sum() > 0 else neutral
        records.append({'date': day, 'target_gross': float(weight.sum()), 'selected_assets': int((weight > 0).sum()),
                        'valid_assets': int(valid.sum()), 'signal': signal.to_dict(), 'history_ready': True})
        return valid, weight
    result = allocation_policy(values, arm=arm, model=model, policy_config_sha256=policy_config_sha256,
        source_gate_sha256=source_gate_sha256, target_rule=target_rule, trace=True)
    receipt = result.receipts[arm].copy()
    receipt['signal_clock'] = 'T close to next raw open'
    receipt['optional_assets_reason'] = 'All seven macro ETF carriers are optional; the rule selects a conditional subset or a whole-pool regime.'
    require(not cash_until_complete_history or signal_start[0] is not None,
            'no complete formation history in account window')
    return replace(result, receipts={arm: receipt},
        implementation={'version': 2, 'signal_start': str((signal_start[0] if cash_until_complete_history
                                                          else values['sessions'][0]).date()),
                        'required_instruments': [], 'participation': {}},
        details={arm: {'decision_mode': 'declared_target_policy', 'formation_trace': pd.DataFrame(records)}})


def low_correlation_cash_until_ready(values, *, arm, policy_config_sha256, source_gate_sha256):
    """Original low-correlation rule and 20-session phase after complete seven-leg history."""
    return cross_asset_gate(values, arm=arm, model='low_correlation',
                            policy_config_sha256=policy_config_sha256,
                            source_gate_sha256=source_gate_sha256,
                            cash_until_complete_history=True)


def relief_downside_cash_until_ready(values, *, arm, policy_config_sha256, source_gate_sha256):
    """Original downside-relief rule and phase after all lagged windows mature."""
    return relative_path(values, arm=arm, model='relief_downside',
                         policy_config_sha256=policy_config_sha256,
                         source_gate_sha256=source_gate_sha256,
                         cash_until_complete_history=True)


def session_quotes(values, fields):
    """Admitted raw quote panels on the price panel's dates and columns (the bridge's filter and pivot)."""
    quotes = values['quotes']
    quotes = quotes[quotes.source_admitted & quotes.ts_code.isin(values['assets'])].copy()
    quotes['trade_date'] = pd.to_datetime(quotes.trade_date)
    symbols = list(values['prices'].columns)
    return {field: quotes.pivot(index='trade_date', columns='ts_code', values=field)[symbols].sort_index()
            for field in fields}


def session_selection(values, *, arm, model, rule, policy_config_sha256, source_gate_sha256):
    """Round 61 lifecycle: every 20th session a named rule selects a conditional subset of the carriers.

    ``rule(day, valid, history, score)`` returns (valid, selected, reverse, simple, signal, score) from
    T-close data. Allocation is inverse volatility (or the rule's score) through the shared
    weighted_target and live_risk_cap. Controls: reverse/simple subsets, cash, and the gross-matched
    no_trend allocation over all valid carriers. Holdings are whole-account; T close to next raw open.
    """
    from dataclasses import replace
    from quant_research_signals.model import require
    from quant_research_signals.trend import allocation_policy, weighted_target, live_risk_cap
    require(arm in ('trend', 'no_trend', 'cash', 'reverse', 'simple'), 'unknown session selection arm')
    returns, sigma = values['returns'], values['sigma']
    symbols = list(values['prices'].columns)
    records = []

    def allocate(view, day, chosen, score):
        require(score.loc[chosen].notna().all() and score.loc[chosen].gt(0).all(), 'allocation unavailable')
        return weighted_target(view, day, chosen, score.loc[chosen])

    def target_rule(view, day, role, formula):
        history = returns.loc[:day, symbols].tail(63)
        require(len(history) == 63 and history.notna().all().all(), 'full return history unavailable')
        valid, selected, reverse, simple, signal, score = rule(day, sigma.loc[day].gt(0), history, 1 / sigma.loc[day])
        chosen = reverse if role == 'reverse' else simple if role == 'simple' else selected
        weight = allocate(view, day, chosen, score)
        if role == 'cash':
            weight *= 0
        elif role == 'no_trend':
            neutral = allocate(view, day, valid, score)
            weight = (live_risk_cap((neutral * weight.sum() / neutral.sum()).clip(upper=.1875), view, day)
                      if neutral.sum() > 0 else neutral)
        records.append({'date': day, 'target_gross': float(weight.sum()), 'selected_assets': int((weight > 0).sum()),
                        'valid_assets': int(valid.sum()), 'signal': signal.to_dict(), 'weights': weight.to_dict()})
        return valid, weight
    result = allocation_policy(values, arm=arm, model=model, policy_config_sha256=policy_config_sha256,
        source_gate_sha256=source_gate_sha256, target_rule=target_rule, trace=True)
    receipt = result.receipts[arm].copy()
    receipt['signal_clock'] = 'T close to next raw open'
    receipt['optional_assets_reason'] = ('All seven carriers are conditional choices; no single asset or mandatory '
                                         'fixed leg is required by these hypotheses.')
    return replace(result, receipts={arm: receipt},
        implementation={'version': 2, 'signal_start': str(values['sessions'][0].date()),
                        'required_instruments': [], 'participation': {}},
        details={arm: {'decision_mode': 'declared_target_policy', 'formation_trace': pd.DataFrame(records)}})


def coloss_budget(values, *, arm, policy_config_sha256, source_gate_sha256):
    """Below-median mean absolute correlation; inverse volatility divided by joint downside frequency."""
    from quant_research_signals.trend import session_selection
    width = len(values['prices'].columns)

    def rule(day, valid, history, score):
        corr = history.corr().abs().where(~np.eye(width, dtype=bool)).mean(axis=1)
        selected = valid & corr.lt(corr.loc[valid].median())
        negative = history.lt(0).astype(float)
        joint = negative.T.dot(negative) / len(history)
        signal = joint.where(~np.eye(len(joint), dtype=bool)).mean(axis=1)
        return valid, selected, valid & corr.gt(corr.loc[valid].median()), selected, signal, score / (1 + signal)
    return session_selection(values, arm=arm, model='coloss_budget', rule=rule,
                             policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def path_jackknife(values, *, arm, policy_config_sha256, source_gate_sha256):
    """63-session path efficiency without the largest single gain, above the valid median."""
    from quant_research_signals.trend import session_selection
    returns = values['returns']
    largest_gain = returns.rolling(63, min_periods=63).max().clip(lower=0)
    denominator = returns.abs().rolling(63, min_periods=63).sum() - largest_gain
    jackknife = (returns.rolling(63, min_periods=63).sum() - largest_gain) / denominator.where(denominator > 0)

    def rule(day, valid, history, score):
        value = jackknife.loc[day]
        valid = valid & value.notna()
        signal = value - value.loc[valid].median()
        return valid, valid & signal.gt(0), valid & signal.lt(0), valid & signal.gt(0), signal, score
    return session_selection(values, arm=arm, model='path_jackknife', rule=rule,
                             policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def liquidity_recovery(values, *, arm, policy_config_sha256, source_gate_sha256):
    """Recent21 mean |return|/amount below the prior nonoverlapping 63; simple control uses |return| only."""
    from quant_research_signals.trend import session_quotes, session_selection
    returns = values['returns']
    illiquidity = returns.abs() / session_quotes(values, ('amount_cny',))['amount_cny']
    liquidity = (illiquidity.shift(21).rolling(63, min_periods=63).mean()
                 - illiquidity.rolling(21, min_periods=21).mean())
    relief = (returns.abs().shift(21).rolling(63, min_periods=63).mean()
              - returns.abs().rolling(21, min_periods=21).mean())

    def rule(day, valid, history, score):
        signal = liquidity.loc[day]
        valid = valid & (signal.notna() & relief.loc[day].notna())
        return valid, valid & signal.gt(0), valid & signal.lt(0), valid & relief.loc[day].gt(0), signal, score
    return session_selection(values, arm=arm, model='liquidity_recovery', rule=rule,
                             policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def gap_risk(values, *, arm, policy_config_sha256, source_gate_sha256):
    """Below-median 63-session squared overnight-gap share of squared gap plus intraday log returns."""
    from quant_research_signals.trend import session_quotes, session_selection
    prices = values['prices']
    raw = session_quotes(values, ('open', 'close'))
    adjusted_open = raw['open'] * prices / raw['close']
    gap = np.log(adjusted_open / prices.shift(1))
    intraday = np.log(raw['close'] / raw['open'])
    gap_sum = gap.pow(2).rolling(63, min_periods=63).sum()
    intraday_sum = intraday.pow(2).rolling(63, min_periods=63).sum()
    share = gap_sum / (gap_sum + intraday_sum).where(gap_sum + intraday_sum > 0)

    def rule(day, valid, history, score):
        value = share.loc[day]
        valid = valid & value.notna()
        signal = value - value.loc[valid].median()
        return valid, valid & signal.lt(0), valid & signal.gt(0), valid, signal, score
    return session_selection(values, arm=arm, model='gap_risk', rule=rule,
                             policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)


def close_vwap(values, *, arm, policy_config_sha256, source_gate_sha256):
    """Positive 63-session mean log(raw close / (amount / volume)); full-day inputs known after close."""
    from quant_research_signals.trend import session_quotes, session_selection
    raw = session_quotes(values, ('close', 'amount_cny', 'volume_shares'))
    acceptance = np.log(raw['close'] / (raw['amount_cny'] / raw['volume_shares'])).rolling(63, min_periods=63).mean()

    def rule(day, valid, history, score):
        signal = acceptance.loc[day]
        valid = valid & signal.notna()
        return valid, valid & signal.gt(0), valid & signal.lt(0), valid, signal, score
    return session_selection(values, arm=arm, model='close_vwap', rule=rule,
                             policy_config_sha256=policy_config_sha256, source_gate_sha256=source_gate_sha256)

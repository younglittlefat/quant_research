"""Five frozen macro ETF signal hypotheses and their direct controls.

This module only forms close-observed targets. Account execution and provenance
belong to the caller. Missing quotes remain missing through every lookback.
"""

import numpy as np
import pandas as pd

from quant_research_signals.model import Calculation, require
from quant_research_signals.trend import weighted_target


SYMBOLS = (
    '510300.SH', '159920.SZ', '513520.SH', '518880.SH',
    '159980.SZ', '159981.SZ', '159985.SZ',
)
CN, GOLD = '510300.SH', '518880.SH'


def _inputs(values, *, symbols=SYMBOLS):
    sessions = pd.DatetimeIndex(values['sessions'])
    decisions = pd.DatetimeIndex(values['decision_dates'])
    prices = values['prices']
    amount = values['amount']
    observed = values['observed']
    require(list(prices.columns) == list(symbols), 'declared trend symbol order differs from frozen universe')
    require(prices.index.is_unique and prices.index.is_monotonic_increasing,
            'price observations must be unique and ordered')
    require(prices.index.equals(amount.index) and prices.columns.equals(amount.columns),
            'amount panel does not align with prices')
    require(prices.index.equals(observed.index) and prices.columns.equals(observed.columns),
            'observation mask does not align with prices')
    require(sessions.is_unique and sessions.is_monotonic_increasing and len(sessions) > 1,
            'invalid cohort sessions')
    require(sessions.isin(prices.index).all(), 'cohort session absent from source observations')
    step = values.get('formation_step', 20)
    require(step in (1, 3, 5, 20), 'unsupported formation step')
    require(decisions.equals(sessions[:-1:step]), f'formation dates differ from cohort {step}-session phase')
    require(not observed.isna().any().any(), 'observation mask contains unknown values')
    shown = prices.where(observed.astype(bool))
    shown = shown.where(shown.gt(0))
    returns = shown.pct_change(fill_method=None)
    sigma = returns.rolling(63, min_periods=63).std() * np.sqrt(252)
    features = dict(values)
    features.update(sessions=sessions, decision_dates=decisions, prices=shown,
                    returns=returns, sigma=sigma, amount=amount.where(observed.astype(bool)),
                    momentum252=shown / shown.shift(252) - 1)
    return features


def _empty(view):
    return pd.Series(0.0, index=SYMBOLS)


def _valid(view, day):
    return view['prices'].loc[day].gt(0) & view['sigma'].loc[day].gt(0)


def allocate_trend_weights(view, day, selected, score=None):
    """Allocate among selected symbols in the prepared view at a formation date.

    Pass a symbol-indexed boolean Series. Omit score for inverse annualized
    63-session volatility. Custom scores must be finite and positive on
    selected symbols. The allocation clips normalized weights at 0.25,
    scales them by 0.75 and applies the 4.5% annualized portfolio volatility cap.
    """
    eligible = selected.index[selected]
    if score is None:
        score = 1 / view['sigma'].loc[day, eligible]
    require(np.isfinite(score.loc[eligible]).all() and score.loc[eligible].gt(0).all(),
            'invalid positive allocation score')
    return weighted_target(view, day, selected, score.loc[eligible])


def calculate_trend_targets(values, rule, *, role, policy_config_sha256, source_gate_sha256,
                            required_instruments=(), max_leg_weight=.1875, symbols=SYMBOLS):
    """Form a role's targets and receipt on the cohort's 20-session clock.

    Pass date-indexed prices, amount and observed panels in declared symbol
    order, plus sessions and decision_dates. The pure callback
    rule(view, day) returns a full symbol-indexed target Series and its facts.
    The calculation carries targets between formation dates and retains the
    actual decision index, trace and implementation declaration.
    """
    require(0 < max_leg_weight <= 1., 'invalid declared leg limit for cash account')
    view = _inputs(values, symbols=symbols)
    sessions, decisions = view['sessions'], view['decision_dates']
    weights = pd.DataFrame(np.nan, index=sessions, columns=symbols)
    records = []
    for day in decisions:
        target, facts = rule(view, day)
        require(target.index.equals(pd.Index(symbols)), 'target does not cover the frozen pool')
        require(np.isfinite(target).all() and target.ge(0).all() and target.le(max_leg_weight + 1e-12).all(),
                'target has invalid or oversized leg')
        require(target.sum() <= 1 + 1e-12, 'target gross exceeds capital')
        weights.loc[day] = target
        records.append({'formation_date': day, 'target_gross': float(target.sum()), **facts})
    receipt = pd.DataFrame({
        'formation_date': sessions,
        'decision_mode': 'declared_target_policy',
        'policy_config_sha256': policy_config_sha256,
        'source_gate_sha256': source_gate_sha256,
        'signal_clock': 'T close 23:59 Asia/Shanghai; next raw open',
    })
    implementation = {'version': 2, 'signal_start': str(decisions[0].date()),
                      'required_instruments': list(required_instruments),
                      'participation': {code: 'holding' for code in required_instruments}}
    return Calculation({role: weights.ffill().fillna(0.0)}, decisions, {role: receipt},
                       implementation, {'universe': list(symbols), 'role': role},
                       {role: {'decision_mode': 'declared_target_policy',
                               'formation_trace': pd.DataFrame(records)}})


def calculate_prepared_trend_targets(values, prepare_state, policy, *, symbols, role,
                                     policy_config_sha256, source_gate_sha256):
    """Reuse the formation clock with a state built from the admitted view once."""
    state = None

    def rule(view, day):
        nonlocal state
        if state is None:
            state = prepare_state(view)
        return policy(view, state, day)

    return calculate_trend_targets(values, rule, role=role,
                                   policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256,
                                   max_leg_weight=1., symbols=symbols)


def _amount_magnitude(view, day, *, relative):
    history = view['returns'].loc[:day].tail(63)
    amount = view['amount'].loc[:day].tail(63)
    if relative:
        amount = amount / view['amount'].shift(1).rolling(63, min_periods=63).median().loc[:day].tail(63)
    valid = (_valid(view, day) & history.notna().all() & amount.notna().all()
             & np.isfinite(amount).all())
    numerator = (history * amount).sum()
    denominator = amount.sum()
    signal = numerator / denominator.where(denominator.gt(0))
    valid &= signal.notna()
    return valid & signal.gt(0), valid, signal


def turnover_surprise(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Positive 63-session return weighted by own historical amount surprise."""
    def rule(view, day):
        chosen, valid, signal = _amount_magnitude(view, day, relative=True)
        return allocate_trend_weights(view, day, chosen), {'valid_count': int(valid.sum()),
                                              'selected_count': int(chosen.sum()),
                                              'signal': signal.to_dict()}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend58_reference(values, *, role='reference', policy_config_sha256='', source_gate_sha256=''):
    """Original 63-session amount-weighted magnitude and inverse-vol allocation."""
    def rule(view, day):
        chosen, valid, signal = _amount_magnitude(view, day, relative=False)
        return allocate_trend_weights(view, day, chosen), {'valid_count': int(valid.sum()),
                                              'selected_count': int(chosen.sum()),
                                              'signal': signal.to_dict()}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend58_unweighted(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Remove amount weighting while preserving 63-session direction and allocation."""
    def rule(view, day):
        signal = view['returns'].rolling(63, min_periods=63).mean().loc[day]
        chosen = _valid(view, day) & signal.gt(0)
        return allocate_trend_weights(view, day, chosen), {'selected_count': int(chosen.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend58_reverse(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Original opposite-sign magnitude selection with unchanged risk budget."""
    def rule(view, day):
        _, valid, signal = _amount_magnitude(view, day, relative=False)
        chosen = valid & signal.lt(0)
        return allocate_trend_weights(view, day, chosen), {'selected_count': int(chosen.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend58_no_trend(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Original gross-matched selection-removal control."""
    from quant_research_signals.trend import live_risk_cap
    def rule(view, day):
        chosen, valid, _ = _amount_magnitude(view, day, relative=False)
        parent = allocate_trend_weights(view, day, chosen)
        neutral = allocate_trend_weights(view, day, valid)
        target = (live_risk_cap((neutral * parent.sum() / neutral.sum()).clip(upper=.1875), view, day)
                  if neutral.sum() > 0 else neutral)
        return target, {'parent_gross': float(parent.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _low_selection(view, day, *, downside):
    history = view['returns'].loc[:day, list(SYMBOLS)].tail(63)
    eligible = pd.Series(False, index=SYMBOLS)
    if len(history) != 63:
        return eligible.copy(), eligible, {'history_ready': False, 'eligible_count': 0}
    eligible = _valid(view, day) & history.notna().all()
    ready = int(eligible.sum()) >= 3 if downside else bool(eligible.all())
    if not ready:
        return pd.Series(False, index=SYMBOLS), eligible, {
            'history_ready': False, 'eligible_count': int(eligible.sum())}
    history = history.loc[:, eligible]
    if downside:
        loss = (-history).clip(lower=0)
        matrix = loss.T.dot(loss) / 63
    else:
        matrix = history.corr().abs()
    score = matrix.where(~np.eye(len(history.columns), dtype=bool)).mean(axis=1)
    selected = pd.Series(False, index=SYMBOLS)
    selected.loc[eligible] = score.lt(score.median())
    return selected, eligible, {'history_ready': True, 'eligible_count': int(eligible.sum()),
                                'score': score.to_dict()}


def downside_coloss_severity(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Select below-median severity of joint daily losses, without a trend gate."""
    def rule(view, day):
        chosen, _, facts = _low_selection(view, day, downside=True)
        return allocate_trend_weights(view, day, chosen), facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def low_correlation_reference(values, *, role='reference', policy_config_sha256='', source_gate_sha256=''):
    """Original below-median absolute 63-session correlation selector."""
    def rule(view, day):
        chosen, _, facts = _low_selection(view, day, downside=False)
        return allocate_trend_weights(view, day, chosen), facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def low_correlation_no_selection(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        _, valid, facts = _low_selection(view, day, downside=True)
        if not facts['history_ready']:
            valid[:] = False
        return allocate_trend_weights(view, day, valid), facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _gold_response(view, day):
    history = view['returns'].loc[:day, [CN, GOLD]].tail(63)
    cn20 = view['prices'][CN].loc[:day].tail(21)
    ready = (len(history) == 63 and history.notna().all().all() and
             len(cn20) == 21 and cn20.notna().all() and
             view['prices'].loc[day, GOLD] > 0)
    if not ready:
        return False, False, {'history_ready': False}
    down = history[CN].lt(0)
    if int(down.sum()) < 10 or int((~down).sum()) < 10:
        return False, False, {'history_ready': False}
    response = float(history.loc[down, GOLD].mean() - history.loc[~down, GOLD].mean())
    falling = bool(cn20.iloc[-1] / cn20.iloc[0] - 1 < 0)
    return response > 0 and falling, response <= 0 and falling, {
        'history_ready': True, 'response': response, 'cn_20_falling': falling,
        'cn_down_observations': int(down.sum()),
    }


def _gold_target(on):
    target = pd.Series(0.0, index=SYMBOLS)
    if on:
        target[GOLD] = .1875
    return target


def equity_gold_response(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        on, _, facts = _gold_response(view, day)
        return _gold_target(on), facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def equity_gold_fixed(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        _, _, facts = _gold_response(view, day)
        return _gold_target(facts['history_ready']), facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256, required_instruments=(GOLD,))


def equity_gold_reverse(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        _, on, facts = _gold_response(view, day)
        return _gold_target(on), facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _sell_pressure(view, day):
    median = view['amount'].shift(1).rolling(63, min_periods=63).median()
    prior = view['prices'].index[view['prices'].index <= day][-20:]
    if len(prior) != 20:
        return False, {'history_ready': False}
    readings = []
    for date in prior:
        usable = (view['prices'].loc[date].gt(0) & view['returns'].loc[date].notna() &
                  view['amount'].loc[date].gt(0) & median.loc[date].gt(0))
        if not usable.any():
            return False, {'history_ready': False}
        stress = usable & view['returns'].loc[date].lt(0) & view['amount'].loc[date].gt(median.loc[date])
        readings.append(float(stress.sum() / usable.sum()))
    breadth = float(np.mean(readings))
    return breadth > .5, {'history_ready': True, 'sell_pressure_breadth20': breadth}


def _equal_target(view, day, gross):
    target = _empty(view)
    available = view['prices'].loc[day].gt(0)
    target.loc[available] = gross / 7
    return target


def _equal_total_target(view, day, gross):
    target = _empty(view)
    available = view['prices'].loc[day].gt(0)
    if available.any():
        target.loc[available] = gross / int(available.sum())
    return target


def synchronous_sell_pressure(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        stressed, facts = _sell_pressure(view, day)
        if not facts['history_ready']:
            return _empty(view), facts
        target = (_gold_target(view['prices'].loc[day, GOLD] > 0) if stressed
                  else _equal_target(view, day, .75))
        return target, {**facts, 'stress_state': stressed}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def sell_pressure_equal(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        stressed, facts = _sell_pressure(view, day)
        return (_equal_target(view, day, .75) if facts['history_ready'] else _empty(view)), {
            **facts, 'stress_state': stressed}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def sell_pressure_equal_gross(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        stressed, facts = _sell_pressure(view, day)
        if not facts['history_ready']:
            return _empty(view), facts
        if stressed:
            gross = .1875 if view['prices'].loc[day, GOLD] > 0 else 0.0
            target = _equal_total_target(view, day, gross)
        else:
            target = _equal_target(view, day, .75)
        return target, {**facts, 'stress_state': stressed}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _t43_selection(view, day):
    return _valid(view, day) & view['momentum252'].loc[day].gt(0)


def t43_reference(values, *, role='reference', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        chosen = _t43_selection(view, day)
        return allocate_trend_weights(view, day, chosen), {'selected_count': int(chosen.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def t43_no_trend(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Original T43 mechanism-removal control: valid 63-session risk legs."""
    def rule(view, day):
        valid = _valid(view, day) & view['momentum252'].loc[day].notna()
        return allocate_trend_weights(view, day, valid), {'selected_count': int(valid.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _tail_weights(view, day):
    chosen = _t43_selection(view, day)
    eligible = chosen.index[chosen]
    if not len(eligible):
        return _empty(view), chosen, {}
    history = view['returns'].loc[:day, eligible].tail(63)
    tail = -history.apply(lambda column: column.nsmallest(7).mean())
    chosen.loc[eligible] &= tail.gt(0)
    eligible = chosen.index[chosen]
    if not len(eligible):
        return _empty(view), chosen, tail.to_dict()
    score = 1 / view['sigma'].loc[day, eligible] / tail
    return allocate_trend_weights(view, day, chosen, score), chosen, tail.to_dict()


def tail_es_redistribution(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        target, chosen, tail = _tail_weights(view, day)
        return target, {'selected_count': int(chosen.sum()), 'tail_loss': tail}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def tail_es_equal_gross(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        candidate, chosen, tail = _tail_weights(view, day)
        target = _empty(view)
        if chosen.any():
            target.loc[chosen] = candidate.sum() / chosen.sum()
        return target, {'selected_count': int(chosen.sum()), 'candidate_gross': float(candidate.sum()),
                        'tail_loss': tail}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _source_panels(view, *names):
    panels = []
    for name in names:
        panel = view.get(name)
        require(isinstance(panel, pd.DataFrame) and panel.index.equals(view['prices'].index)
                and panel.columns.equals(view['prices'].columns),
                f'{name} source panel does not align with adjusted prices')
        panels.append(panel.where(view['observed'].astype(bool)))
    return panels


def _budget_limited(view, day, reference, gross):
    from quant_research_signals.trend import live_risk_cap
    if gross <= 0 or reference.sum() <= 0:
        return _empty(view)
    target = (reference * (gross / reference.sum())).clip(upper=.1875)
    return live_risk_cap(target, view, day)


def _budget_trace(candidate, target):
    requested, realized = float(candidate.sum()), float(target.sum())
    return {'requested_candidate_gross': requested, 'realized_target_gross': realized,
            'gross_residual': requested - realized}


def _first_trade_q(view, day):
    raw, opened = _source_panels(view, 'raw_close', 'observed_open')
    prices = view['prices'].loc[:day].tail(64)
    empty = pd.Series(False, index=SYMBOLS)
    if len(prices) != 64:
        return empty, empty, {'history_ready': False}
    raw, opened = raw.loc[prices.index], opened.loc[prices.index]
    valid = (np.isfinite(prices).all().all() and prices.gt(0).all().all()
             and np.isfinite(raw.iloc[1:]).all().all() and raw.iloc[1:].gt(0).all().all()
             and np.isfinite(opened.iloc[1:]).all().all() and opened.iloc[1:].gt(0).all().all()
             and bool(_valid(view, day).all()))
    if not valid:
        return empty, empty, {'history_ready': False}
    current = prices.iloc[1:]
    previous = prices.shift(1).iloc[1:]
    gap = np.log((opened.iloc[1:] * current / raw.iloc[1:]) / previous)
    intraday = np.log(raw.iloc[1:] / opened.iloc[1:])
    denominator = gap.pow(2).sum() + intraday.pow(2).sum()
    if (not np.isfinite(gap).all().all() or not np.isfinite(intraday).all().all()
            or not np.isfinite(denominator).all() or not denominator.gt(0).all()):
        return empty, empty, {'history_ready': False}
    q = gap.pow(2).sum() / denominator
    high = q.gt(q.median())
    direction = gap.sum().gt(0)
    return high & direction, high, {'history_ready': True, 'q': q.to_dict(),
                                    'gap_sum': gap.sum().to_dict(),
                                    'high_q_count': int(high.sum())}


def first_trade_direction(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """High first-trade jump share with a positive 63-session jump direction."""
    def rule(view, day):
        chosen, _, facts = _first_trade_q(view, day)
        return allocate_trend_weights(view, day, chosen), {**facts, 'selected_count': int(chosen.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def first_trade_high_q(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Remove only the jump direction gate from the same observed-open Q."""
    def rule(view, day):
        _, high, facts = _first_trade_q(view, day)
        return allocate_trend_weights(view, day, high), {**facts, 'selected_count': int(high.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def first_trade_high_q_budgeted(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Equal-weight high-Q legs under the direction candidate's gross budget."""
    def rule(view, day):
        chosen, high, facts = _first_trade_q(view, day)
        candidate = allocate_trend_weights(view, day, chosen)
        target = _budget_limited(view, day, high.astype(float), float(candidate.sum()))
        return target, {**facts, **_budget_trace(candidate, target),
                        'selected_count': int(high.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _close_acceptance(view, day):
    raw, volume = _source_panels(view, 'raw_close', 'volume_shares')
    amount = view['amount']
    history = amount.loc[:day].tail(126)
    empty = pd.Series(False, index=SYMBOLS)
    blank = pd.Series(np.nan, index=SYMBOLS)
    if len(history) != 126:
        return empty, blank, blank, {'history_ready': False, 'eligible_count': 0}
    recent = history.iloc[-63:]
    median = amount.shift(1).rolling(63, min_periods=63).median().loc[recent.index]
    raw, volume = raw.loc[recent.index], volume.loc[recent.index]
    eligible = (_valid(view, day) & np.isfinite(history).all() & np.isfinite(raw).all()
                & np.isfinite(volume).all() & history.gt(0).all() & median.gt(0).all()
                & raw.gt(0).all() & volume.gt(0).all())
    if int(eligible.sum()) < 3:
        return empty, blank, blank, {'history_ready': False,
                                     'eligible_count': int(eligible.sum())}
    usable = eligible.index[eligible]
    vwap = recent[usable] / volume[usable]
    reading = np.log(raw[usable] / vwap)
    surprise = recent[usable] / median[usable]
    weighted, simple = blank.copy(), blank.copy()
    weighted.loc[usable] = (reading * surprise).sum() / surprise.sum()
    simple.loc[usable] = reading.mean()
    eligible.loc[usable] &= (np.isfinite(reading).all() & np.isfinite(surprise).all()
                             & surprise.sum().gt(0) & np.isfinite(weighted.loc[usable])
                             & np.isfinite(simple.loc[usable]))
    if int(eligible.sum()) < 3:
        return empty, weighted, simple, {'history_ready': False,
                                         'eligible_count': int(eligible.sum())}
    return eligible, weighted, simple, {'history_ready': True,
                                        'eligible_count': int(eligible.sum())}


def surprise_close_acceptance(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Prior-median amount surprise weights raw-close versus full-day A/V."""
    def rule(view, day):
        eligible, weighted, _, facts = _close_acceptance(view, day)
        chosen = eligible & weighted.gt(0)
        return allocate_trend_weights(view, day, chosen), {**facts, 'selected_count': int(chosen.sum()),
                                              'weighted_acceptance': weighted.to_dict()}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def close_acceptance_simple(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Simple mean C/V signal on the candidate's identical 126-day ready set."""
    def rule(view, day):
        eligible, _, simple, facts = _close_acceptance(view, day)
        chosen = eligible & simple.gt(0)
        return allocate_trend_weights(view, day, chosen), {**facts, 'selected_count': int(chosen.sum()),
                                              'simple_acceptance': simple.to_dict()}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _soft_coloss(view, day):
    chosen = _t43_selection(view, day)
    eligible = chosen.index[chosen]
    facts = {'eligible_count': len(eligible), 'history_ready': bool(len(eligible))}
    if len(eligible) < 2:
        return allocate_trend_weights(view, day, chosen), chosen, {**facts, 'fallback': 'fewer_than_two'}
    history = view['returns'].loc[:day, eligible].tail(63)
    loss = (-history).clip(lower=0)
    matrix = loss.T.dot(loss) / 63
    severity = (matrix.sum(axis=1) - pd.Series(np.diag(matrix), index=eligible)) / (len(eligible) - 1)
    positive = severity[severity.gt(0)]
    if positive.empty:
        return allocate_trend_weights(view, day, chosen), chosen, {**facts, 'fallback': 'zero_severity',
                                                       'severity': severity.to_dict()}
    median = float(positive.median())
    score = (1 / view['sigma'].loc[day, eligible]) / (1 + severity / median)
    return allocate_trend_weights(view, day, chosen, score), chosen, {**facts, 'severity': severity.to_dict(),
                                                        'positive_median': median}


def coloss_soft_budget(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Downweight joint-loss severity only among T43 positive-252 legs."""
    def rule(view, day):
        target, _, facts = _soft_coloss(view, day)
        return target, facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def coloss_t43_budgeted(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Original T43 composition under the soft-budget candidate's gross budget."""
    def rule(view, day):
        candidate, chosen, facts = _soft_coloss(view, day)
        parent = allocate_trend_weights(view, day, chosen)
        target = _budget_limited(view, day, parent, float(candidate.sum()))
        return target, {**facts, **_budget_trace(candidate, target)}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _portfolio_tail(view, day):
    from quant_research_signals.trend import live_risk_cap
    chosen = _t43_selection(view, day)
    parent = allocate_trend_weights(view, day, chosen)
    eligible = parent.index[parent.gt(0)]
    if len(eligible) < 2:
        return parent, parent, {'eligible_count': len(eligible), 'tail_dates': []}
    history = view['returns'].loc[:day, eligible].tail(63)
    portfolio = history.mul(parent.loc[eligible], axis=1).sum(axis=1)
    worst = portfolio.sort_values(kind='stable').index[:7]
    contribution = parent.loc[eligible] * (-history.loc[worst].mean()).clip(lower=0)
    budget = float(contribution.sum() / len(eligible))
    target = parent.copy()
    for symbol in eligible:
        if contribution[symbol] > 0:
            target[symbol] *= min(1., budget / contribution[symbol])
    target = live_risk_cap(target, view, day)
    return target, parent, {'eligible_count': len(eligible),
                            'tail_dates': [str(tail_day.date()) for tail_day in worst],
                            'tail_contribution': contribution.to_dict(), 'per_leg_budget': budget}


def portfolio_tail_budget(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Reduce T43 weights by their contribution on fixed-weight portfolio tail days."""
    def rule(view, day):
        target, _, facts = _portfolio_tail(view, day)
        return target, facts
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def portfolio_tail_t43_budgeted(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Original T43 mix under the portfolio-tail candidate's gross budget."""
    def rule(view, day):
        candidate, parent, facts = _portfolio_tail(view, day)
        target = _budget_limited(view, day, parent, float(candidate.sum()))
        return target, {**facts, **_budget_trace(candidate, target)}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _leadership(view, day):
    history = view['returns'].loc[:day, list(SYMBOLS)].tail(63)
    empty = pd.Series(False, index=SYMBOLS)
    blank = pd.Series(np.nan, index=SYMBOLS)
    if len(history) != 63 or not history.notna().all().all() or not bool(_valid(view, day).all()):
        return empty, blank, blank, {'history_ready': False}
    daily_median = history.median(axis=1)
    frequency = history.gt(daily_median, axis=0).mean()
    momentum = view['prices'].loc[day] / view['prices'].shift(63).loc[day] - 1
    if not np.isfinite(momentum).all():
        return empty, frequency, momentum, {'history_ready': False}
    return pd.Series(True, index=SYMBOLS), frequency, momentum, {
        'history_ready': True, 'frequency': frequency.to_dict(), 'momentum63': momentum.to_dict()}


def daily_leadership(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Require a majority of daily cross-sectional wins and positive 63-day return."""
    def rule(view, day):
        ready, frequency, momentum, facts = _leadership(view, day)
        chosen = ready & frequency.gt(.5) & momentum.gt(0)
        return allocate_trend_weights(view, day, chosen), {**facts, 'selected_count': int(chosen.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def cumulative_strength_same_ready(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Old cumulative relative-strength rule with the new all-seven cash gate."""
    def rule(view, day):
        ready, _, momentum, facts = _leadership(view, day)
        chosen = ready & momentum.gt(momentum.median()) if ready.all() else ready
        return allocate_trend_weights(view, day, chosen), {**facts, 'selected_count': int(chosen.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def positive_momentum_budgeted(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Equal-weight positive 63-day legs under the daily-leadership gross budget."""
    def rule(view, day):
        ready, frequency, momentum, facts = _leadership(view, day)
        chosen = ready & frequency.gt(.5) & momentum.gt(0)
        candidate = allocate_trend_weights(view, day, chosen)
        positive = ready & momentum.gt(0)
        target = _budget_limited(view, day, positive.astype(float), float(candidate.sum()))
        return target, {**facts, **_budget_trace(candidate, target),
                        'selected_count': int(positive.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def cash_reference(values, *, role='cash', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _empty(view), {}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def passive_seven(values, *, role='passive', policy_config_sha256='', source_gate_sha256=''):
    """One seventh per observed listed ETF; missing slots stay in cash."""
    def rule(view, day):
        target = _equal_target(view, day, 1.0)
        return target, {'available_count': int((target > 0).sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


# Round 65 proposals are pure formation policies. Their declarations and roles are
# admitted by the caller; none of these functions reads accounts or research results.


def trend58_parent(view, day):
    """Return TREND58 weights, selected mask, valid mask and weighted returns.

    The magnitude is the 63-session amount-weighted return at day.
    """
    chosen, valid, magnitude = _amount_magnitude(view, day, relative=False)
    return allocate_trend_weights(view, day, chosen), chosen, valid, magnitude


# Keep historical import names as functions so frozen source verification
# can bind each loaded function to its own declared name.
def _allocate(view, day, selected, score=None):
    return allocate_trend_weights(view, day, selected, score)


def _calculate(values, rule, *, role, policy_config_sha256, source_gate_sha256,
               required_instruments=(), max_leg_weight=.1875, symbols=SYMBOLS):
    return calculate_trend_targets(
        values, rule, role=role, policy_config_sha256=policy_config_sha256,
        source_gate_sha256=source_gate_sha256, required_instruments=required_instruments,
        max_leg_weight=max_leg_weight, symbols=symbols,
    )


def _trend58_parent(view, day):
    return trend58_parent(view, day)


def _risk_feasible_step(view, day, parent, direction, upper):
    """Largest feasible scalar under the existing 63-session covariance cap."""
    from quant_research_signals.operators import covariance_sigma

    if upper <= 0 or not direction.ne(0).any():
        return 0.0
    active = parent.index[parent.ne(0) | direction.ne(0)]
    history = view['returns'].loc[:day, active].tail(63)
    require(len(history) == 63 and history.notna().all().all(), 'risk history incomplete')
    covariance = history.cov().to_numpy() * 252
    p, q = parent.loc[active].to_numpy(), direction.loc[active].to_numpy()
    a = float(q @ covariance @ q)
    b = float(p @ covariance @ q)
    c = float(p @ covariance @ p - .045 ** 2)
    tolerance = 1e-12
    require(np.isfinite([a, b, c]).all() and a >= -tolerance and c <= tolerance,
            'parent risk or covariance differs from frozen cap')
    a, c = max(0.0, a), min(0.0, c)
    boundary = lambda step: a * step * step + 2 * b * step + c
    if boundary(upper) <= tolerance:
        step = float(upper)
    elif a > 1e-14:
        discriminant = max(0.0, b * b - a * c)
        root = (-c / (np.sqrt(discriminant) + b) if b > 0
                else (-b + np.sqrt(discriminant)) / a)
        step = float(min(upper, max(0.0, root)))
    elif b > 0:
        step = float(min(upper, max(0.0, -c / (2 * b))))
    else:
        raise ValueError('risk step has no feasible numerical boundary')
    result = p + step * q
    require(covariance_sigma(result, covariance) <= .045 + 1e-10,
            'risk step exceeds frozen cap')
    return step


def _close_overlay(view, day, *, surprise_weighted):
    parent, _, valid, magnitude = trend58_parent(view, day)
    eligible, weighted, simple, facts = _close_acceptance(view, day)
    acceptance = weighted if surprise_weighted else simple
    momentum = view['prices'].loc[day] / view['prices'].shift(63).loc[day] - 1
    added = (valid & magnitude.le(0) & eligible & acceptance.gt(0)
             & np.isfinite(momentum) & momentum.gt(0))
    q = _empty(view)
    if added.any():
        inverse = 1 / view['sigma'].loc[day, added]
        q.loc[added] = inverse / inverse.sum()
        upper = min(max(0.0, .75 - float(parent.sum())),
                    float((.1875 / q.loc[added]).min()))
        increment = _risk_feasible_step(view, day, parent, q, upper)
    else:
        increment = 0.0
    target = parent + increment * q
    return target, {**facts, 'parent_gross': float(parent.sum()),
                    'added_count': int(added.sum()), 'risk_feasible_increment': increment,
                    'candidate_gross': float(target.sum())}


def trend58_close_overlay(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    """Add positive close-acceptance legs using only T58's unused risk room."""
    def rule(view, day):
        return _close_overlay(view, day, surprise_weighted=True)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend58_close_overlay_simple(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Same additive sleeve with simple, rather than amount-surprise, acceptance."""
    def rule(view, day):
        return _close_overlay(view, day, surprise_weighted=False)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _capped_waterfill(score, gross):
    """Unique capped proportional target at a feasible fixed gross."""
    require(np.isfinite(score).all() and score.gt(0).all() and gross >= 0,
            'invalid waterfill score or gross')
    capacity = len(score) * .1875
    require(gross <= capacity + 1e-12, 'waterfill gross exceeds selected capacity')
    result = pd.Series(0.0, index=score.index)
    if gross <= 0 or not len(score):
        return result
    if abs(gross - capacity) <= 1e-12:
        result.loc[:] = .1875
        return result
    remaining, open_legs = float(gross), score.index
    for _ in range(len(score)):
        proportional = remaining * score.loc[open_legs] / score.loc[open_legs].sum()
        capped = proportional.ge(.1875)
        if not capped.any():
            result.loc[open_legs] = proportional
            break
        result.loc[open_legs[capped]] = .1875
        remaining -= .1875 * int(capped.sum())
        open_legs = open_legs[~capped]
        if not len(open_legs):
            break
    require(abs(float(result.sum()) - gross) <= 1e-10,
            'waterfill residual differs from fixed gross')
    return result


def _strength_tilt(view, day, *, factor):
    parent, chosen, _, magnitude = trend58_parent(view, day)
    eligible = chosen.index[chosen]
    if not len(eligible):
        return parent, {'selected_count': 0, 'parent_gross': 0.0, 'interpolation': 0.0}
    rank = magnitude.loc[eligible].rank(method='average', ascending=True) / len(eligible)
    inverse = 1 / view['sigma'].loc[day, eligible]
    score = inverse * factor(rank)
    require(np.isfinite(score).all() and score.gt(0).all(), 'invalid strength factor')
    z = _empty(view)
    z.loc[eligible] = _capped_waterfill(score, float(parent.sum()))
    interpolation = _risk_feasible_step(view, day, parent, z - parent, 1.0)
    target = parent + interpolation * (z - parent)
    return target, {'selected_count': len(eligible), 'parent_gross': float(parent.sum()),
                    'interpolation': interpolation, 'rank': rank.to_dict(),
                    'rank_distinct': int(rank.nunique()),
                    'realized_target_gross': float(target.sum())}


def trend58_strength_tilt(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _strength_tilt(view, day, factor=lambda rank: 1 + rank)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend58_strength_neutral(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _strength_tilt(view, day, factor=lambda rank: pd.Series(1., index=rank.index))
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend58_strength_reverse(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _strength_tilt(view, day, factor=lambda rank: 2 - rank)
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _age_allocation(values, *, reverse, role, policy_config_sha256, source_gate_sha256):
    age = pd.Series(0, index=SYMBOLS, dtype=int)
    def rule(view, day):
        nonlocal age
        _, chosen, _, _ = trend58_parent(view, day)
        age = age.where(chosen, 0) + chosen.astype(int)
        eligible = chosen.index[chosen]
        if reverse:
            score = (1 / (1 + age.loc[eligible])) / view['sigma'].loc[day, eligible]
        else:
            score = (age.loc[eligible] / (1 + age.loc[eligible])) / view['sigma'].loc[day, eligible]
        target = allocate_trend_weights(view, day, chosen, score)
        return target, {'selected_count': len(eligible), 'age': age.to_dict()}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend58_age_persistence(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    return _age_allocation(values, reverse=False, role=role,
                           policy_config_sha256=policy_config_sha256,
                           source_gate_sha256=source_gate_sha256)


def trend58_age_reverse(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    return _age_allocation(values, reverse=True, role=role,
                           policy_config_sha256=policy_config_sha256,
                           source_gate_sha256=source_gate_sha256)


def _class_target(view, day):
    from quant_research_signals.trend import live_risk_cap
    _, chosen, _, _ = trend58_parent(view, day)
    target = _empty(view)
    for group in (SYMBOLS[:3], SYMBOLS[3:]):
        eligible = [code for code in group if chosen[code]]
        if eligible:
            inverse = 1 / view['sigma'].loc[day, eligible]
            target.loc[eligible] = (.375 * inverse / inverse.sum()).clip(upper=.1875)
    return live_risk_cap(target, view, day), chosen


def trend58_class_budget(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        target, chosen = _class_target(view, day)
        return target, {'selected_count': int(chosen.sum()),
                        'equity_gross': float(target.loc[list(SYMBOLS[:3])].sum()),
                        'commodity_gross': float(target.loc[list(SYMBOLS[3:])].sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend58_class_budgeted_parent(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        candidate, chosen = _class_target(view, day)
        parent = allocate_trend_weights(view, day, chosen)
        target = _budget_limited(view, day, parent, float(candidate.sum()))
        return target, {**_budget_trace(candidate, target),
                        'selected_count': int(chosen.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def _trend58_coloss_blend(view, day):
    parent, _, _, _ = trend58_parent(view, day)
    coloss_chosen, _, facts = _low_selection(view, day, downside=True)
    coloss = allocate_trend_weights(view, day, coloss_chosen)
    return .5 * parent + .5 * coloss, parent, facts


def trend58_coloss_blend(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        target, parent, facts = _trend58_coloss_blend(view, day)
        return target, {**facts, 'parent_gross': float(parent.sum()),
                        'blended_gross': float(target.sum())}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)


def trend58_coloss_budgeted_parent(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        candidate, parent, facts = _trend58_coloss_blend(view, day)
        target = _budget_limited(view, day, parent, float(candidate.sum()))
        return target, {**facts, **_budget_trace(candidate, target)}
    return calculate_trend_targets(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                                   source_gate_sha256=source_gate_sha256)

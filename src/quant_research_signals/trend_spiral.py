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


def _inputs(values):
    sessions = pd.DatetimeIndex(values['sessions'])
    decisions = pd.DatetimeIndex(values['decision_dates'])
    prices = values['prices']
    amount = values['amount']
    observed = values['observed']
    require(list(prices.columns) == list(SYMBOLS), 'macro seven order differs from frozen universe')
    require(prices.index.is_unique and prices.index.is_monotonic_increasing,
            'price observations must be unique and ordered')
    require(prices.index.equals(amount.index) and prices.columns.equals(amount.columns),
            'amount panel does not align with prices')
    require(prices.index.equals(observed.index) and prices.columns.equals(observed.columns),
            'observation mask does not align with prices')
    require(sessions.is_unique and sessions.is_monotonic_increasing and len(sessions) > 1,
            'invalid cohort sessions')
    require(sessions.isin(prices.index).all(), 'cohort session absent from source observations')
    require(decisions.equals(sessions[:-1:20]), 'formation dates differ from cohort 20-session phase')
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


def _allocate(view, day, selected, score=None):
    eligible = selected.index[selected]
    if score is None:
        score = 1 / view['sigma'].loc[day, eligible]
    require(np.isfinite(score.loc[eligible]).all() and score.loc[eligible].gt(0).all(),
            'invalid positive allocation score')
    return weighted_target(view, day, selected, score.loc[eligible])


def _calculate(values, rule, *, role, policy_config_sha256, source_gate_sha256,
               required_instruments=()):
    view = _inputs(values)
    sessions, decisions = view['sessions'], view['decision_dates']
    weights = pd.DataFrame(np.nan, index=sessions, columns=SYMBOLS)
    records = []
    for day in decisions:
        target, facts = rule(view, day)
        require(target.index.equals(pd.Index(SYMBOLS)), 'target does not cover the frozen pool')
        require(np.isfinite(target).all() and target.ge(0).all() and target.le(.1875 + 1e-12).all(),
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
                       implementation, {'universe': list(SYMBOLS), 'role': role},
                       {role: {'decision_mode': 'declared_target_policy',
                               'formation_trace': pd.DataFrame(records)}})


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
        return _allocate(view, day, chosen), {'valid_count': int(valid.sum()),
                                              'selected_count': int(chosen.sum()),
                                              'signal': signal.to_dict()}
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def trend58_reference(values, *, role='reference', policy_config_sha256='', source_gate_sha256=''):
    """Original 63-session amount-weighted magnitude and inverse-vol allocation."""
    def rule(view, day):
        chosen, valid, signal = _amount_magnitude(view, day, relative=False)
        return _allocate(view, day, chosen), {'valid_count': int(valid.sum()),
                                              'selected_count': int(chosen.sum()),
                                              'signal': signal.to_dict()}
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def trend58_unweighted(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Remove amount weighting while preserving 63-session direction and allocation."""
    def rule(view, day):
        signal = view['returns'].rolling(63, min_periods=63).mean().loc[day]
        chosen = _valid(view, day) & signal.gt(0)
        return _allocate(view, day, chosen), {'selected_count': int(chosen.sum())}
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def trend58_reverse(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Original opposite-sign magnitude selection with unchanged risk budget."""
    def rule(view, day):
        _, valid, signal = _amount_magnitude(view, day, relative=False)
        chosen = valid & signal.lt(0)
        return _allocate(view, day, chosen), {'selected_count': int(chosen.sum())}
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def trend58_no_trend(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Original gross-matched selection-removal control."""
    from quant_research_signals.trend import live_risk_cap
    def rule(view, day):
        chosen, valid, _ = _amount_magnitude(view, day, relative=False)
        parent = _allocate(view, day, chosen)
        neutral = _allocate(view, day, valid)
        target = (live_risk_cap((neutral * parent.sum() / neutral.sum()).clip(upper=.1875), view, day)
                  if neutral.sum() > 0 else neutral)
        return target, {'parent_gross': float(parent.sum())}
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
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
        return _allocate(view, day, chosen), facts
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def low_correlation_reference(values, *, role='reference', policy_config_sha256='', source_gate_sha256=''):
    """Original below-median absolute 63-session correlation selector."""
    def rule(view, day):
        chosen, _, facts = _low_selection(view, day, downside=False)
        return _allocate(view, day, chosen), facts
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def low_correlation_no_selection(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        _, valid, facts = _low_selection(view, day, downside=True)
        if not facts['history_ready']:
            valid[:] = False
        return _allocate(view, day, valid), facts
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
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
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def equity_gold_fixed(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        _, _, facts = _gold_response(view, day)
        return _gold_target(facts['history_ready']), facts
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256, required_instruments=(GOLD,))


def equity_gold_reverse(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        _, on, facts = _gold_response(view, day)
        return _gold_target(on), facts
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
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
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def sell_pressure_equal(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        stressed, facts = _sell_pressure(view, day)
        return (_equal_target(view, day, .75) if facts['history_ready'] else _empty(view)), {
            **facts, 'stress_state': stressed}
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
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
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def _t43_selection(view, day):
    return _valid(view, day) & view['momentum252'].loc[day].gt(0)


def t43_reference(values, *, role='reference', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        chosen = _t43_selection(view, day)
        return _allocate(view, day, chosen), {'selected_count': int(chosen.sum())}
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def t43_no_trend(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    """Original T43 mechanism-removal control: valid 63-session risk legs."""
    def rule(view, day):
        valid = _valid(view, day) & view['momentum252'].loc[day].notna()
        return _allocate(view, day, valid), {'selected_count': int(valid.sum())}
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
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
    return _allocate(view, day, chosen, score), chosen, tail.to_dict()


def tail_es_redistribution(values, *, role='candidate', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        target, chosen, tail = _tail_weights(view, day)
        return target, {'selected_count': int(chosen.sum()), 'tail_loss': tail}
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def tail_es_equal_gross(values, *, role='control', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        candidate, chosen, tail = _tail_weights(view, day)
        target = _empty(view)
        if chosen.any():
            target.loc[chosen] = candidate.sum() / chosen.sum()
        return target, {'selected_count': int(chosen.sum()), 'candidate_gross': float(candidate.sum()),
                        'tail_loss': tail}
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def cash_reference(values, *, role='cash', policy_config_sha256='', source_gate_sha256=''):
    def rule(view, day):
        return _empty(view), {}
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)


def passive_seven(values, *, role='passive', policy_config_sha256='', source_gate_sha256=''):
    """One seventh per observed listed ETF; missing slots stay in cash."""
    def rule(view, day):
        target = _equal_target(view, day, 1.0)
        return target, {'available_count': int((target > 0).sum())}
    return _calculate(values, rule, role=role, policy_config_sha256=policy_config_sha256,
                      source_gate_sha256=source_gate_sha256)

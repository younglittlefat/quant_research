"""Independent bond/gold cores with five prespecified equity policies.

Only injected, dated panels are consumed. Raw allocations refresh every twenty
sessions; the true Base covariance ceiling is enforced independently each day.
Missing history means cash, never inherited Base targets or invented returns.
"""
from dataclasses import dataclass
import json
from typing import Callable

import numpy as np
import pandas as pd

from .model import Calculation, require
from .preparation import aer_panels


TEN, GOLD, EQUITY = '511260.SH', '518880.SH', '510300.SH'
LEADERS = ('510300.SH', '510500.SH', '510880.SH')
BASE_EQUITY_CODES = (
    '510050.SH', '510180.SH', '510300.SH', '510500.SH', '510880.SH',
    '510900.SH', '159915.SZ', '159920.SZ', '512000.SH', '512010.SH',
    '512100.SH', '512880.SH', '513100.SH', '513500.SH', '515000.SH',
    '588000.SH', '512690.SH',
)
CORE = {TEN: .9, GOLD: .1}


def prepare(values, *, execution_codes, window):
    """Align explicit risk/eligibility panels; preserve pre-cohort history."""
    result = aer_panels(values, execution_codes=execution_codes, window=window)
    eligible = values['eligible'].copy()
    eligible.trade_date = pd.to_datetime(eligible.trade_date)
    result['eligible'] = eligible.set_index('trade_date').reindex(columns=execution_codes)
    # Existing source-gated fixed/TEN controls consume this same admitted
    # eligibility panel through their original nested input contract.
    result['panels'] = {'eligible': result['eligible']}
    return result


def _allocation(fraction, attack):
    weights = {code: (1.-fraction)*weight for code, weight in CORE.items()}
    for code, weight in attack.items():
        weights[code] = weights.get(code, 0.)+fraction*weight
    return weights


def _momentum(history, code, length):
    return float(np.expm1(np.log1p(history[code].tail(length)).sum()))


def _model(base, history):
    equity_gross = float(base.loc[list(BASE_EQUITY_CODES)].sum())
    fraction = .2 if equity_gross > 1e-12 else 0.
    return _allocation(fraction, {EQUITY: 1.}), {
        'equity_fraction': fraction, 'model_equity_gross': equity_gross}


def _trend(base, history):
    momentum = _momentum(history, EQUITY, 126)
    fraction = .2 if momentum > 0 else 0.
    return _allocation(fraction, {EQUITY: 1.}), {
        'equity_fraction': fraction, 'equity_momentum126': momentum}


def _leader(base, history):
    momentum = {code: _momentum(history, code, 126) for code in LEADERS}
    selected = min(LEADERS, key=lambda code: (-momentum[code], code))
    fraction = .2 if momentum[selected] > 0 else 0.
    return _allocation(fraction, {selected: 1.}), {
        'equity_fraction': fraction, 'leader': selected,
        'style_momentum126': momentum}


def _recovery(base, history):
    long = _momentum(history, EQUITY, 126)
    short = _momentum(history, EQUITY, 20)
    fraction = .2 if long < 0 and short > 0 else 0.
    return _allocation(fraction, {EQUITY: 1.}), {
        'equity_fraction': fraction, 'equity_momentum126': long,
        'equity_momentum20': short}


def _riskshare(base, history):
    covariance = history.loc[:, [TEN, GOLD, EQUITY]].cov().to_numpy(float)
    core = np.array([.9, .1, 0.])
    core_sigma = float(np.sqrt(max(0., core@covariance@core)))
    equity_sigma = float(np.sqrt(max(0., covariance[2, 2])))
    fraction = (min(.2, core_sigma/(core_sigma+equity_sigma))
                if core_sigma > 1e-14 and equity_sigma > 1e-14 else 0.)
    return _allocation(fraction, {EQUITY: 1.}), {
        'equity_fraction': fraction, 'core_daily_sigma': core_sigma,
        'equity_daily_sigma': equity_sigma}


def _core(base, history):
    return dict(CORE), {'equity_fraction': 0.}


@dataclass(frozen=True)
class _Policy:
    name: str
    lookback: int
    source_codes: tuple[str, ...]
    select: Callable
    fixed_attack: tuple[str, ...] = (EQUITY,)


_MODEL = _Policy('model_participation', 63, (TEN, GOLD, EQUITY), _model)
_TREND = _Policy('trend_participation', 126, (TEN, GOLD, EQUITY), _trend)
_LEADER = _Policy('style_leadership', 126, (TEN, GOLD, *LEADERS), _leader, LEADERS)
_RECOVERY = _Policy('weak_market_recovery', 126, (TEN, GOLD, EQUITY), _recovery)
_RISKSHARE = _Policy('core_relative_risk', 63, (TEN, GOLD, EQUITY), _riskshare)
_CORE = _Policy('independent_core', 63, (TEN, GOLD), _core, ())


def _validated(values, policy):
    base, returns, observed, eligible = (
        values[name] for name in ('base', 'returns', 'observed', 'eligible'))
    for name, frame in [('base', base), ('returns', returns),
                        ('observed', observed), ('eligible', eligible)]:
        require(isinstance(frame.index, pd.DatetimeIndex) and frame.index.is_unique
                and frame.index.is_monotonic_increasing and frame.columns.is_unique,
                name+' axes must be dated, ordered and unique')
    require(len(base) > 0 and base.index.isin(returns.index).all(),
            'risk history must cover every cohort session')
    require(observed.index.equals(returns.index) and eligible.index.equals(returns.index),
            'risk, observation and eligibility calendars differ')
    require(all(set(base.columns) <= set(frame.columns) for frame in (returns, observed, eligible)),
            'risk source misses execution carriers')
    require(set(policy.source_codes) <= set(base.columns), 'policy source carrier missing')
    if policy is _MODEL:
        require(set(BASE_EQUITY_CODES) <= set(base.columns), 'actual Base equity set incomplete')
    require(np.isfinite(base.to_numpy(float)).all() and base.ge(0).all().all()
            and base.sum(axis=1).le(1.+1e-10).all(), 'invalid true Base weights')
    return base, returns, observed, eligible


def _history_ready(history, observed, eligible, date, codes, length):
    sample = history.loc[:, list(codes)]
    return (len(sample) == length and np.isfinite(sample.to_numpy(float)).all()
            and sample.gt(-1.).all().all()
            and observed.loc[sample.index, list(codes)].eq(True).all().all()
            and eligible.loc[date, list(codes)].eq(True).all())


def _risk_covariance(base, raw, history, observed, eligible, date):
    # Zero-weight, unlisted or irrelevant carriers cannot poison a valid sample.
    active = list(base.index[(base > 0) | (raw > 0)])
    if not _history_ready(history, observed, eligible, date, active, 63):
        return None, active
    return history.loc[:, active].cov().to_numpy(float), active


def _run(values, policy, role):
    require(role in ('information', 'constant_attack', 'core'), 'unknown independent core role')
    require((policy is _CORE) == (role == 'core'), 'core opportunity control has its own source clock')
    base, returns, observed, eligible = _validated(values, policy)
    output = base*0.
    origin, raw, metadata, adopted = None, None, {}, None
    decisions, records = [], []
    previous = np.zeros(len(base.columns))
    for position, date in enumerate(base.index):
        b = base.loc[date]
        source = returns.loc[:date].tail(policy.lookback)
        risk = returns.loc[:date].tail(63)
        source_ready = _history_ready(source, observed, eligible, date,
                                      policy.source_codes, policy.lookback)
        scheduled = origin is not None and (position-origin) % 20 == 0
        refresh = raw is None or scheduled
        proposed, facts = raw, metadata
        if source_ready and refresh:
            allocation, facts = policy.select(b, source)
            if role == 'constant_attack':
                allocation = _allocation(.2, {c: 1./len(policy.fixed_attack) for c in policy.fixed_attack})
                facts = {**facts, 'equity_fraction': .2}
            proposed = pd.Series(allocation, dtype=float).reindex(base.columns, fill_value=0.)
        covariance, active = (None, [])
        if source_ready:
            covariance, active = _risk_covariance(b, proposed, risk, observed, eligible, date)
        ready = bool(source_ready and covariance is not None)
        target = np.zeros(len(base.columns))
        row = {'formation_date': date, 'kind': policy.name, 'role': role,
               'source_ready': bool(source_ready), 'risk_ready': ready,
               'base_fallback': False, 'scheduled_reset': bool(scheduled),
               'selection_updated': False,
               'origin_position': float(origin) if origin is not None else np.nan,
               'raw_weights': '{}', 'selected': 'cash', 'risk_scale': 0.,
               'raw_gross': 0., 'target_gross': 0., 'base_variance': np.nan,
               'raw_variance': np.nan, 'final_variance': np.nan,
               'risk_carriers': '|'.join(active), 'adopted_estimation_metadata': '{}',
               'raw_estimation_date': '', 'cash_reason': ''}
        if ready:
            if origin is None:
                origin = position
            if refresh:
                raw, metadata, adopted = proposed, facts, date
            b_active, w_active = b.loc[active].to_numpy(float), raw.loc[active].to_numpy(float)
            base_variance = max(0., float(b_active@covariance@b_active))
            raw_variance = max(0., float(w_active@covariance@w_active))
            sigma = np.sqrt(raw_variance)
            scale = min(1., np.sqrt(base_variance)/sigma) if sigma > 1e-14 else 0.
            target = raw.to_numpy(float)*scale
            final_variance = max(0., float((w_active*scale)@covariance@(w_active*scale)))
            require(np.isfinite(target).all() and target.min() >= 0.
                    and target.sum() <= 1.+1e-10
                    and final_variance <= base_variance+1e-12,
                    'independent policy exceeds its true Base covariance ceiling')
            row.update(origin_position=float(origin), selection_updated=bool(refresh),
                raw_weights=json.dumps({c: float(w) for c, w in raw.items() if w > 0}, sort_keys=True),
                selected='|'.join(sorted(raw.index[raw > 0])), risk_scale=float(scale),
                raw_gross=float(raw.sum()), target_gross=float(target.sum()),
                base_variance=base_variance, raw_variance=raw_variance,
                final_variance=final_variance, raw_estimation_date=str(adopted.date()),
                adopted_estimation_metadata=json.dumps(metadata, sort_keys=True))
        else:
            # Re-entry is an extra adoption, without moving the original phase.
            raw, metadata, adopted = None, {}, None
            row['cash_reason'] = 'source_history_or_eligibility' if not source_ready else 'active_Base_risk_history'
        changed = not np.array_equal(target, previous)
        event = bool((ready and refresh) or changed)
        if event:
            decisions.append(date)
        row.update(target_changed=changed, decision_event=event)
        output.loc[date] = target
        records.append(row)
        previous = target
    receipt = pd.DataFrame(records)
    ready_dates = receipt.loc[receipt.risk_ready, 'formation_date']
    required = {TEN: 'holding', GOLD: 'holding'}
    if policy is not _CORE and policy is not _LEADER:
        required[EQUITY] = 'new_trade' if role == 'information' else 'holding'
    if policy is _LEADER and role == 'constant_attack':
        required.update({code: 'holding' for code in LEADERS})
    declaration = {'version': 2,
        'signal_start': str((ready_dates.iloc[0] if len(ready_dates) else base.index[0]).date()),
        'required_instruments': list(required), 'participation': required}
    explanation = {'scope': 'independent raw core; own daily Base ceiling; insufficient history cash',
        'risk_mode': 'independent active-union Cov63 cap, not common-all-roles minimum',
        'first_source_and_risk_ready': str(ready_dates.iloc[0].date()) if len(ready_dates) else None,
        'raw_refresh_sessions': 20, 'source_lookback': policy.lookback,
        'actual_turnover': 'requires account books; safety scaling can add daily events'}
    if policy is _LEADER and role == 'information':
        explanation['conditional_attack_group'] = {
            'focus': list(LEADERS), 'minimum_positive_assets': 2,
            'require_raw_switch': True, 'require_dominant_switch': True}
    return Calculation({role: output}, pd.DatetimeIndex(decisions), {role: receipt},
                       declaration, explanation)


def model_participation(values, *, role='information'):
    return _run(values, _MODEL, role)


def trend_participation(values, *, role='information'):
    return _run(values, _TREND, role)


def style_leadership(values, *, role='information'):
    return _run(values, _LEADER, role)


def weak_market_recovery(values, *, role='information'):
    return _run(values, _RECOVERY, role)


def core_relative_risk(values, *, role='information'):
    return _run(values, _RISKSHARE, role)


def independent_core(values):
    """Opportunity cost control: its own 63-session readiness and phase."""
    return _run(values, _CORE, 'core')

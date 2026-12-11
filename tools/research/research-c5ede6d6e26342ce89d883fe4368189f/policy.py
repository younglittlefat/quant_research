"""FIRE68 five pre-return policy definitions. Do not execute targets before review."""
from __future__ import annotations

from pathlib import Path
import importlib.util

import numpy as np
import pandas as pd

from quant_research.lanes import stocks

ROOT = Path(__file__).resolve().parents[3]
PRIOR = ROOT / 'tools/research/research-0938b891320f4b1d9956864889b27917/policy.py'
spec = importlib.util.spec_from_file_location('fire67_source_for_fire68', PRIOR)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
f65, f66, f64 = prior.f66.f65, prior.f66, prior.f64
BONDS = ('511010.SH', '511260.SH')
KEYS = ('gross_entitlement_drawdown', 'cfo_margin_change', 'due_phase_budget',
        'two_year_fcf_floor', 'monthly_bond_gap')
ROLES = {1: 'candidate', 0: 'control', 2: 'parent', 3: 'extra', -1: 'reverse'}


def actions(market):
    return prior.actions(market)


def source_frame(adapter, events):
    return prior.source_frame(adapter, events)


def adjusted_prices(adapter):
    return f65.adjusted_prices(adapter)


def _capacity(p):
    return int(p.groupby('industry').size().clip(upper=2).sum())


def _daily_gross_grid(p, day, sampled, market, events):
    """Gross rights on ex-date, sampled on F65's same 25 five-session points."""
    dates = sampled[sampled <= day][-25:]
    assert len(dates) == 25
    start, end = market.day_index[dates[0]], market.day_index[dates[-1]]
    idx = np.arange(start, end + 1)
    assert idx[0] >= 1 and len(idx) >= 25
    points = np.array([market.day_index[d] - start for d in dates], dtype=int)
    relevant = events[events.ex_date.gt(dates[0]) & events.ex_date.le(day)]
    by_code = {c: g for c, g in relevant.groupby('ts_code', sort=False)}
    scores = {}
    exclusion = {'price_or_suspension': 0, 'undated_or_unpaid_event': 0,
                 'ambiguous_same_ex': 0, 'nonfinite_factor': 0,
                 'nonpositive_factor': 0}
    for code in p.ts_code:
        j = market.code_index.get(code)
        if j is None:
            exclusion['price_or_suspension'] += 1
            continue
        prices = market.arrays['close'][idx, j]
        if (not (np.isfinite(prices).all() and (prices > 0).all()) or
                any((market.calendar[i], code) in market.suspensions for i in idx)):
            exclusion['price_or_suspension'] += 1
            continue
        ev = by_code.get(code)
        if ev is not None:
            valid = (ev.record_date.notna() & ev.record_date.le(ev.ex_date) &
                     ev.pay_date.notna() & ev.pay_date.ge(ev.ex_date) &
                     ev.pay_date.le(day) & ev.cash_per_share.ge(0) &
                     ev.share_ratio.gt(-1) &
                     ((ev.share_ratio.eq(0)) |
                      (ev.share_available_date.notna() &
                       ev.share_available_date.le(day))))
            if not valid.all() or not ev.ex_date.isin(market.calendar[idx[1:]]).all():
                exclusion['undated_or_unpaid_event'] += 1
                continue
            if ev.ex_date.duplicated().any():
                exclusion['ambiguous_same_ex'] += 1
                continue
        factors = prices[1:] / prices[:-1]
        if ev is not None:
            for row in ev.itertuples():
                k = int(np.searchsorted(market.calendar[idx].values,
                                        np.datetime64(row.ex_date)))
                factors[k-1] = ((1. + float(row.share_ratio)) * prices[k] +
                                float(row.cash_per_share)) / prices[k-1]
        if not np.isfinite(factors).all():
            exclusion['nonfinite_factor'] += 1
            continue
        if not (factors > 0).all():
            exclusion['nonpositive_factor'] += 1
            continue
        daily_level = np.r_[1., np.cumprod(factors)]
        grid = daily_level[points]
        peak = np.maximum.accumulate(grid)
        scores[code] = float(np.min(grid / peak - 1.))
    result = p[p.ts_code.isin(scores)].copy()
    result['gross_drawdown'] = result.ts_code.map(scores).astype(float)
    assert len(result) >= 40 and _capacity(result) >= 10, (day, len(result), exclusion)
    return result, exclusion


def _pool_01(frame, day, adjusted, sampled, market, events):
    p = f65._annual_cash(prior._base_pool(frame, day, events), day, events)
    priced = f65._price_grid(p, day, adjusted, sampled,
                            events, split_only=True)
    if priced is None:
        p = p.copy()
        p['warmup'] = True
        for c in ('candidate_raw', 'control_raw', 'parent_raw', 'extra_raw'):
            p[c] = p.cash_season
        return p, {'warmup': True}
    p, excluded = _daily_gross_grid(priced, day, sampled, market, events)
    p['warmup'] = False
    income_rank = p.cash_season.rank(method='average', pct=True)
    p['candidate_raw'] = np.minimum(income_rank,
                                    p.gross_drawdown.rank(method='average', pct=True))
    p['control_raw'] = np.minimum(income_rank,
                                  p.grid_max_drawdown.rank(method='average', pct=True))
    p['parent_raw'] = p.gross_drawdown
    p['extra_raw'] = p.cash_season
    return p, {'warmup': False, 'gross_source_exclusions': excluded}


def _pool_02(frame, day, events):
    p = prior._base_pool(frame, day, events)
    prior_end = p.end_date - pd.DateOffset(years=1)
    cols = ['fin_n_cashflow_act', 'prior_fin_n_cashflow_act',
            'p_income_revenue', 'prior_p_income_revenue',
            'fin_c_fr_sale_sg', 'prior_fin_c_fr_sale_sg',
            'accounts_receiv', 'prior64_balance_accounts_receiv',
            'prior64_balance_total_assets']
    valid = (p.f57_source_nonfinancial &
             ~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融') &
             p[cols].notna().all(axis=1) &
             p.p_income_revenue.gt(0) & p.prior_p_income_revenue.gt(0) &
             p.fin_c_fr_sale_sg.gt(0) & p.prior_fin_c_fr_sale_sg.gt(0) &
             p.prior64_balance_total_assets.gt(0) &
             p.fin_visible.le(day) & p.prior_fin_visible.lt(day) &
             p.p_income_visible.le(day) & p.prior_p_income_visible.lt(day) &
             p.fin_available.le(day) & p.prior_fin_available.lt(day) &
             p.p_income_available.le(day) & p.prior_p_income_available.lt(day) &
             p.prior_fin_fiscal_end.eq(prior_end) &
             p.prior_p_income_fiscal_end.eq(prior_end) &
             p.prior64_balance_fiscal_end.eq(prior_end) &
             p.balance_detail_visible.le(day) & p.prior64_balance_visible.lt(day) &
             p.available_at.le(day) & (day-p.end_date).dt.days.between(0,550))
    p = p[valid].copy()
    current_cfo_margin = p.fin_n_cashflow_act / p.p_income_revenue
    previous_cfo_margin = p.prior_fin_n_cashflow_act / p.prior_p_income_revenue
    current_receipt_margin = p.fin_c_fr_sale_sg / p.p_income_revenue
    previous_receipt_margin = p.prior_fin_c_fr_sale_sg / p.prior_p_income_revenue
    f64_delta = p.fin_c_fr_sale_sg - p.prior_fin_c_fr_sale_sg
    f64_credit = (p.accounts_receiv - p.prior64_balance_accounts_receiv).clip(lower=0)
    p['candidate_raw'] = current_cfo_margin - previous_cfo_margin
    p['control_raw'] = current_cfo_margin
    p['parent_raw'] = current_receipt_margin - previous_receipt_margin
    p['extra_raw'] = (f64_delta - f64_credit) / p.prior64_balance_total_assets
    p = p.replace([np.inf, -np.inf], np.nan)
    p = p[p[['candidate_raw', 'control_raw', 'parent_raw', 'extra_raw']]
          .notna().all(axis=1)].copy()
    assert len(p) >= 40 and _capacity(p) >= 10, (day, len(p))
    for role in ('candidate', 'control', 'parent', 'extra'):
        p[role+'_score'] = stocks.residual_score(p, p[role+'_raw'])
    assert np.isfinite(p[[r+'_score' for r in ('candidate','control','parent','extra')]]
                       .to_numpy()).all(), (day, '02 residual scores')
    return p, {}


def _pool_03(frame, day, adjusted, sampled, events):
    p = f66._season_pool(frame, day, adjusted, sampled, events, 39000.)
    return p, {'warmup': bool(p.warmup.iloc[0])}


def _pool_04(frame, day, events):
    p = prior._base_pool(frame, day, events)
    last = p.end_date - pd.DateOffset(years=1)
    cols = ['fin_n_cashflow_act', 'fin_c_pay_acq_const_fiolta',
            'prior_fin_n_cashflow_act', 'prior_fin_c_pay_acq_const_fiolta',
            'total_assets', 'prior64_balance_total_assets']
    valid = (p.f57_source_nonfinancial &
             ~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融') &
             p[cols].notna().all(axis=1) &
             p.total_assets.gt(0) & p.prior64_balance_total_assets.gt(0) &
             p.fin_c_pay_acq_const_fiolta.ge(0) &
             p.prior_fin_c_pay_acq_const_fiolta.ge(0) &
             p.fin_visible.le(day) & p.fin_available.le(day) &
             p.prior_fin_visible.lt(day) & p.prior_fin_available.lt(day) &
             p.balance_detail_visible.le(day) & p.prior64_balance_visible.lt(day) &
             p.prior_fin_fiscal_end.eq(last) & p.prior64_balance_fiscal_end.eq(last) &
             p.available_at.le(day) & (day-p.end_date).dt.days.between(0,550))
    p = p[valid].copy()
    current = (p.fin_n_cashflow_act-p.fin_c_pay_acq_const_fiolta)/p.total_assets
    previous = ((p.prior_fin_n_cashflow_act-p.prior_fin_c_pay_acq_const_fiolta)/
                p.prior64_balance_total_assets)
    p['candidate_raw'] = np.minimum(current, previous)
    p['control_raw'] = current
    p['parent_raw'] = (current+previous)/2.
    p['extra_raw'] = previous
    p = p.replace([np.inf, -np.inf], np.nan)
    p = p[p[['candidate_raw', 'control_raw', 'parent_raw', 'extra_raw']]
          .notna().all(axis=1)].copy()
    assert len(p) >= 40 and _capacity(p) >= 10, (day, len(p))
    for role in ('candidate', 'control', 'parent', 'extra'):
        p[role+'_score'] = stocks.residual_score(p, p[role+'_raw'])
    assert np.isfinite(p[[r+'_score' for r in ('candidate','control','parent','extra')]]
                       .to_numpy()).all(), (day, '04 residual scores')
    return p, {}


def _pool_05(frame, day, adjusted, sampled, events):
    p = f66._bond_source_pool(frame, day, adjusted, sampled, events)
    return p, {'warmup': bool(p.warmup.iloc[0])}


def _due_sessions(market, day):
    calendar = market.calendar
    starts = [calendar[i] for i in range(len(calendar))
              if i == 0 or (calendar[i].year, calendar[i].month) !=
                           (calendar[i-1].year, calendar[i-1].month)]
    return [d for d in starts if day < d <= pd.Timestamp('2025-12-31')][:3]


def _phase_decision(names, pool, day, events, market):
    dues = _due_sessions(market, day)
    if not dues:
        return {'due_sessions': [], 'short': False, 'no_future_due': True,
                'historical_gross_prefix': [], 'known_due_prefix': []}
    by_code = {c: g for c, g in events.groupby('ts_code', sort=False)}
    by_price = pool.set_index('ts_code').close_price
    hist_cash = {d: 0. for d in dues}
    years = {day.year-3, day.year-2, day.year-1}
    calendar = market.calendar
    for code in names:
        group = by_code.get(code)
        assert group is not None
        paid = group[(group.cash_per_share > 0) & (group.pay_date < day) &
                     group.pay_date.dt.year.isin(years) &
                     group.record_date.notna() & group.ex_date.notna() &
                     group.record_date.le(group.ex_date) &
                     group.ex_date.le(group.pay_date)]
        shares = group[(group.share_ratio != 0) & (group.ex_date < day) &
                       (group.share_available_date <= day)]
        assert set(paid.pay_date.dt.year) == years, (day, code)
        nominal_shares = 1e6*.05/float(by_price[code])
        for e in paid.itertuples():
            later = shares[shares.ex_date > e.record_date]
            divisor = float((1.+later.share_ratio).prod()) if len(later) else 1.
            assert np.isfinite(divisor) and divisor > 0
            projected = f65.f63._next_anniversary(pd.Timestamp(e.pay_date), day)
            next_open_index = int(calendar.searchsorted(projected, side='right'))
            if next_open_index >= len(calendar):
                continue
            cash_open = calendar[next_open_index]
            amount = nominal_shares * float(e.cash_per_share) / divisor / 3.
            for due in dues:
                if cash_open <= due:
                    hist_cash[due] += amount
    gross_prefix = [float(hist_cash[d]) for d in dues]
    due_prefix = [float(sum(1e6*.04*(1.02**(d.year-2022))/12.
                            for d in dues[:i+1])) for i in range(len(dues))]
    short = any(q < w-1e-9 for q, w in zip(gross_prefix, due_prefix))
    return {'due_sessions': [str(d.date()) for d in dues], 'short': bool(short),
            'no_future_due': False, 'historical_gross_prefix': gross_prefix,
            'known_due_prefix': due_prefix}


def _bond_gap_signal(market, day):
    end = market.day_index[day]
    idx = np.arange(end-239, end+1)
    assert len(idx) == 240 and idx[0] >= 1
    month = np.array([i for i in idx if i == 0 or
                      market.calendar[i-1].month != market.calendar[i].month])
    result = {}
    for label, days in (('month', month), ('all', idx)):
        valid = np.ones(len(days), dtype=bool)
        for code in BONDS:
            j = market.code_index[code]
            op = market.arrays['open'][days,j]
            pc = market.arrays['close'][days-1,j]
            valid &= np.isfinite(op) & (op > 0) & np.isfinite(pc) & (pc > 0)
            valid &= np.array([(market.calendar[i],code) not in market.suspensions
                               for i in days])
        assert valid.sum() >= (8 if label == 'month' else 180), (day, label, valid.sum())
        rms = {}
        for code in BONDS:
            j = market.code_index[code]
            delta = np.log(market.arrays['open'][days[valid],j] /
                           market.arrays['close'][days[valid]-1,j])
            rms[code] = float(np.sqrt(np.mean(np.minimum(delta, 0)**2)))
        result[label] = {'valid': int(valid.sum()), 'rms': rms,
                         'best': min(BONDS, key=lambda c: (rms[c], c)),
                         'worst': max(BONDS, key=lambda c: (rms[c], c))}
    return result


def pool(key, frame, day, adjusted, sampled, market, events):
    if key == KEYS[0]:
        return _pool_01(frame, day, adjusted, sampled, market, events)
    if key == KEYS[1]:
        return _pool_02(frame, day, events)
    if key == KEYS[2]:
        return _pool_03(frame, day, adjusted, sampled, events)
    if key == KEYS[3]:
        return _pool_04(frame, day, events)
    if key == KEYS[4]:
        return _pool_05(frame, day, adjusted, sampled, events)
    raise KeyError(key)


def choose(p, key, role):
    if key in (KEYS[2], KEYS[4]):
        return f64._choose(p, 'joint_score', tie_score='cash_mean')
    if key == KEYS[0] and bool(p.warmup.iloc[0]):
        # No gross-entitlement signal exists yet; every role shares the same
        # historical cash-season warmup, including the reverse diagnostic.
        return f64._choose(p, 'candidate_raw', tie_score='cash_mean')
    if key == KEYS[0] and role != 'parent':
        field = ('candidate_raw' if role == 'reverse' else role+'_raw')
        return f64._choose(p, field, reverse=(role == 'reverse'),
                           tie_score='cash_mean')
    if key in (KEYS[1], KEYS[3]):
        field = ('candidate_score' if role == 'reverse' else role+'_score')
        return f64._choose(p, field, reverse=(role == 'reverse'))
    field = {'candidate': 'candidate_raw', 'control': 'control_raw',
             'parent': 'parent_raw', 'extra': 'extra_raw',
             'reverse': 'candidate_raw'}[role]
    return f64._choose(p, field, reverse=(role == 'reverse'))


def targets(adapter, key, direction, frame, adjusted, sampled, events, cache):
    """Declarative compiler; held uncalled until parent pretarget review."""
    role = ROLES[direction]
    base, receipt = stocks.targets(frame, adapter.lane, 'paid_price_common',
                                   direction=1, end=adapter.end)
    pieces, states = [], []
    for day, template in base.groupby('formation_date', sort=True):
        day = pd.Timestamp(day)
        if (key, day) not in cache:
            cache[key, day] = pool(key, frame, day, adjusted, sampled,
                                   adapter.market, events)
        p, pool_state = cache[key, day]
        names = choose(p, key, role)
        stock_weights = None
        bond_weights = (.35, .15)
        state = dict(pool_state)
        if key == KEYS[2]:
            warm = state['warmup']
            phase = (_phase_decision(names, p, day, events, adapter.market)
                     if not warm else {'short': False, 'no_future_due': False,
                                       'due_sessions': []})
            W = f66._next_90_due(day, adapter.market)
            oldQ = 1e6*sum(.05*float(p.set_index('ts_code').loc[c,'cash_season'])
                           for c in names)
            old_short = W is not None and oldQ < W
            if warm or phase['no_future_due']:
                budget = .5
            else:
                low = {'candidate': phase['short'], 'control': False,
                       'parent': True, 'extra': old_short,
                       'reverse': not phase['short']}[role]
                budget = .4 if low else .5
            if budget == .4:
                stock_weights = {c: .04 for c in names}
                bond_weights = (.42, .18)
            state.update({'phase': phase, 'old_90d_gross_cny': float(oldQ),
                          'old_90d_due_cny': W, 'stock_budget': budget})
        elif key == KEYS[4]:
            if not state['warmup']:
                signal = _bond_gap_signal(adapter.market, day)
                chosen = {'candidate': signal['month']['best'],
                          'control': BONDS[0], 'parent': BONDS[1],
                          'extra': signal['all']['best'],
                          'reverse': signal['month']['worst']}[role]
                bond_weights = (.40, .10) if chosen == BONDS[0] else (.10, .40)
                state.update({'gap_signal': signal, 'chosen_bond': chosen})
        source_field = ('joint_score' if key in (KEYS[2], KEYS[4]) else
                        (('candidate_score' if role == 'reverse' else role+'_score')
                         if key in (KEYS[1], KEYS[3]) else
                         ('candidate_raw' if role == 'reverse' else role+'_raw')))
        rows = f64._stock_rows(p, day, names, template, source_field,
                               weights=stock_weights)
        for code, weight in zip(BONDS, bond_weights):
            rows.loc[rows.ts_code.eq(code), 'target_weight'] = weight
        pieces.append(rows)
        states.append({'formation': str(day.date()), 'role': role,
                       'source_pool': len(p), 'selected': names, **state})
    table = pd.concat(pieces, ignore_index=True)
    table = table.sort_values(['formation_date','ts_code']).reset_index(drop=True)
    signal_start = next((s['formation'] for s in states if not s.get('warmup', False)),
                        states[0]['formation'])
    details = {'receipt': receipt, 'decisions': pd.DatetimeIndex(receipt.formation_date),
               'mode': 'formation60',
               'implementation': {'version': 2, 'signal_start': signal_start,
                                  'required_instruments': list(BONDS),
                                  'participation': {c: 'holding' for c in BONDS}}}
    return table, details, states

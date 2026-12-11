"""FIRE68 direction-specific pretarget source audit; no rank, target or return account."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-c5ede6d6e26342ce89d883fe4368189f'
PRIOR = ROOT / 'tools/research/research-0938b891320f4b1d9956864889b27917/policy.py'
spec = importlib.util.spec_from_file_location('fire67_source_for_fire68_audit', PRIOR)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
f65, f66 = prior.f66.f65, prior.f66


def cap(p, n=2):
    return int(p.groupby('industry').size().clip(upper=n).sum())


def due_dates(market, day):
    calendar = market.calendar
    starts = [calendar[i] for i in range(len(calendar))
              if i == 0 or (calendar[i].year, calendar[i].month) !=
                           (calendar[i-1].year, calendar[i-1].month)]
    # An account funded on 2022-01-04 sees that session's first withdrawal;
    # later formations use only future genuine month-open sessions.
    return [x for x in starts if day < x <= pd.Timestamp('2025-12-31')][:3]


def audit_01(cash, old, day, events, market, sampled):
    dates = sampled[sampled <= day][-25:]
    if old is None:
        return {'warmup': True, 'cash_stocks': len(cash), 'tr_joint_stocks': None}
    start, end = market.day_index[dates[0]], market.day_index[dates[-1]]
    idx = np.arange(start, end+1)
    assert len(dates) == 25 and start < end
    by_code = {c:g for c,g in events[(events.ex_date.gt(dates[0])) &
                                      (events.ex_date.le(day))].groupby('ts_code', sort=False)}
    good = []
    corporate = {'cash_events': 0, 'share_events': 0, 'invalid_event_stocks': 0,
                 'ambiguous_same_ex_stocks': 0, 'gross_factor_valid_stocks': 0,
                 'gross_factor_nonfinite_stocks': 0, 'gross_factor_nonpositive_stocks': 0,
                 'invalid_price_or_suspension_stocks': 0}
    for code in old.ts_code:
        j = market.code_index.get(code)
        if j is None:
            corporate['invalid_price_or_suspension_stocks'] += 1
            continue
        price = market.arrays['close'][idx, j]
        if (not (np.isfinite(price).all() and (price > 0).all()) or
                any((market.calendar[i], code) in market.suspensions for i in idx)):
            corporate['invalid_price_or_suspension_stocks'] += 1
            continue
        e = by_code.get(code)
        if e is not None:
            if e.ex_date.duplicated().any():
                corporate['ambiguous_same_ex_stocks'] += 1
                continue
            valid = (e.record_date.notna() & e.record_date.le(e.ex_date) &
                     e.pay_date.notna() & e.pay_date.ge(e.ex_date) &
                     e.pay_date.le(day) & e.cash_per_share.ge(0) &
                     e.share_ratio.gt(-1) &
                     ((e.share_ratio.eq(0)) | (e.share_available_date.notna() &
                                              e.share_available_date.le(day))))
            if not valid.all():
                corporate['invalid_event_stocks'] += 1
                continue
            if not e.ex_date.isin(market.calendar[idx[1:]]).all():
                corporate['invalid_event_stocks'] += 1
                continue
        # A one-old-share gross entitlement factor on every native daily close.
        # The 25 sampled levels are formed by compounding, with no second cash
        # addition on payment day. This audits arithmetic but never selects names.
        factors = price[1:] / price[:-1]
        if e is not None:
            for ex_day, group in e.groupby('ex_date', sort=False):
                assert len(group) == 1
                k = int(np.searchsorted(market.calendar[idx].values, np.datetime64(ex_day)))
                action = group.iloc[0]
                factors[k-1] = ((1+float(action.share_ratio))*price[k] +
                                float(action.cash_per_share)) / price[k-1]
        assert len(factors) == len(idx)-1
        if not np.isfinite(factors).all():
            corporate['gross_factor_nonfinite_stocks'] += 1
            continue
        if not (factors > 0).all():
            corporate['gross_factor_nonpositive_stocks'] += 1
            continue
        corporate['gross_factor_valid_stocks'] += 1
        if e is not None:
            corporate['cash_events'] += int(e.cash_per_share.gt(0).sum())
            corporate['share_events'] += int(e.share_ratio.ne(0).sum())
        good.append(code)
    q = old[old.ts_code.isin(good)]
    return {'warmup': False, 'cash_stocks': len(cash), 'old_grid_stocks': len(old),
            'tr_joint_stocks': len(q), 'tr_joint_industry_capacity': cap(q),
            'daily_sessions_in_25_point_grid': len(idx),
            'grid_start': str(dates[0].date()), **corporate}


def audit_02(p, day):
    prior_end = p.end_date - pd.DateOffset(years=1)
    cols = ['fin_n_cashflow_act', 'prior_fin_n_cashflow_act',
            'p_income_revenue', 'prior_p_income_revenue',
            'fin_c_fr_sale_sg', 'prior_fin_c_fr_sale_sg',
            'accounts_receiv', 'prior64_balance_accounts_receiv',
            'prior64_balance_total_assets']
    ok = (p.f57_source_nonfinancial &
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
    q = p[ok]
    return {'stocks': len(q), 'industry_capacity_two': cap(q),
            'visible_and_prior_year_exact': bool(ok.loc[q.index].all()),
            'current_fiscal_end_years': sorted(set(q.end_date.dt.year.astype(int)))}


def audit_03(p, day, events, market):
    q = f65._annual_cash(p, day, events)
    dues = due_dates(market, day)
    ev = events[(events.cash_per_share.gt(0)) & (events.pay_date.lt(day)) &
                events.record_date.notna() & events.ex_date.notna() &
                events.record_date.le(events.ex_date) & events.ex_date.le(events.pay_date)]
    by_code = {c:g for c,g in ev.groupby('ts_code', sort=False)}
    before = [0, 0, 0]
    for code in q.ts_code:
        group = by_code.get(code)
        if group is None:
            continue
        historical = group[group.pay_date.dt.year.isin((day.year-3,day.year-2,day.year-1))]
        projected = [f65.f63._next_anniversary(pd.Timestamp(e.pay_date), day)
                     for e in historical.itertuples()]
        for i, due in enumerate(dues):
            before[i] += int(any(x < due for x in projected))
    return {'stocks': len(q), 'industry_capacity_two': cap(q),
            'next_three_due_sessions': [str(x.date()) for x in dues],
            'due_sessions_in_cohort': len(dues),
            'stocks_with_historical_event_before_each_due': before,
            'qualification': 'three fully paid prior calendar years; event anniversary only proxies future cash'}


def audit_04(p, day):
    last = p.end_date - pd.DateOffset(years=1)
    cols = ['fin_n_cashflow_act', 'fin_c_pay_acq_const_fiolta',
            'prior_fin_n_cashflow_act', 'prior_fin_c_pay_acq_const_fiolta',
            'total_assets', 'prior64_balance_total_assets']
    ok = (p.f57_source_nonfinancial &
        ~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融') &
        p[cols].notna().all(axis=1) & p.total_assets.gt(0) &
        p.prior64_balance_total_assets.gt(0) &
        p.fin_c_pay_acq_const_fiolta.ge(0) &
        p.prior_fin_c_pay_acq_const_fiolta.ge(0) &
        p.fin_visible.le(day) & p.fin_available.le(day) &
        p.prior_fin_visible.lt(day) & p.prior_fin_available.lt(day) &
        p.balance_detail_visible.le(day) & p.prior64_balance_visible.lt(day) &
        p.prior_fin_fiscal_end.eq(last) & p.prior64_balance_fiscal_end.eq(last) &
        p.available_at.le(day) & (day-p.end_date).dt.days.between(0,550))
    q = p[ok]
    current = ((q.fin_n_cashflow_act-q.fin_c_pay_acq_const_fiolta)/q.total_assets)
    earlier = ((q.prior_fin_n_cashflow_act-q.prior_fin_c_pay_acq_const_fiolta)/
               q.prior64_balance_total_assets)
    return {'two_exact_fiscal_year_stocks': len(q),
            'two_exact_fiscal_year_industry_capacity_two': cap(q),
            'nonpositive_prior_or_current': int(((current <= 0) | (earlier <= 0)).sum()),
            'score_min_vs_current_diff': int((np.abs(np.minimum(current,earlier)-current)>1e-12).sum()),
            'fiscal_end_years': sorted(set(q.end_date.dt.year.astype(int)))}


def audit_05(market, day):
    end = market.day_index[day]
    idx = np.arange(end-239, end+1)
    assert idx[0] >= 1 and idx[-1] < len(market.calendar)
    starts = np.array([i for i in idx if i == 0 or
                       market.calendar[i-1].month != market.calendar[i].month])
    out = {'window_sessions': len(idx), 'month_start_sessions': len(starts), 'bonds': {}}
    for code in prior.BONDS:
        j = market.code_index[code]
        op = market.arrays['open'][starts, j]
        pc = market.arrays['pre_close'][starts, j]
        vol = market.arrays['volume'][starts, j]
        adv = market.arrays['adv20'][starts, j]
        prior_close = market.arrays['close'][starts-1, j]
        price_valid = (np.isfinite(op) & (op > 0) & np.isfinite(pc) & (pc > 0) &
                 np.isfinite(prior_close) & (prior_close > 0))
        price_valid &= np.array([(market.calendar[i],code) not in market.suspensions for i in starts])
        trade_valid = price_valid & np.isfinite(vol) & (vol > 0) & np.isfinite(adv) & (adv > 0)
        band_block = trade_valid & (np.abs(op/pc-1) >= .095)
        delta = np.log(op[price_valid]/prior_close[price_valid])
        whole = idx
        all_open = market.arrays['open'][whole,j]
        all_prev = market.arrays['close'][whole-1,j]
        all_valid = (np.isfinite(all_open) & (all_open > 0) &
                     np.isfinite(all_prev) & (all_prev > 0))
        all_valid &= np.array([(market.calendar[i],code) not in market.suspensions
                               for i in whole])
        all_delta = np.log(all_open[all_valid]/all_prev[all_valid])
        out['bonds'][code] = {'price_valid_month_starts': int(price_valid.sum()),
                             'trade_valid_month_starts': int(trade_valid.sum()),
                             'native_band_block_month_starts': int(band_block.sum()),
                             'negative_month_starts': int((delta < 0).sum()),
                             'raw_sale_proceeds_gap_rms': float(np.sqrt(np.mean(np.minimum(delta,0)**2))) if len(delta) else None,
                             'all_session_valid_gaps': int(all_valid.sum()),
                             'all_session_raw_sale_proceeds_gap_rms': float(np.sqrt(np.mean(np.minimum(all_delta,0)**2))) if len(all_delta) else None,
                             'preclose_vs_actual_prior_close_nonzero': int((np.abs(pc[price_valid] - prior_close[price_valid]) > 1e-6).sum()),
                             'min_adv_cny': float(np.min(adv[trade_valid])) if trade_valid.any() else None}
    def common_rms(sessions):
        validity = np.ones(len(sessions), dtype=bool)
        for code in prior.BONDS:
            j = market.code_index[code]
            op = market.arrays['open'][sessions,j]
            pc = market.arrays['close'][sessions-1,j]
            validity &= np.isfinite(op) & (op > 0) & np.isfinite(pc) & (pc > 0)
            validity &= np.array([(market.calendar[i],code) not in market.suspensions
                                   for i in sessions])
        vals = {}
        for code in prior.BONDS:
            j = market.code_index[code]
            op = market.arrays['open'][sessions[validity],j]
            pc = market.arrays['close'][sessions[validity]-1,j]
            delta = np.log(op/pc)
            vals[code] = float(np.sqrt(np.mean(np.minimum(delta,0)**2))) if len(delta) else None
        return {'common_sessions': int(validity.sum()), 'rms': vals}
    out['common_month_start'] = common_rms(starts)
    out['common_all_session'] = common_rms(idx)
    return out


def main():
    a = FIRERound6(Context(prior.f64.SNAPSHOTS, initial_cash=1e6))
    market = a.market
    events = prior.actions(market)
    frame = prior.source_frame(a, events)
    adjusted, sampled = f65.adjusted_prices(a)
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= '2022-01-04') & (days <= '2025-12-31')][::12]
    assert len(days) == 17
    rows = []
    for day in days:
        p = prior._base_pool(frame, day, events)
        cash = f65._annual_cash(p, day, events)
        old = f65._price_grid(cash, day, adjusted, sampled, events, split_only=True)
        row = {'formation': str(day.date()), '01': audit_01(cash, old, day, events, market, sampled),
               '02': audit_02(p, day), '03': audit_03(p, day, events, market),
               '04': audit_04(p, day),
               '05': audit_05(market, day)}
        rows.append(row)
        print(row, flush=True)
    path = ROOT / 'artifacts/research-sessions' / RUN / 'source-audit-draft-v5.json'
    assert not path.exists()
    path.write_text(json.dumps({'schema': 'fire68_pretarget_source_audit_draft_v5',
        'run_id': RUN, 'formations': 17, 'rows': rows,
        'returns_observed': False, 'targets_generated': False,
        'limits': ['01 daily gross factor legality audited but total-return score/grid still pending.',
                   '03 historical anniversary is not actual future receipt or free cash.',
                   '04 two-year FCF/assets proxy is neither full free cash nor future payout.',
                   '05 month-start quote counts are not actual reserve-refill sell orders.']},
        ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(path, flush=True)


if __name__ == '__main__':
    main()

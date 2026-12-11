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
    later = market.calendar[market.calendar > day]
    month = None
    answer = []
    for x in later:
        if (x.year, x.month) != month:
            month = (x.year, x.month)
            answer.append(x)
            if len(answer) == 3:
                return answer
    raise ValueError(('too few later withdrawal sessions', day))


def audit_02(p, day):
    prior_end = p.end_date - pd.DateOffset(years=1)
    cols = ['fin_n_cashflow_act', 'prior_fin_n_cashflow_act',
            'p_income_revenue', 'prior_p_income_revenue',
            'fin_c_fr_sale_sg', 'prior_fin_c_fr_sale_sg']
    ok = (p.f57_source_nonfinancial &
          ~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融') &
          p[cols].notna().all(axis=1) &
          p.p_income_revenue.gt(0) & p.prior_p_income_revenue.gt(0) &
          p.fin_c_fr_sale_sg.gt(0) & p.prior_fin_c_fr_sale_sg.gt(0) &
          p.fin_visible.le(day) & p.prior_fin_visible.lt(day) &
          p.p_income_visible.le(day) & p.prior_p_income_visible.lt(day) &
          p.fin_available.le(day) & p.prior_fin_available.lt(day) &
          p.p_income_available.le(day) & p.prior_p_income_available.lt(day) &
          p.prior_fin_fiscal_end.eq(prior_end) &
          p.prior_p_income_fiscal_end.eq(prior_end) &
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
            'stocks_with_historical_event_before_each_due': before,
            'qualification': 'three fully paid prior calendar years; event anniversary only proxies future cash'}


def audit_05(market, day):
    end = market.day_index[day]
    idx = np.arange(end-239, end+1)
    starts = np.array([i for i in idx if i == 0 or
                       market.calendar[i-1].month != market.calendar[i].month])
    out = {'window_sessions': len(idx), 'month_start_sessions': len(starts), 'bonds': {}}
    for code in prior.BONDS:
        j = market.code_index[code]
        op = market.arrays['open'][starts, j]
        pc = market.arrays['pre_close'][starts, j]
        vol = market.arrays['volume'][starts, j]
        adv = market.arrays['adv20'][starts, j]
        valid = (np.isfinite(op) & (op > 0) & np.isfinite(pc) & (pc > 0) &
                 np.isfinite(vol) & (vol > 0) & np.isfinite(adv) & (adv > 0) &
                 (np.abs(op/pc-1) < .095))
        valid &= np.array([(market.calendar[i],code) not in market.suspensions for i in starts])
        delta = np.log(op[valid]/pc[valid])
        out['bonds'][code] = {'valid_month_starts': int(valid.sum()),
                             'negative_month_starts': int((delta < 0).sum()),
                             'downside_rms': float(np.sqrt(np.mean(np.minimum(delta,0)**2))) if len(delta) else None,
                             'min_adv_cny': float(np.min(adv[valid])) if valid.any() else None}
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
        row = {'formation': str(day.date()), '01_cash_pool': len(cash),
               '01_cash_industry_capacity': cap(cash),
               '01_original_price_grid_pool': len(old) if old is not None else None,
               '01_original_price_grid_capacity': cap(old) if old is not None else None,
               '02': audit_02(p, day), '03': audit_03(p, day, events, market),
               '04_stocks': len(p), '04_unique_industries': int(p.industry.nunique()),
               '04_capacity_one_per_industry': cap(p, 1),
               '05': audit_05(market, day)}
        rows.append(row)
        print(row, flush=True)
    path = ROOT / 'artifacts/research-sessions' / RUN / 'source-audit-draft-v1.json'
    assert not path.exists()
    path.write_text(json.dumps({'schema': 'fire68_pretarget_source_audit_draft_v1',
        'run_id': RUN, 'formations': 17, 'rows': rows,
        'returns_observed': False, 'targets_generated': False,
        'limits': ['01 total-return daily factor joint pool still pending; old 25-grid cannot substitute.',
                   '03 historical anniversary is not actual future receipt or free cash.',
                   '04 sector capacity is not proof of selected-list difference.',
                   '05 month-start quote counts are not actual reserve-refill sell orders.']},
        ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(path, flush=True)


if __name__ == '__main__':
    main()

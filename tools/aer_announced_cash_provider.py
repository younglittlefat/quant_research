"""A211 conditional pre-record declared-cash demand, with an amount-deleted control."""
import json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

ROLES = ['information', 'equal_announced']


def eligible(active, schedules, calendar, date):
    """Only known schedules with next-session entry no later than record, before ex."""
    calendar = pd.DatetimeIndex(calendar)
    require(calendar.is_unique and calendar.is_monotonic_increasing and date in calendar, 'A211 invalid calendar')
    where = calendar.get_loc(date)
    if where+1 == len(calendar): return active.iloc[:0].copy()
    entry = calendar[where+1]
    cutoff = (date+pd.Timedelta(hours=23, minutes=59)).tz_localize('Asia/Shanghai')
    selected = active.loc[active.formation_date.eq(date)].copy(); keep = []
    for index, row in selected.iterrows():
        require(row.schedule_id in schedules, 'A211 schedule missing')
        schedule = schedules[row.schedule_id]
        clock = pd.Timestamp(schedule['conditional_available_at'])
        require(clock.tzinfo is not None, 'A211 naive source clock')
        # Filtering a later source is causal; a qualified row with invalid units is an error.
        if clock > cutoff: continue
        require(row.share_unit_and_clock_ready and row.observed_quote, 'A211 unit or price not qualified')
        require(np.isfinite(row.cash_to_raw_close) and row.cash_to_raw_close > 0, 'A211 invalid declared cash ratio')
        require(all(pd.Timestamp(c['conditional_available_at']) <= cutoff for c in json.loads(row.basis_clocks)), 'A211 future unit basis')
        if entry <= pd.Timestamp(schedule['record_date']) and entry < pd.Timestamp(schedule['ex_date']): keep.append(index)
    return selected.loc[keep]


def required_codes(active, schedules, calendar, dates):
    """Predeclare every eligible recipient, independently of risk, target and return results."""
    return sorted({code for date in dates for code in eligible(active, schedules, calendar, date).code})


def generate(base, returns, observed, active, schedules, calendar):
    require(not active.duplicated(['formation_date', 'code', 'schedule_id']).any(), 'A211 duplicate active schedule')
    require(set(active.code) <= set(base.columns), 'A211 carrier absent')
    outputs = {role: base.copy()*0. for role in ROLES}; receipts = []
    aligned = returns.reindex(columns=base.columns); seen = observed.reindex(columns=base.columns)
    for date in base.index:
        b = base.loc[date].to_numpy(float); rows = eligible(active, schedules, calendar, date)
        codes = sorted(set(rows.code)); history = aligned.loc[:date].tail(63); marks = seen.loc[:date].tail(63)
        ready = len(history) == 63 and np.isfinite(history.to_numpy()).all() and marks.index.equals(history.index)
        ready = bool(ready and codes and not marks[codes].isna().any().any() and marks[codes].all().all())
        row = {'formation_date': date, 'eligible_codes': json.dumps(codes),
            'eligible_schedule_ids': json.dumps(sorted(rows.schedule_id)), 'eligible_count': len(codes),
            'risk_ready': ready, 'base_fallback': not ready,
            'conditional_scope': 'Retained schedules only; no active observation is not proof of no real event.'}
        if not ready:
            for role in ROLES: outputs[role].loc[date] = b
            receipts.append(row); continue
        amounts = rows.groupby('code').cash_to_raw_close.sum().reindex(codes)
        require(np.isfinite(amounts.to_numpy()).all() and (amounts > 0).all(), 'A211 invalid cash basket')
        cov = history.cov().to_numpy(); sigma = lambda w: float(np.sqrt(max(0., w@cov@w)))
        base_vol = sigma(b); row['base_exante_vol'] = base_vol*np.sqrt(252)
        row['declared_cash_ratios'] = json.dumps(amounts.to_dict(), sort_keys=True)
        for role in ROLES:
            allocation = amounts/amounts.sum() if role == 'information' else pd.Series(1./len(codes), index=codes)
            raw = .8*b
            for code in codes: raw[base.columns.get_loc(code)] += .2*b.sum()*allocation[code]
            vol = sigma(raw); weights = raw*(min(1., base_vol/vol) if vol > 1e-14 else 0.)
            require(weights.min() >= -1e-12 and weights.sum() <= b.sum()+1e-10, 'A211 long-only/gross violation')
            require(sigma(weights) <= base_vol+1e-12, 'A211 risk exceeds Base')
            outputs[role].loc[date] = weights; row[role+'_exante_vol'] = sigma(weights)*np.sqrt(252)
        receipts.append(row)
    return outputs, pd.DataFrame(receipts)


def prepare(request):
    config = request['config']; prepared = aer_actual.prepare(request)
    def panel(name):
        frame = pd.read_parquet(verify_ref(config[name], request['workspace']))
        frame.trade_date = pd.to_datetime(frame.trade_date); return frame.set_index('trade_date')
    active = pd.read_parquet(verify_ref(config['cash_input_ref'], request['workspace']))
    active.formation_date = pd.to_datetime(active.formation_date)
    raw = read_json(verify_ref(config['schedules_ref'], request['workspace']))['schedules']
    schedules = {s['schedule_id']: s for s in raw}; require(len(raw) == len(schedules), 'A211 duplicate schedule definition')
    days = read_json(verify_ref(config['calendar_ref'], request['workspace']))['rows']
    calendar = pd.DatetimeIndex(sorted({pd.Timestamp(d['cal_date']) for d in days if d['is_open']}))
    targets, receipt = generate(prepared['targets'], panel('risk_returns_ref'), panel('observed_ref'), active, schedules, calendar)
    role = config['role']; require(role in ROLES, 'A211 unknown role')
    receipt['role'] = role
    receipt['information_clock'] = 'Own retained announcement and qualified share basis by23:59Shanghai; next known trading session no later than record and strictly beforeex. T+1firstprint; actual credit and immutable vintage unproven.'
    prepared.update(targets=targets[role], details={'decisions': prepared['sessions'], 'receipt': receipt})
    return prepared

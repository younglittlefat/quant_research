"""Retained-vintage fiscal cash decomposition; no IO or account simulation.

Cash is gross CNY per record-date share. Share factors change feature units
only; the ordinary FIRE engine still owns dividends, tax, stock and rights.
"""
import numpy as np
import pandas as pd

from quant_research_signals.fire import bank_selection_features, _inside_bank_allocation
from quant_research_signals.model import require


_DATES = ('record_date', 'ex_date', 'pay_date', 'div_listdate')
_REGULAR = {'0331', '0630', '0930', '1231'}


def _visible_events(rows, day):
    """Collapse only already visible records; never count stages as payouts."""
    groups = {}
    for row in rows:
        if row['publication'] < day:
            groups.setdefault(row['end_date'], []).append(row)
    events = []
    for end, group in sorted(groups.items()):
        event = {'end_date': end, 'publication': max(r['publication'] for r in group)}
        for field in _DATES:
            known = {r[field] for r in group if pd.notna(r[field])}
            require(len(known) <= 1, 'ambiguous effective dates in one bank fiscal event')
            event[field] = next(iter(known)) if known else pd.NaT
        for field in ('cash_div_tax', 'stk_div'):
            amounts = [r[field] for r in group]
            known = set(value for value in amounts if np.isfinite(value))
            event[field] = (next(iter(known)) if len(known) == 1
                            and all(np.isfinite(value) for value in amounts) else np.nan)
        event['cash_reason'] = ('known' if np.isfinite(event['cash_div_tax'])
                                and event['cash_div_tax'] >= 0 else 'unknown_or_conflicting_gross_cash')
        events.append(event)
    return events


def _share_factor(events, lower, day):
    if pd.isna(lower):
        return np.nan
    factor = 1.
    for event in events:
        ex, ratio = event['ex_date'], event['stk_div']
        if pd.isna(ex) and (not np.isfinite(ratio) or ratio != 0):
            return np.nan
        if pd.notna(ex) and lower < ex <= day:
            if not np.isfinite(ratio) or ratio < 0:
                return np.nan
            if ratio > 0:
                listed = event['div_listdate']
                if pd.isna(listed) or listed < ex:
                    return np.nan
                factor *= 1. + ratio
    return factor


def _completed(event, day):
    record, ex, pay = (event[key] for key in ('record_date', 'ex_date', 'pay_date'))
    return (pd.notna(record) and pd.notna(ex) and pd.notna(pay)
            and event['end_date'] <= record < ex <= day and record <= pay <= day)


def _cash_year(events, year, day):
    components = [e for e in events if e['end_date'].year == year
                  and e['end_date'].strftime('%m%d') in _REGULAR]
    if not any(e['end_date'].strftime('%m%d') == '1231' for e in components):
        return np.nan, 'missing_fiscal_year_end', components
    total = 0.
    for event in components:
        if event['cash_reason'] != 'known':
            return np.nan, event['cash_reason'], components
        if not _completed(event, day):
            return np.nan, 'incomplete_fiscal_payment', components
        factor = _share_factor(events, event['record_date'], day)
        if not np.isfinite(factor):
            return np.nan, 'unknown_share_unit', components
        total += event['cash_div_tax']/factor
    return (total, 'known', components) if total > 0 else (np.nan, 'nonpositive_fiscal_cash', components)


def _closure(components, calendar):
    # Publication dates are dates, not intraday timestamps: visibility is
    # strictly next session. A calendar-prefix clamp would invent an anchor.
    threshold = max(max(e['publication'] + pd.Timedelta(days=1),
                        e['ex_date'], e['pay_date']) for e in components)
    if threshold < calendar[0]:
        return pd.NaT
    position = calendar.searchsorted(threshold)
    return calendar[position] if position < len(calendar) else pd.NaT


def _decomposition(events, day, code, calendar, raw_close):
    result = {'fiscal_year': np.nan, 'cash_year': np.nan, 'cash_prior': np.nan,
              'cash_prior2': np.nan, 'cash_growth': np.nan, 'growth_contribution': np.nan,
              'fiscal_yield': np.nan, 'cash_floor_yield': np.nan, 'price_channel': np.nan,
              'cash_restored_discount': np.nan, 'anchor_date': pd.NaT, 'anchor_close': np.nan,
              'cash_restored': np.nan, 'decomposition_reason': 'no_completed_fiscal_year'}
    closed = [e for e in events if e['end_date'].strftime('%m%d') == '1231' and _completed(e, day)]
    if not closed:
        return result
    year = max(e['end_date'].year for e in closed)
    result['fiscal_year'] = year
    if year < day.year-2:
        result['decomposition_reason'] = 'stale_completed_fiscal_year'
        return result
    d1, reason1, _ = _cash_year(events, year, day)
    d0, reason0, prior = _cash_year(events, year-1, day)
    d2, _, _ = _cash_year(events, year-2, day)
    result.update(cash_year=d1, cash_prior=d0, cash_prior2=d2)
    if not np.isfinite(d1) or not np.isfinite(d0):
        result['decomposition_reason'] = reason1 if not np.isfinite(d1) else reason0
        return result
    anchor = _closure(prior, calendar)
    result['anchor_date'] = anchor
    # Exact source-day prices only. No ffill, bfill or first-available lookup.
    p = raw_close.get((day, code), np.nan)
    p0 = raw_close.get((anchor, code), np.nan)
    factor = _share_factor(events, anchor, day)
    p0 = p0/factor
    if not (np.isfinite(p) and p > 0 and np.isfinite(p0) and p0 > 0):
        result['decomposition_reason'] = 'missing_exact_price_or_share_unit'
        return result
    result.update(anchor_close=p0, cash_growth=np.log(d1/d0),
                  growth_contribution=(d1-d0)/p0, fiscal_yield=d1/p,
                  price_channel=-np.log(p/p0), decomposition_reason='known')
    if np.isfinite(d2):
        result['cash_floor_yield'] = min(d1, d0, d2)/p
    restored = 0.
    for event in events:
        ex = event['ex_date']
        if pd.notna(ex) and anchor < ex <= day:
            if event['cash_reason'] != 'known' or not _completed(event, day):
                result['decomposition_reason'] = 'unknown_interval_cash'
                return result
            factor = _share_factor(events, event['record_date'], day)
            if not np.isfinite(factor):
                result['decomposition_reason'] = 'unknown_interval_share_unit'
                return result
            restored += event['cash_div_tax']/factor
    result.update(cash_restored=restored, cash_restored_discount=-np.log((p+restored)/p0))
    return result


def fiscal_dividend_features(values):
    """Prepare fiscal cash and exact price channels, retaining old D1/B2 columns.

    Missing/conflicting cash excludes the bank-year. Date ambiguity is a source
    rejection, since this view supports one real payout per fiscal end date.
    The latest completed December component is a closure proxy, not evidence of
    complete historical publication or absence of later supplemental payouts.
    """
    dividends = values['bank_dividends'].copy()
    required = {'ts_code', 'div_proc', 'ann_date', 'imp_ann_date', 'end_date',
                'cash_div_tax', 'cash_div', 'stk_div', *_DATES}
    require(required <= set(dividends), 'incomplete detailed bank dividend input')
    calendar = pd.DatetimeIndex(values['calendar'])
    prepared = bank_selection_features(values)
    for field in ('ann_date', 'imp_ann_date', 'end_date', *_DATES):
        dividends[field] = pd.to_datetime(dividends[field])
    for field in ('cash_div_tax', 'stk_div'):
        dividends[field] = pd.to_numeric(dividends[field], errors='raise').astype(float)
    require(dividends[['ann_date', 'imp_ann_date', 'end_date']].notna().all(axis=1)[
        dividends.div_proc.eq('实施')].all(), 'implemented dividend lacks publication or fiscal date')
    dividends = dividends.loc[dividends.div_proc.eq('实施')].copy()
    dividends['publication'] = dividends[['ann_date', 'imp_ann_date']].max(axis=1)
    source = {code: group.to_dict('records') for code, group in dividends.groupby('ts_code', sort=False)}
    daily = values['bank_daily']
    raw_close = dict(zip(zip(pd.to_datetime(daily.trade_date), daily.ts_code), daily.close))
    additions = []
    for day, group in prepared['bank_features'].groupby('formation_date', sort=True):
        for code in group.ts_code:
            events = _visible_events(source.get(code, []), day)
            additions.append({'formation_date': day, 'ts_code': code,
                              **_decomposition(events, day, code, calendar, raw_close)})
    features = prepared['bank_features'].merge(pd.DataFrame(additions),
        on=['formation_date', 'ts_code'], how='left', validate='one_to_one', sort=False)
    return {**prepared, 'bank_features': features}


def _valid(frame, *, three_years=False):
    fields = ['cash_growth', 'growth_contribution', 'fiscal_yield', 'anchor_close']
    if three_years:
        fields += ['cash_floor_yield']
    return frame.loc[np.isfinite(frame[fields]).all(axis=1)]


def _growth_score(frame):
    return _valid(frame).cash_growth


def _contribution_score(frame):
    return _valid(frame).growth_contribution


def _uncut_income_score(frame):
    valid = _valid(frame)
    return valid.loc[valid.cash_growth.ge(0), 'fiscal_yield']


def _uncut_discount_score(frame):
    valid = _valid(frame)
    return valid.loc[valid.cash_growth.ge(0) & np.isfinite(valid.cash_restored_discount),
                     'cash_restored_discount']


def _floor_score(frame):
    return _valid(frame, three_years=True).cash_floor_yield


def _level_score(frame):
    return _valid(frame).fiscal_yield


def _floor_level_score(frame):
    return _valid(frame, three_years=True).fiscal_yield


def _top_ten(frame, score):
    ranked = score.rename('score').rename_axis('ts_code').reset_index()
    return ranked.sort_values(['score', 'ts_code'], ascending=[False, True], kind='stable').head(10).ts_code.tolist()


def dividend_growth_banks(values, *, start, end):
    """Rank relative growth of completed fiscal cash; retain negative scores."""
    return _inside_bank_allocation(values, start=start, end=end, budget=.20,
        score_function=_growth_score, selection_function=_top_ten)


def dividend_growth_contribution_banks(values, *, start, end):
    """Rank absolute fiscal cash growth per share-basis-adjusted anchor price."""
    return _inside_bank_allocation(values, start=start, end=end, budget=.20,
        score_function=_contribution_score, selection_function=_top_ten)


def uncut_income_banks(values, *, start, end):
    """Rank income only among banks without a completed fiscal cash cut."""
    return _inside_bank_allocation(values, start=start, end=end, budget=.20,
        score_function=_uncut_income_score, selection_function=_top_ten)


def uncut_discount_banks(values, *, start, end):
    """Stable cash plus cash-restored discount, a joint selection policy."""
    return _inside_bank_allocation(values, start=start, end=end, budget=.20,
        score_function=_uncut_discount_score, selection_function=_top_ten)


def dividend_floor_banks(values, *, start, end):
    """Rank a three-fiscal-year minimum cash floor per current share price."""
    return _inside_bank_allocation(values, start=start, end=end, budget=.20,
        score_function=_floor_score, selection_function=_top_ten)


def level_income_banks(values, *, start, end, three_years=False):
    """Mechanism-removal control; use the floor candidate's set when requested."""
    return _inside_bank_allocation(values, start=start, end=end, budget=.20,
        score_function=_floor_level_score if three_years else _level_score,
        selection_function=_top_ten)

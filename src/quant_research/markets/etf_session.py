"""Explicit price marks and session eligibility. Pure in-memory market inputs."""
import numpy as np
import pandas as pd


def session_quotes(quotes, session):
    if session is None: return quotes, None
    if set(session) != {'clock', 'eligible', 'valuation_open', 'valuation_close'}:
        raise ValueError('Incomplete execution session contract')
    if session['clock'] not in ['first_tradable_print', 'scheduled_0930']:
        raise ValueError('Unknown execution clock')
    eligible = session['eligible']
    for name in ['eligible', 'valuation_open', 'valuation_close']:
        frame = session[name]
        if not isinstance(frame, pd.DataFrame) or not frame.index.equals(quotes['open'].index) or not frame.columns.equals(quotes['open'].columns):
            raise ValueError('Session input axes differ from raw quotes')
    if eligible.isna().any().any() or not all(d == bool for d in eligible.dtypes):
        raise ValueError('Execution eligibility must be explicit boolean; unknown is false')
    projected = {k: v.copy() for k,v in quotes.items()}
    for field in ['open', 'close']:
        marks = session['valuation_'+field]
        raw = quotes[field]
        observed = raw.notna() if field == 'close' else eligible
        if not np.isclose(marks.where(observed), raw.where(observed), equal_nan=True).all():
            raise ValueError('Session valuation changes an observed close or executable price')
        projected[field] = marks.copy()
    projected['pre_close'] = projected['pre_close'].where(
        projected['pre_close'].notna(), session['valuation_open'].where(~eligible))
    # An unavailable opening price uses an independently supplied valuation;
    # it never acquires executable volume through that mark.
    return projected, eligible


def audit_session(result, session):
    if session is None: return {'clock': 'legacy_first_tradable_print', 'certified': False}
    for row in result['order_ledger'].itertuples():
        if row.filled_shares and not session['eligible'].at[pd.Timestamp(row.trade_date), row.ts_code]:
            raise ValueError('Fill outside the frozen execution clock')
    return {'clock': session['clock'], 'eligibility_checked': True,
            'capacity_certified': False}

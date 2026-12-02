"""Pure observed-opening guard shared by the native and service trend accounts."""

from math import isfinite

import pandas as pd

from quant_research.continuity.contracts import require


POLICY = 'trend_observed_open_v1'
DEPTH_LIMITATION = 'opening_first_trade_time_and_available_queue_unverified'

_HALT_FLAGS = ('opening_halt', 'full_session_halt')
_PRICE_FIELDS = ('open', 'observed_open', 'pre_close', 'up_limit', 'down_limit')
_EPSILON = 1e-9


def opening_policy(quotes, dates):
    """Use a first-trade reference and contemporaneous controls for queued orders."""
    require(set((*_HALT_FLAGS, *_PRICE_FIELDS, 'trade_date', 'valuation_only')) <= set(quotes.columns),
            'historical quote table lacks required opening evidence fields')
    sessions = pd.to_datetime(dates)
    labels = pd.to_datetime(quotes.trade_date)
    require(set(sessions) <= set(labels.unique()),
            'historical opening evidence lacks a cohort session')
    evidence = quotes.loc[labels.isin(sessions), [*_HALT_FLAGS, 'valuation_only']]
    require(evidence.notna().all().all() and evidence.valuation_only.eq(evidence.opening_halt).all()
            and (~evidence.full_session_halt | evidence.opening_halt).all(),
            'historical valuation flags disagree with pre-open halt evidence')

    def rejection(quote, side, price):
        halt_status = [quote[field] for field in _HALT_FLAGS]
        if any(pd.isna(value) for value in halt_status):
            return 'opening_halt_status_missing'
        if any(halt_status):
            return 'known_opening_halt'
        opening, observed, previous, upper, lower = (quote[field] for field in _PRICE_FIELDS)
        if not (isfinite(observed) and observed > 0 and abs(observed - opening) <= _EPSILON):
            return 'observed_open_missing_or_mismatch'
        if not (isfinite(upper) and isfinite(lower) and 0 < lower < upper):
            return 'opening_price_band_missing_or_invalid'
        if opening < lower - _EPSILON or opening > upper + _EPSILON:
            return 'observed_open_outside_price_band'
        if not (isfinite(previous) and previous > 0):
            return 'opening_reference_price_missing_or_invalid'
        if abs(opening / previous - 1) >= .095:
            return 'opening_gap_risk_guard'
        if (side == 'buy' and opening >= upper - _EPSILON) or (side == 'sell' and opening <= lower + _EPSILON):
            return 'opening_price_at_directional_limit'
        if price > upper + _EPSILON or price < lower - _EPSILON:
            return 'opening_model_price_outside_band'
        return None

    return rejection

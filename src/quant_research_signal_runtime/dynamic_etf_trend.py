"""Apply a dynamic ETF strategy to one independently funded cohort's formation grid."""
from quant_research_signals.dynamic_etf_trend import select_seats
from quant_research_signal_runtime.trend_provider import declared_close_orders


def form_targets(mechanism, sessions, price, opens, closes, amount, eligible, *, control=False, delay=1):
    """Emit rebalance instructions. An absent channel date means keep share quantities."""
    if delay not in (1, 2):
        raise ValueError('unsupported execution delay')
    if not price.index.is_monotonic_increasing or not price.index.is_unique or not price.columns.is_unique:
        raise ValueError('price panel has invalid labels')
    for frame in (opens, closes, amount, eligible):
        if not frame.index.equals(price.index) or not frame.columns.equals(price.columns):
            raise ValueError('formation panels are not session and instrument aligned')
    positions = price.index.get_indexer(sessions)
    if len(positions) == 0 or positions[0] < 60 or (positions[1:] - positions[:-1] != 1).any():
        raise ValueError('cohort requires a contiguous calendar and 60 warmup sessions')
    channel = mechanism == 'compression_breakout'
    prior = frozenset()
    targets = {}
    for i in positions[:-delay:1 if channel else 5]:
        mask = eligible.iloc[i]
        if mask.hasnans or mask.dtype != bool:
            raise ValueError('expected complete boolean eligibility')
        cols = mask | mask.index.isin(prior)
        frames = [frame.iloc[i-60:i+1, cols.to_numpy()] for frame in (price, opens, closes, amount)]
        selected = select_seats(mechanism, *frames, mask[cols], control=control, prior=prior)
        if not channel or selected != prior:
            targets[price.index[i]] = {c: 1 / len(selected) for c in selected}
        prior = selected
    return targets


def orders_for_close(targets, day, portfolio, raw_close):
    """Size from the observed close and prior wealth. An omitted instruction preserves shares."""
    if day not in targets:
        return []
    return declared_close_orders(targets[day], portfolio['holdings'], portfolio['total_value'],
                                 lambda symbol: raw_close.at[day, symbol])

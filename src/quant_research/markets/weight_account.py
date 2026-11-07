from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

import numpy as np
import pandas as pd

from quant_research.markets.weight_integrity import (
    ExecutionIntegrityError,
    build_execution_contract,
    build_execution_integrity_summary,
    clear_invariant_cache,
    content_identity,
    frame_fingerprint,
    invariant,
    position_coverage_index,
    reconcile_portfolio_accounting,
    reconcile_position_accounting,
    require_indexed_position_coverage,
    require_position_price_coverage,
    validate_target_execution_coverage,
    validate_target_weight_contract,
    validate_noncash_transfers,
)


@dataclass(frozen=True)
class ExecutionPolicy:
    cost_bps: int
    quantity_tolerance: float = 1e-12
    cash_tolerance: float = 1e-9
    sell_before_buy: bool = True
    allow_short: bool = False

    @property
    def cost_rate(self) -> float:
        return self.cost_bps / 10_000.0


@dataclass(frozen=True)
class ExecutionQuote:
    execution_price: float
    limit_check_price: float
    up_limit: float = float("inf")
    down_limit: float = -float("inf")
    is_suspended: bool = False
    adv20: float | None = None


@dataclass
class FrozenOrder:
    order_id: str
    formation_id: str
    formation_date: pd.Timestamp
    initial_execution_date: pd.Timestamp
    symbol: str
    side: str
    requested_quantity: float
    requested_price: float
    requested_notional: float
    remaining_quantity: float
    cumulative_fill_quantity: float = 0.0
    source_order_id: str | None = None
    exchange_event_id: str | None = None

    def __post_init__(self) -> None:
        if self.side not in {"buy", "sell"}:
            raise ValueError(f"unsupported order side: {self.side}")
        if self.side == "buy" and self.requested_quantity <= 0:
            raise ValueError("buy order quantity must be positive")
        if self.side == "sell" and self.requested_quantity >= 0:
            raise ValueError("sell order quantity must be negative")


@dataclass(frozen=True)
class ExecutionResult:
    pending_orders: tuple[FrozenOrder, ...]
    positions: dict[str, float]
    cash: float
    ledger_rows: list[dict[str, Any]]
    fill_notional: float
    cost: float


def _ledger_row(
    order: FrozenOrder,
    *,
    trade_date: pd.Timestamp,
    status: str,
    reason: str,
    quote: ExecutionQuote | None,
    fill_quantity: float = 0.0,
    cost: float = 0.0,
    cancelled_quantity: float = 0.0,
    superseded_by_formation_id: str | None = None,
) -> dict[str, Any]:
    price = quote.execution_price if quote is not None else None
    fill_notional = fill_quantity * price if price is not None else 0.0
    remaining_notional = order.remaining_quantity * price if price is not None else None
    row = {
        "trade_date": pd.Timestamp(trade_date),
        "formation_id": order.formation_id,
        "formation_date": pd.Timestamp(order.formation_date),
        "initial_execution_date": pd.Timestamp(order.initial_execution_date),
        "order_id": order.order_id,
        "ts_code": order.symbol,
        "side": order.side,
        "status": status,
        "reason": reason,
        "requested_quantity": order.requested_quantity,
        "requested_price": order.requested_price,
        "requested_notional": order.requested_notional,
        "fill_quantity": fill_quantity,
        "fill_notional": fill_notional,
        "cumulative_fill_quantity": order.cumulative_fill_quantity,
        "remaining_quantity": order.remaining_quantity,
        "remaining_notional": remaining_notional,
        "cancelled_quantity": cancelled_quantity,
        "superseded_by_formation_id": superseded_by_formation_id,
        "notional": fill_notional,
        "price": price,
        "limit_check_price": quote.limit_check_price if quote is not None else None,
        "cost": cost,
        "adv20": quote.adv20 if quote is not None else None,
    }
    if order.source_order_id is not None:
        row['source_order_id'] = order.source_order_id
        row['exchange_event_id'] = order.exchange_event_id
    return row


@dataclass(frozen=True)
class ShareExchange:
    """One explicitly admitted noncash exchange in adjusted continuous units."""
    event_id: str
    old_symbol: str
    new_symbol: str
    record_date: str
    effective_date: str
    release_date: str
    old_factor: float
    new_factor: float
    ratio: float
    source_sha256: str
    pre_release_old_adjusted_mark: float | None = None

    def __post_init__(self):
        if (not self.event_id or self.old_symbol == self.new_symbol or
                not pd.Timestamp(self.record_date) < pd.Timestamp(self.effective_date) <= pd.Timestamp(self.release_date) or
                any(not math.isfinite(x) or x <= 0 for x in (self.old_factor, self.new_factor, self.ratio)) or
                len(self.source_sha256) != 64 or any(c not in '0123456789abcdef' for c in self.source_sha256) or
                (self.pre_release_old_adjusted_mark is not None and
                 (not math.isfinite(self.pre_release_old_adjusted_mark) or self.pre_release_old_adjusted_mark <= 0))):
            raise ExecutionIntegrityError('SHARE_EXCHANGE_INVALID', 'invalid or unbound exchange event')

    @property
    def unit_ratio(self):
        return self.old_factor * self.ratio / self.new_factor



@dataclass(frozen=True)
class LockedValuationRight:
    """Frozen research unit mapping; no share release or statutory registration claim."""
    event_id: str
    old_symbol: str
    successor_symbol: str
    lock_date: str
    anchor_date: str
    fixed_factor: float
    anchor_raw_close: float
    source_sha256: str

    def __post_init__(self):
        if (not self.event_id or self.old_symbol == self.successor_symbol or
                pd.Timestamp(self.anchor_date) > pd.Timestamp(self.lock_date) or
                any(not math.isfinite(x) or x <= 0 for x in (self.fixed_factor, self.anchor_raw_close)) or
                len(self.source_sha256) != 64 or any(c not in '0123456789abcdef' for c in self.source_sha256)):
            raise ExecutionIntegrityError('LOCKED_VALUATION_INVALID', 'invalid frozen research right')


@dataclass(frozen=True)
class SegregatedCashRight:
    event_id: str
    old_symbol: str
    published: str
    record_date: str
    ex_date: str
    gross_per_raw_share: float
    source_sha256: str

    def __post_init__(self):
        if (not self.event_id or not pd.Timestamp(self.published) <= pd.Timestamp(self.record_date) < pd.Timestamp(self.ex_date) or
                not math.isfinite(self.gross_per_raw_share) or self.gross_per_raw_share < 0 or
                len(self.source_sha256) != 64 or any(c not in '0123456789abcdef' for c in self.source_sha256)):
            raise ExecutionIntegrityError('SEGREGATED_RIGHT_INVALID', 'invalid frozen cash right')


def prepare_locked_valuation(prices, rights=(), raw_quotes=None, cash_rights=()):
    """Derive valuation view only. Keep execution bytes, q coordinate and default exact.

    The view depends only on these inputs. A process derives it once per exact content and the
    engine and the independent audit each receive their own deep copy (EP-2)."""
    rights, cash_rights = tuple(rights), tuple(cash_rights)
    if (not rights or not isinstance(raw_quotes, pd.DataFrame) or
            not {'trade_date', 'ts_code', 'open', 'close'} <= set(raw_quotes)):
        return _derive_locked_valuation(prices, rights, raw_quotes, cash_rights)
    key = (content_identity(prices), rights, content_identity(raw_quotes), cash_rights)
    return invariant('locked_valuation', key,
                     lambda: _derive_locked_valuation(prices, rights, raw_quotes, cash_rights)).copy(deep=True)


def _derive_locked_valuation(prices, rights, raw_quotes, cash_rights):
    rights, cash_rights = tuple(rights), tuple(cash_rights)
    if not rights:
        if raw_quotes is not None or cash_rights:
            raise ExecutionIntegrityError('LOCKED_VALUATION_MISSING', 'cash/quotes require admitted unit mapping')
        return prices
    if (len({e.event_id for e in rights}) != len(rights) or
            len({e.old_symbol for e in rights}) != len(rights) or
            len({e.successor_symbol for e in rights}) != len(rights) or
            {e.old_symbol for e in rights} & {e.successor_symbol for e in rights} or
            len({e.event_id for e in cash_rights}) != len(cash_rights)):
        raise ExecutionIntegrityError('LOCKED_VALUATION_DUPLICATE', 'duplicate or overlapping right')
    mapping = {e.old_symbol:e for e in rights}
    if any(e.old_symbol not in mapping or pd.Timestamp(e.record_date) < pd.Timestamp(mapping[e.old_symbol].lock_date) for e in cash_rights):
        raise ExecutionIntegrityError('SEGREGATED_RIGHT_UNIT_MISSING', 'cash event leaves fixed post-exit units')
    required = {'trade_date','ts_code','open','close'}
    if raw_quotes is None or not required <= set(raw_quotes):
        raise ExecutionIntegrityError('LOCKED_RAW_SOURCE_MISSING', 'explicit unadjusted quote view required')
    raw = raw_quotes.copy(deep=True)
    raw.trade_date = pd.to_datetime(raw.trade_date)
    if (raw.duplicated(['trade_date','ts_code']).any() or
            set(raw.ts_code) != {e.successor_symbol for e in rights} or
            any(not pd.to_numeric(raw[k],errors='coerce').map(lambda x: pd.notna(x) and math.isfinite(x) and x > 0).all() for k in ('open','close'))):
        raise ExecutionIntegrityError('LOCKED_RAW_SOURCE_INVALID', 'missing, duplicate or nonraw positive quote')
    out = prices.copy(deep=True)
    out.trade_date = pd.to_datetime(out.trade_date)
    calendar = pd.DatetimeIndex(sorted(out.trade_date.unique()))
    for name in ('valuation_open_source_date','valuation_close_source_date'):
        out[name] = out.trade_date
    out['valuation_stale_days'] = 0
    positions = []
    updates = {name: [] for name in ('open', 'close', 'valuation_open_source_date',
               'valuation_close_source_date', 'valuation_stale_days', 'is_delisted')}
    for e in rights:
        history = raw.loc[raw.ts_code.eq(e.successor_symbol)].sort_values('trade_date')
        if history.trade_date.lt(pd.Timestamp(e.lock_date)).any():
            raise ExecutionIntegrityError('LOCKED_RAW_SOURCE_CLOCK', 'successor quote predates model lock')
        active = calendar[calendar >= pd.Timestamp(e.lock_date)]
        old_mask = out.ts_code.eq(e.old_symbol)
        rows = out.loc[old_mask].set_index('trade_date')
        if rows.index.has_duplicates or not active.isin(rows.index).all():
            raise ExecutionIntegrityError('LOCKED_VALUATION_ROW_MISSING', 'old valuation row missing')
        # Locate original positions once. Positional writes also preserve a
        # nonunique external index without touching unrelated symbols.
        old_positions = np.flatnonzero(old_mask.to_numpy()).tolist()
        by_date = dict(zip(out.trade_date.iloc[old_positions], old_positions))
        # The successor history is unique per session (checked above) and sorted, so the
        # last print on/before and strictly before each session are located once (EP-3).
        dates = history.trade_date.to_numpy(dtype='datetime64[ns]')
        opens, closes = history.open.to_numpy(), history.close.to_numpy()
        sessions = active.to_numpy(dtype='datetime64[ns]')
        known_at = (np.searchsorted(dates, sessions, side='right')-1).tolist()
        before_at = (np.searchsorted(dates, sessions, side='left')-1).tolist()
        for day, session, k, b in zip(active, sessions, known_at, before_at):
            same = k >= 0 and dates[k] == session
            op = float(opens[k]) if same else (float(closes[b]) if b >= 0 else e.anchor_raw_close)
            cl = float(closes[k]) if k >= 0 else e.anchor_raw_close
            od = day if same else (pd.Timestamp(dates[b]) if b >= 0 else pd.Timestamp(e.anchor_date))
            cd = pd.Timestamp(dates[k]) if k >= 0 else pd.Timestamp(e.anchor_date)
            positions.append(by_date[day])
            for name, value in zip(updates, (e.fixed_factor * op, e.fixed_factor * cl,
                    od, cd, (day-cd).days, False)):
                updates[name].append(value)
    # Same independent daily mark calculation; rights touch disjoint old-symbol rows, so one
    # positional write per column replaces per-right/session writes. Execution rows and the
    # original index/order are otherwise unchanged.
    if positions:
        for name, values in updates.items():
            out.iloc[positions, out.columns.get_loc(name)] = values
    for e in cash_rights:
        for date in (e.record_date,e.ex_date):
            d = pd.Timestamp(date)
            if len(calendar) and calendar[0] <= d <= calendar[-1] and d not in calendar:
                raise ExecutionIntegrityError('SEGREGATED_RIGHT_CLOCK_MISSING', 'record/ex session missing', event_id=e.event_id)
    return out


def _quantities_conserved(h, orders, calendar):
    """Every held symbol: q - q.shift(fill 0) - signed fills - adjustment within 1e-8 on each session.

    One session x symbol matrix per quantity replaces the per-symbol reindexing (EP-3); each
    cell is the same symbol/session value, and a fill sum covers the same rows in the same
    order. A repeated holding row keeps the original per-symbol path and its errors."""
    if h.empty:
        return True
    if h.duplicated(['trade_date', 'ts_code']).any():
        own_orders = dict(tuple(orders.groupby('ts_code', sort=False)))
        no_orders = orders.iloc[:0]
        for symbol,g in h.groupby('ts_code'):
            q = g.set_index('trade_date').shares.reindex(calendar,fill_value=0.)
            fills = own_orders.get(symbol, no_orders).groupby('trade_date').fill_quantity.sum().reindex(calendar,fill_value=0.)
            adjustment = g.set_index('trade_date').position_adjustment.reindex(calendar,fill_value=0.) if 'position_adjustment' in g else 0.
            if not (q-q.shift(fill_value=0.)-fills-adjustment).abs().le(1e-8).all():
                return False
        return True
    held = h.dropna(subset=['ts_code']).set_index(['trade_date', 'ts_code'])
    def matrix(values):
        return values.unstack('ts_code', fill_value=0.).reindex(calendar, fill_value=0.)
    q = matrix(held.shares)
    if orders.empty:
        fills = pd.DataFrame(0., index=q.index, columns=q.columns)
    else:
        fills = matrix(orders.groupby(['trade_date', 'ts_code']).fill_quantity.sum()).reindex(columns=q.columns, fill_value=0.)
    adjustment = matrix(held.position_adjustment) if 'position_adjustment' in h else 0.
    return bool((q-q.shift(fill_value=0.)-fills-adjustment).abs().le(1e-8).all().all())


def audit_locked_valuation(result, prices, rights, raw_quotes, cash_rights):
    """Independent saved-table audit: recompute marks, record units, claims and no fills."""
    valuation = prepare_locked_valuation(prices, rights, raw_quotes, cash_rights)
    h, daily, orders = result['holdings'],result['daily_equity'],result['trade_ledger']
    if h.empty: h=h.reindex(columns=['trade_date','ts_code','shares','market_value','valuation_open_source_date','valuation_close_source_date','valuation_stale_days'])
    if orders.empty: orders=orders.reindex(columns=['trade_date','ts_code','fill_quantity'])
    marked = h.merge(valuation[['trade_date','ts_code','close']],on=['trade_date','ts_code'],validate='many_to_one')
    if len(marked) != len(h) or not (marked.shares*marked.close-marked.market_value).abs().le(1e-5).all():
        raise ExecutionIntegrityError('LOCKED_VALUATION_AUDIT', 'saved stock marks differ')
    fields=['valuation_open_source_date','valuation_close_source_date','valuation_stale_days']
    if not set(fields) <= set(h):
        raise ExecutionIntegrityError('LOCKED_STALE_FLAG_AUDIT', 'saved mark provenance missing')
    expected_flags=h[['trade_date','ts_code']].merge(valuation[['trade_date','ts_code',*fields]],on=['trade_date','ts_code'],validate='many_to_one')
    try: pd.testing.assert_frame_equal(h[fields].reset_index(drop=True),expected_flags[fields].reset_index(drop=True),check_dtype=False)
    except AssertionError as exc: raise ExecutionIntegrityError('LOCKED_STALE_FLAG_AUDIT','saved mark provenance differs') from exc
    by_symbol = {e.old_symbol:e for e in rights}
    order_days, held_days = pd.to_datetime(orders.trade_date), pd.to_datetime(h.trade_date)
    for e in rights:
        invalid = orders.ts_code.isin([e.old_symbol,e.successor_symbol]) & order_days.ge(e.lock_date) & orders.fill_quantity.ne(0)
        if invalid.any():
            raise ExecutionIntegrityError('LOCKED_EXECUTION_AUDIT', 'locked asset traded')
        if 'position_adjustment' in h and h.loc[h.ts_code.isin([e.old_symbol,e.successor_symbol]) & held_days.ge(e.lock_date),'position_adjustment'].fillna(0.).ne(0).any():
            raise ExecutionIntegrityError('LOCKED_QUANTITY_AUDIT', 'locked units cannot be released or adjusted')
    calendar = pd.DatetimeIndex(pd.to_datetime(daily.trade_date))
    expected=[]
    for e in cash_rights:
        if pd.Timestamp(e.ex_date) not in calendar:
            continue  # Engine activates only on an actual current-calendar ex session.
        record = h.loc[h.ts_code.eq(e.old_symbol) & held_days.eq(e.record_date)]
        q = float(record.shares.sum())
        units = q * by_symbol[e.old_symbol].fixed_factor
        for day in calendar[calendar >= pd.Timestamp(e.ex_date)]:
            expected.append({'trade_date':day,'event_id':e.event_id,'old_symbol':e.old_symbol,
                'record_date':pd.Timestamp(e.record_date),'equivalent_units':units,
                'gross_per_raw_share':e.gross_per_raw_share,'amount_cny':units*e.gross_per_raw_share,
                'source_sha256':e.source_sha256})
    columns=['trade_date','event_id','old_symbol','record_date','equivalent_units','gross_per_raw_share','amount_cny','source_sha256']
    claims = result.get('segregated_cash_rights')
    if claims is None: raise ExecutionIntegrityError('SEGREGATED_RIGHT_TABLE_MISSING', 'cash rights table required')
    expected = pd.DataFrame(expected,columns=columns).sort_values('trade_date',kind='mergesort').reset_index(drop=True)
    try:
        pd.testing.assert_frame_equal(claims.reset_index(drop=True),expected,check_dtype=False,rtol=1e-12,atol=1e-8)
    except AssertionError as exc:
        raise ExecutionIntegrityError('SEGREGATED_RIGHT_AUDIT', 'record-date frozen claim differs') from exc
    values = claims.groupby('trade_date').amount_cny.sum().reindex(calendar,fill_value=0.).to_numpy()
    if not pd.Series(daily.segregated_claim_cny.to_numpy()-values).abs().le(1e-5).all():
        raise ExecutionIntegrityError('SEGREGATED_RIGHT_AUDIT', 'daily claim differs')
    # Independently check q conservation, not only marks or the engine receipt.
    if not _quantities_conserved(h, orders, calendar):
        raise ExecutionIntegrityError('LOCKED_QUANTITY_AUDIT','quantity differs from signed fills')
    return {'status':'passed','rights':len(rights),'cash_events':len(cash_rights),'cash_released':0.,
            'valuation_fingerprint':PreparedWeightMarket.identity(valuation)}


def locked_target_coverage(prices, targets, valuation, rights):
    """Retain missing-source guard, but label blocked delisted requests explicitly.

    Coverage depends only on the quote view and the targets: checked once per exact content per
    process (EP-2); each call receives its own copy of the audit rows."""
    frame = valuation if rights else prices
    checked = invariant('target_coverage', (content_identity(frame), content_identity(targets)),
                        lambda: validate_target_execution_coverage(frame, targets, required_fields=('open',)))
    rows = [dict(row) for row in checked['audit_rows']]
    copies = {id(old): new for old, new in zip(checked['audit_rows'], rows)}
    result = {**checked, 'audit_rows': rows, 'missing_rows': [copies[id(row)] for row in checked['missing_rows']]}
    if rights:
        result['locked_request_policy']='valuation_quote_for_sizing_only; explicitly_expired; never_execution_authorization'
        result['execution_forbidden_rights']=[e.__dict__ for e in rights]
    return result

def prepare_share_exchange_prices(prices, share_exchanges=()):
    """Independent old-code rights marks; never suspend incumbent new shares.

    The view depends only on the prices and frozen events: derived once per exact content per
    process and handed out as a deep copy (EP-2)."""
    if not share_exchanges:
        return prices
    share_exchanges = tuple(share_exchanges)
    return invariant('share_exchange_prices', (content_identity(prices), share_exchanges),
                     lambda: _derive_share_exchange_prices(prices, share_exchanges)).copy(deep=True)


def _derive_share_exchange_prices(prices, share_exchanges):
    out = prices.copy(deep=True)
    out.trade_date = pd.to_datetime(out.trade_date)
    # Adding a rights row must not turn absent flags on unrelated symbols into
    # truthy NaN values, or weaken their existing zero-price guard.
    for flag in ('is_suspended', 'is_delisted'):
        out[flag] = out[flag].fillna(False).astype(bool) if flag in out else False
    if len({e.event_id for e in share_exchanges}) != len(share_exchanges) or len({e.old_symbol for e in share_exchanges}) != len(share_exchanges):
        raise ExecutionIntegrityError('SHARE_EXCHANGE_DUPLICATE', 'duplicate exchange event or old symbol')
    for e in share_exchanges:
        dates = pd.DatetimeIndex(out.loc[out.trade_date.ge(e.effective_date), 'trade_date'].unique())
        # Explicit source-bound old rights marks do not manufacture successor
        # quotes or postpone the date at which old buys expire. Default C4
        # continues to require same-day successor quotes from effective_date.
        if e.pre_release_old_adjusted_mark is not None:
            locked_dates = dates[dates < pd.Timestamp(e.release_date)]
            locked = out.trade_date.isin(locked_dates) & out.ts_code.eq(e.old_symbol)
            if (out.loc[locked, 'trade_date'].duplicated().any() or
                    not locked_dates.isin(out.loc[locked, 'trade_date']).all()):
                raise ExecutionIntegrityError('SHARE_EXCHANGE_OLD_MARK_MISSING', 'independent locked rights row required', event_id=e.event_id)
            out.loc[locked, ['open', 'close']] = e.pre_release_old_adjusted_mark
            out.loc[locked, 'is_suspended'] = True
            out.loc[locked, 'is_delisted'] = False
            dates = dates[dates >= pd.Timestamp(e.release_date)]
        new = out.loc[out.trade_date.isin(dates) & out.ts_code.eq(e.new_symbol)].copy()
        if new.trade_date.duplicated().any() or not dates.isin(new.trade_date).all() or any(
                not pd.to_numeric(new[k], errors='coerce').map(lambda v: pd.notna(v) and math.isfinite(v) and v > 0).all() for k in ('open', 'close')):
            raise ExecutionIntegrityError('SHARE_EXCHANGE_MARK_MISSING', 'same-day new share quote required', event_id=e.event_id)
        old = out.trade_date.isin(dates) & out.ts_code.eq(e.old_symbol)
        missing = new.loc[~new.trade_date.isin(out.loc[old, 'trade_date'])].copy()
        missing['ts_code'] = e.old_symbol
        if len(missing): out = pd.concat([out, missing], ignore_index=True)
        old = out.trade_date.isin(dates) & out.ts_code.eq(e.old_symbol)
        mapped = new.set_index('trade_date')
        for field in ('open', 'close'):
            out.loc[old, field] = out.loc[old, 'trade_date'].map(mapped[field]) * e.unit_ratio
        out.loc[old, 'is_suspended'] = True
        out.loc[old, 'is_delisted'] = False
    return out


def _release_share_exchange(e, positions, pending, day, quotes):
    """Consume only currently held units and unfilled sells; no cash movement."""
    if pd.Timestamp(day) < pd.Timestamp(e.release_date):
        raise ExecutionIntegrityError('SHARE_EXCHANGE_NOT_RELEASED', 'incoming shares are still locked', event_id=e.event_id)
    pending = tuple(pending)
    requested = sum(-o.remaining_quantity for o in pending if o.symbol == e.old_symbol and o.side == 'sell')
    if requested > positions.get(e.old_symbol, 0.0) + 1e-10:
        raise ExecutionIntegrityError('SHARE_EXCHANGE_PENDING_EXCEEDS_RIGHTS',
            'incumbent new shares cannot cover an unbacked old sell obligation', event_id=e.event_id)
    quantity = positions.pop(e.old_symbol, 0.0)
    converted = quantity * e.unit_ratio
    positions[e.new_symbol] = positions.get(e.new_symbol, 0.0) + converted
    if positions[e.new_symbol] == 0: positions.pop(e.new_symbol)
    kept, rows = [], []
    for order in pending:
        if order.symbol != e.old_symbol:
            kept.append(order); continue
        remaining = order.remaining_quantity
        rows.extend(_close_orders([order], trade_date=day, quotes=quotes,
                                  status='cancelled', reason='noncash_exchange'))
        rows[-1].update(exchange_event_id=e.event_id, source_order_id=order.order_id)
        if order.side == 'sell' and remaining:
            q = remaining * e.unit_ratio; price = quotes[e.new_symbol].execution_price
            kept.append(FrozenOrder(order.order_id + ':exchange:' + e.event_id,
                order.formation_id, order.formation_date, day, e.new_symbol, 'sell',
                q, price, q * price, q, source_order_id=order.order_id, exchange_event_id=e.event_id))
    transfers = {e.old_symbol: -converted * quotes[e.new_symbol].execution_price,
                 e.new_symbol: converted * quotes[e.new_symbol].execution_price}
    adjustments = {e.old_symbol: -quantity, e.new_symbol: converted}
    return tuple(kept), rows, adjustments, transfers


def _blocked_reason(order: FrozenOrder, quote: ExecutionQuote) -> str | None:
    if quote.is_suspended:
        return "suspended"
    if order.side == "buy" and quote.limit_check_price >= quote.up_limit:
        return "up_limit"
    if order.side == "sell" and quote.limit_check_price <= quote.down_limit:
        return "down_limit"
    return None


def execute_pending_orders(
    orders: Iterable[FrozenOrder],
    quotes: Mapping[str, ExecutionQuote],
    *,
    positions: Mapping[str, float],
    cash: float,
    trade_date: pd.Timestamp,
    policy: ExecutionPolicy,
) -> ExecutionResult:
    """Advance pending orders by one trading day without changing frozen requests."""
    current_positions = defaultdict(float, positions)
    current_cash = float(cash)
    pending: list[FrozenOrder] = []
    ledger_rows: list[dict[str, Any]] = []
    total_fill_notional = 0.0
    total_cost = 0.0
    ordered = list(orders)
    if policy.sell_before_buy:
        ordered.sort(key=lambda order: (order.side == "buy", order.symbol))

    for order in ordered:
        quote = quotes.get(order.symbol)
        if quote is None or not math.isfinite(float(quote.execution_price)):
            ledger_rows.append(
                _ledger_row(
                    order,
                    trade_date=trade_date,
                    status="deferred",
                    reason="missing_price",
                    quote=None,
                )
            )
            pending.append(order)
            continue
        reason = _blocked_reason(order, quote)
        if reason is not None:
            ledger_rows.append(
                _ledger_row(
                    order,
                    trade_date=trade_date,
                    status="deferred",
                    reason=reason,
                    quote=quote,
                )
            )
            pending.append(order)
            continue

        fill_quantity = order.remaining_quantity
        reconciled_position = None
        if fill_quantity < 0 and not policy.allow_short:
            available_quantity = max(float(current_positions.get(order.symbol, 0.0)), 0.0)
            if -fill_quantity > available_quantity + policy.quantity_tolerance:
                # Multiple converted sells can exactly exhaust the aggregate
                # holding while sequential subtraction loses its last bit.
                # Reconcile against this day's opening units and cumulative
                # fills only at the original rejection; never enlarge a
                # tolerance, alter a frozen request, or accept a negative book.
                previous_fills = [row['fill_quantity'] for row in ledger_rows
                                  if row['ts_code'] == order.symbol and row['fill_quantity']]
                remainder = float(positions.get(order.symbol, 0.0)) + math.fsum(
                    [*previous_fills, fill_quantity])
                if not previous_fills or not remainder >= 0.0:
                    raise ExecutionIntegrityError(
                        "UNDECLARED_SHORT_POSITION",
                        "sell order exceeds the available long position",
                        trade_date=pd.Timestamp(trade_date).strftime("%Y-%m-%d"),
                        symbol=order.symbol,
                        requested_sell_quantity=-float(fill_quantity),
                        available_quantity=available_quantity,
                    )
                reconciled_position = remainder
        if fill_quantity > 0:
            affordable = max(current_cash, 0.0) / (
                quote.execution_price * (1.0 + policy.cost_rate)
            )
            fill_quantity = min(fill_quantity, affordable)
        if abs(fill_quantity) <= policy.quantity_tolerance:
            ledger_rows.append(
                _ledger_row(
                    order,
                    trade_date=trade_date,
                    status="deferred",
                    reason="cash_constraint",
                    quote=quote,
                )
            )
            pending.append(order)
            continue

        fill_notional = fill_quantity * quote.execution_price
        cost = abs(fill_notional) * policy.cost_rate
        # Division can round an all-cash buy upward by a few representable
        # quantities. Reduce that fill, rather than allowing extra borrowing.
        debit = fill_notional + cost
        if (fill_quantity > 0 and debit - current_cash > policy.cash_tolerance
                and debit - current_cash <= 4 * max(math.ulp(debit), math.ulp(current_cash))):
            for _ in range(4):
                fill_quantity = math.nextafter(fill_quantity, 0.0)
                fill_notional = fill_quantity * quote.execution_price
                cost = abs(fill_notional) * policy.cost_rate
                if fill_notional + cost <= current_cash:
                    break
        if reconciled_position is None:
            current_positions[order.symbol] += fill_quantity
        else:
            current_positions[order.symbol] = reconciled_position
        if abs(current_positions[order.symbol]) <= policy.quantity_tolerance:
            current_positions.pop(order.symbol, None)
        current_cash -= fill_notional + cost
        order.cumulative_fill_quantity += fill_quantity
        order.remaining_quantity -= fill_quantity
        if abs(order.remaining_quantity) <= policy.quantity_tolerance:
            order.remaining_quantity = 0.0
        if current_cash < -policy.cash_tolerance:
            raise RuntimeError(
                f"cash constraint violated on {pd.Timestamp(trade_date):%Y-%m-%d}: "
                f"{current_cash}"
            )
        if current_cash < 0:
            current_cash = 0.0
        completed = order.remaining_quantity == 0.0
        ledger_rows.append(
            _ledger_row(
                order,
                trade_date=trade_date,
                status="filled" if completed else "partially_filled",
                reason="rebalance" if completed else "cash_constraint",
                quote=quote,
                fill_quantity=fill_quantity,
                cost=cost,
            )
        )
        if not completed:
            pending.append(order)
        total_fill_notional += abs(fill_notional)
        total_cost += cost

    return ExecutionResult(
        pending_orders=tuple(pending),
        positions=dict(current_positions),
        cash=current_cash,
        ledger_rows=ledger_rows,
        fill_notional=total_fill_notional,
        cost=total_cost,
    )


def _close_orders(
    orders: Iterable[FrozenOrder],
    *,
    trade_date: pd.Timestamp,
    quotes: Mapping[str, ExecutionQuote],
    status: str,
    reason: str,
    superseded_by_formation_id: str | None = None,
) -> list[dict[str, Any]]:
    rows = []
    for order in orders:
        cancelled = order.remaining_quantity
        order.remaining_quantity = 0.0
        rows.append(
            _ledger_row(
                order,
                trade_date=trade_date,
                status=status,
                reason=reason,
                quote=quotes.get(order.symbol),
                cancelled_quantity=cancelled,
                superseded_by_formation_id=superseded_by_formation_id,
            )
        )
    return rows


def supersede_pending_orders(
    orders: Iterable[FrozenOrder],
    *,
    superseded_by_formation_id: str,
    trade_date: pd.Timestamp,
    quotes: Mapping[str, ExecutionQuote],
) -> list[dict[str, Any]]:
    return _close_orders(
        orders,
        trade_date=trade_date,
        quotes=quotes,
        status="superseded",
        reason="new_formation",
        superseded_by_formation_id=superseded_by_formation_id,
    )


def expire_pending_orders(
    orders: Iterable[FrozenOrder],
    *,
    trade_date: pd.Timestamp,
    quotes: Mapping[str, ExecutionQuote],
) -> list[dict[str, Any]]:
    return _close_orders(
        orders,
        trade_date=trade_date,
        quotes=quotes,
        status="expired",
        reason="sample_end",
    )


def validate_one_shot_ledger(
    trades: pd.DataFrame,
    *,
    cash_values: Iterable[float],
) -> dict[str, Any]:
    """Audit frozen requests, quantity conservation, ordering, closure, and cash."""
    required = {
        "trade_date",
        "formation_id",
        "formation_date",
        "order_id",
        "side",
        "status",
        "requested_quantity",
        "requested_notional",
        "fill_quantity",
        "fill_notional",
        "cumulative_fill_quantity",
        "remaining_quantity",
        "remaining_notional",
        "cancelled_quantity",
    }
    missing = sorted(required.difference(trades.columns))
    cash_numbers = pd.to_numeric(pd.Series(list(cash_values), dtype=float), errors="coerce")
    checks = {
        "required_fields": not missing,
        "frozen_requested_quantity": False,
        "frozen_requested_notional": False,
        "formation_identity_stable": False,
        "cumulative_fill_matches": False,
        "quantity_conservation": False,
        "fill_notional_matches": False,
        "remaining_notional_matches": False,
        "sell_before_buy": False,
        "terminal_orders_closed": False,
        "cash_nonnegative": bool(not cash_numbers.empty and cash_numbers.min() >= -1e-12),
    }
    if missing or trades.empty:
        return {"status": "failed", "checks": checks, "missing_fields": missing}

    order_keys = ["order_id"]
    execution_keys = ["trade_date"]
    if "method_id" in trades:
        order_keys.insert(0, "method_id")
        execution_keys.insert(0, "method_id")
    grouped = trades.groupby(order_keys, sort=False)
    checks["frozen_requested_quantity"] = bool(
        grouped["requested_quantity"].nunique(dropna=False).le(1).all()
    )
    checks["frozen_requested_notional"] = bool(
        grouped["requested_notional"].nunique(dropna=False).le(1).all()
    )
    checks["formation_identity_stable"] = bool(
        grouped["formation_id"].nunique(dropna=False).le(1).all()
        and grouped["formation_date"].nunique(dropna=False).le(1).all()
    )
    cumulative_matches = []
    conservation = []
    fill_notional_matches = []
    remaining_notional_matches = []
    terminal_open_order_count = 0
    terminal_statuses = {"superseded", "expired", "cancelled"}
    # Row values by position; each order's rows in original order (EP-3). Same per-row
    # arithmetic and tolerances as the former row-by-row iteration.
    column = {name: trades[name].tolist() for name in (
        "fill_quantity", "cumulative_fill_quantity", "cancelled_quantity", "status",
        "remaining_quantity", "requested_quantity", "fill_notional", "remaining_notional")}
    prices = trades["price"].tolist() if "price" in trades else [None] * len(trades)
    for rows in grouped.indices.values():
        cumulative_fill = 0.0
        for i in rows:
            fill_quantity = float(column["fill_quantity"][i])
            cumulative_fill += fill_quantity
            cumulative_matches.append(
                math.isclose(
                    float(column["cumulative_fill_quantity"][i]),
                    cumulative_fill,
                    rel_tol=1e-12,
                    abs_tol=1e-10,
                )
            )
            accounted = cumulative_fill + float(
                column["cancelled_quantity"][i]
                if column["status"][i] in terminal_statuses
                else column["remaining_quantity"][i]
            )
            conservation.append(
                math.isclose(
                    float(column["requested_quantity"][i]),
                    accounted,
                    rel_tol=1e-12,
                    abs_tol=1e-10,
                )
            )
            price = prices[i]
            if pd.isna(price):
                fill_notional_matches.append(
                    abs(fill_quantity) <= 1e-14
                    and abs(float(column["fill_notional"][i])) <= 1e-14
                )
                remaining_notional_matches.append(pd.isna(column["remaining_notional"][i]))
            else:
                fill_notional_matches.append(
                    math.isclose(
                        float(column["fill_notional"][i]),
                        fill_quantity * float(price),
                        rel_tol=1e-12,
                        abs_tol=1e-10,
                    )
                )
                remaining_notional_matches.append(
                    math.isclose(
                        float(column["remaining_notional"][i]),
                        float(column["remaining_quantity"][i]) * float(price),
                        rel_tol=1e-12,
                        abs_tol=1e-10,
                    )
                )
        if abs(float(column["remaining_quantity"][rows[-1]])) > 1e-10:
            terminal_open_order_count += 1
    checks["cumulative_fill_matches"] = all(cumulative_matches)
    checks["quantity_conservation"] = all(conservation)
    checks["fill_notional_matches"] = all(fill_notional_matches)
    checks["remaining_notional_matches"] = all(remaining_notional_matches)
    checks["terminal_orders_closed"] = terminal_open_order_count == 0

    sell_before_buy = True
    fills = trades[pd.to_numeric(trades["fill_quantity"], errors="coerce").ne(0)]
    for _, group in fills.groupby(execution_keys, sort=False):
        sides = list(group["side"].astype(str))
        if "sell" in sides and "buy" in sides:
            sell_before_buy = sell_before_buy and max(
                index for index, side in enumerate(sides) if side == "sell"
            ) < min(index for index, side in enumerate(sides) if side == "buy")
    checks["sell_before_buy"] = bool(sell_before_buy)
    return {
        "status": "passed" if all(checks.values()) else "failed",
        "checks": checks,
        "missing_fields": missing,
        "order_count": grouped.ngroups,
        "ledger_row_count": len(trades),
        "terminal_open_order_count": terminal_open_order_count,
    }


_LEGACY_LEDGER_COLUMNS = [
    "trade_date",
    "formation_id",
    "formation_date",
    "initial_execution_date",
    "order_id",
    "ts_code",
    "side",
    "status",
    "reason",
    "requested_quantity",
    "requested_price",
    "requested_notional",
    "fill_quantity",
    "fill_notional",
    "cumulative_fill_quantity",
    "remaining_quantity",
    "remaining_notional",
    "cancelled_quantity",
    "superseded_by_formation_id",
    "notional",
    "price",
    "cost",
    "adv20",
]


def _quotes_for_rows(rows: pd.DataFrame) -> dict[str, ExecutionQuote]:
    # Column lists hold the same scalars row iteration yields; absent fields keep their defaults (EP-3).
    def column(name, default):
        return rows[name].tolist() if name in rows.columns else [default] * len(rows)
    quotes = {}
    for symbol, opening, up, down, suspended, adv in zip(
            rows.index, rows['open'].tolist(), column('up_limit', float('inf')),
            column('down_limit', -float('inf')), column('is_suspended', False), column('adv20', 0.0)):
        price = float(opening)
        quotes[str(symbol)] = ExecutionQuote(
            execution_price=price,
            limit_check_price=price,
            up_limit=float(up),
            down_limit=float(down),
            is_suspended=bool(suspended),
            adv20=float(adv),
        )
    return quotes


_PROVENANCE = ('valuation_open_source_date', 'valuation_close_source_date', 'valuation_stale_days')


class _SessionRows(Mapping):
    """``{session: rows.set_index('ts_code')}`` over the trading days, each built on first use.

    The rows of a session are those its groupby group holds, in the same order (EP-3)."""

    def __init__(self, price):
        self._price = price
        self._positions = {pd.Timestamp(day): rows for day, rows in price.groupby('trade_date').indices.items()}
        self._rows = {}

    def __getitem__(self, day):
        if day not in self._rows:
            self._rows[day] = self._price.take(self._positions[day]).set_index('ts_code')
        return self._rows[day]

    def __iter__(self):
        return iter(sorted(self._positions))

    def __len__(self):
        return len(self._positions)


class PreparedWeightMarket:
    """Private source copy and reusable day lookups; never contains account state."""

    def __init__(self, prices: pd.DataFrame):
        self.fingerprint = self.identity(prices)
        self._price = prices.copy(deep=True)
        self._price['trade_date'] = pd.to_datetime(self._price['trade_date'])
        self.calendar = pd.DatetimeIndex(sorted(self._price.trade_date.unique()))
        self._days = _SessionRows(self._price)
        self._quotes = {}
        self._marks = {}
        self._coverage = {}
        self._provenance = {}
        self._delisted = {}

    @staticmethod
    def identity(prices):
        return content_identity(prices)

    def check(self, prices):
        if self.identity(prices) != self.fingerprint:
            raise ValueError('Prepared market differs from requested prices')

    def day(self, day):
        rows = self._days[day]
        if day not in self._quotes:
            self._quotes[day] = MappingProxyType(_quotes_for_rows(rows))
        return rows, self._quotes[day], self.marks(day)

    # Session lookups read once and reused by every account (EP-3); values are the session's own.
    def marks(self, day):
        """The session's open/close marks, without execution quotes a valuation view never uses."""
        if day not in self._marks:
            rows = self._days[day]
            self._marks[day] = (MappingProxyType(rows.open.to_dict()), MappingProxyType(rows.close.to_dict()))
        return self._marks[day]

    def coverage(self, day):
        if day not in self._coverage:
            self._coverage[day] = position_coverage_index(self._days[day], ('open', 'close'))
        return self._coverage[day]

    def provenance(self, day):
        """Symbol -> (open source date, close source date, stale days) for this session."""
        if day not in self._provenance:
            rows = self._days[day]
            # Same values; a source date equal to the session shares one Timestamp object.
            columns = [[day if value == day else value for value in rows[name].tolist()] for name in _PROVENANCE[:2]]
            self._provenance[day] = MappingProxyType(
                dict(zip(rows.index, zip(*columns, rows[_PROVENANCE[2]].tolist()))))
        return self._provenance[day]

    def delisted(self, day, symbol):
        """``bool(rows.loc[symbol].get('is_delisted', False))`` for this session."""
        if day not in self._delisted:
            rows = self._days[day]
            self._delisted[day] = MappingProxyType(rows['is_delisted'].to_dict()) if 'is_delisted' in rows else None
        flags = self._delisted[day]
        return bool(flags[symbol]) if flags is not None else False


def _valuation_market(valuation):
    """The locked valuation view's session lookups, built once per exact view (EP-2)."""
    return invariant('valuation_market', content_identity(valuation), lambda: PreparedWeightMarket(valuation))


def simulate_weight_target_portfolio(
    prices: pd.DataFrame,
    targets: pd.DataFrame,
    *,
    cost_bps: int,
    declared_aum: float = 1.0,
    lane_id: str = "shared_one_shot",
    return_integrity: bool = False,
    allow_implicit_cash: bool = True,
    execution_lag: int = 1,
    prepared: PreparedWeightMarket | None = None,
    share_exchanges: Iterable[ShareExchange] = (),
    valuation_rights: Iterable[LockedValuationRight] = (),
    valuation_quotes: pd.DataFrame | None = None,
    segregated_cash_rights: Iterable[SegregatedCashRight] = (),
) -> (
    tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]
    | tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]
):
    """Simulate formation weights with fail-closed target and valuation coverage."""
    share_exchanges = tuple(share_exchanges)
    valuation_rights, segregated_cash_rights = tuple(valuation_rights), tuple(segregated_cash_rights)
    if {s for e in share_exchanges for s in (e.old_symbol,e.new_symbol)} & {s for e in valuation_rights for s in (e.old_symbol,e.successor_symbol)}:
        raise ExecutionIntegrityError("RIGHTS_POLICY_OVERLAP", "cannot release locked valuation units")
    if share_exchanges:
        prices = prepare_share_exchange_prices(prices, share_exchanges)
        # An explicit prepared lookup must match these admitted rights marks.
    if prepared is None:
        prepared = PreparedWeightMarket(prices)
    else:
        prepared.check(prices)
    price = prepared._price
    valuation = prepare_locked_valuation(price, valuation_rights, valuation_quotes, segregated_cash_rights)
    valuation_market = _valuation_market(valuation) if valuation_rights else prepared
    target = targets.copy()
    target["formation_date"] = pd.to_datetime(target["formation_date"])
    if not isinstance(execution_lag, int) or execution_lag < 1:
        raise ValueError('execution_lag must be a positive number of exchange sessions')
    if not math.isfinite(float(declared_aum)) or declared_aum <= 0:
        raise ExecutionIntegrityError(
            "DECLARED_AUM_INVALID",
            "declared_aum must be positive and finite",
            declared_aum=declared_aum,
        )
    validate_target_weight_contract(
        target,
        allow_short=False,
        allow_leverage=False,
        allow_implicit_cash=allow_implicit_cash,
    )
    target_coverage = locked_target_coverage(price,target,valuation,valuation_rights)
    calendar = prepared.calendar
    target_by_execution = {}
    for formation, group in target.groupby("formation_date"):
        index = calendar.searchsorted(formation, side='right') + execution_lag - 1
        if index < len(calendar):
            target_by_execution[calendar[index]] = (
                pd.Timestamp(formation),
                dict(zip(group["ts_code"], group["target_weight"], strict=True)),
            )

    positions: dict[str, float] = defaultdict(float)
    cash = float(declared_aum)
    pending: tuple[FrozenOrder, ...] = ()
    daily_rows = []
    holding_rows = []
    trade_rows = []
    reconciliation_rows = []
    position_reconciliation_rows = []
    prior_nav = float(declared_aum)
    policy = ExecutionPolicy(cost_bps=cost_bps)
    requested_delta_count = 0
    created_order_count = 0
    valuation_coverage_min = 1.0
    applied_exchanges = set()
    noncash_rows = []
    frozen_record_units, active_claims, cash_right_rows = {}, {}, []
    rights_map = {e.old_symbol:e for e in valuation_rights}
    def locked(symbol, day):
        return any(symbol in (e.old_symbol,e.successor_symbol) and day >= pd.Timestamp(e.lock_date) for e in valuation_rights)

    for day_value in calendar:
        day = pd.Timestamp(day_value)
        rows, quotes, _ = prepared.day(day)
        open_marks, close_marks = valuation_market.marks(day)
        claim_accrual = 0.0
        for e in segregated_cash_rights:
            if day == pd.Timestamp(e.ex_date):
                if e.event_id not in frozen_record_units:
                    if pd.Timestamp(e.record_date) >= calendar[0]:
                        raise ExecutionIntegrityError("SEGREGATED_RECORD_MISSING", "record quantity not frozen")
                    frozen_record_units[e.event_id] = 0.0  # Explicit independent cash-start, no prior holder.
                amount = frozen_record_units[e.event_id] * e.gross_per_raw_share
                active_claims[e.event_id] = amount
                claim_accrual += amount
        segregated_value = sum(active_claims.values())
        positions_before_day = dict(positions)
        adjustments, transfers = defaultdict(float), defaultdict(float)
        for event in share_exchanges:
            if day < pd.Timestamp(event.effective_date): continue
            retained = []
            for order in pending:
                if order.symbol == event.old_symbol and order.side == 'buy':
                    trade_rows.extend(_close_orders([order], trade_date=day, quotes=quotes,
                                      status='expired', reason='old_share_exchange'))
                else: retained.append(order)
            pending = tuple(retained)
            if day >= pd.Timestamp(event.release_date) and event.event_id not in applied_exchanges:
                pending, exchange_orders, aq, tv = _release_share_exchange(event, positions, pending, day, quotes)
                trade_rows.extend(exchange_orders)
                applied_exchanges.add(event.event_id)
                for symbol, quantity in aq.items(): adjustments[symbol] += quantity
                for symbol, value in tv.items():
                    transfers[symbol] += value
                    noncash_rows.append({'trade_date': day, 'ts_code': symbol,
                        'event_id': event.event_id, 'position_adjustment': aq[symbol],
                        'noncash_transfer_cny': value, 'cash_delta': 0.0})
        open_coverage = require_indexed_position_coverage(
            valuation_market.coverage(day),
            positions,
            price_field="open",
            trade_date=day,
        )
        valuation_coverage_min = min(
            valuation_coverage_min,
            float(open_coverage["coverage"]),
        )
        open_nav = cash + segregated_value + sum(
            quantity * float(open_marks[symbol])
            for symbol, quantity in positions.items()
        )
        if day in target_by_execution:
            formation_date, target_weights = target_by_execution[day]
            formation_id = f"formation_{formation_date:%Y%m%d}"
            trade_rows.extend(
                supersede_pending_orders(
                    pending,
                    superseded_by_formation_id=formation_id,
                    trade_date=day,
                    quotes=quotes,
                )
            )
            pending = ()
            for symbol in positions:
                target_weights.setdefault(symbol, 0.0)
            raw_orders = []
            for symbol, target_weight in target_weights.items():
                if any(symbol == e.old_symbol and day >= pd.Timestamp(e.effective_date) and formation_date >= pd.Timestamp(e.effective_date) for e in share_exchanges) and target_weight != 0:
                    raise ExecutionIntegrityError('SHARE_EXCHANGE_OLD_TARGET', 'cannot buy old shares after record date', symbol=symbol)
                if symbol not in rows.index:
                    raise ExecutionIntegrityError(
                        "TARGET_SYMBOL_MISSING_EXECUTION_PANEL",
                        "target symbol disappeared after preflight",
                        trade_date=day.strftime("%Y-%m-%d"),
                        symbol=str(symbol),
                        target_weight=float(target_weight),
                    )
                open_price = float(open_marks[symbol])
                # A formally delisted security can be conservatively marked at
                # zero recovery. Worthless units remain in the position book;
                # there is no fictitious sale or cash credit.
                if open_price == 0 and prepared.delisted(day, symbol) and float(target_weight) == 0:
                    continue
                quantity = (
                    float(target_weight) * open_nav / open_price
                    - positions.get(symbol, 0.0)
                )
                if abs(quantity) > 1e-14:
                    raw_orders.append((symbol, quantity, open_price))
            requested_delta_count += len(raw_orders)
            expected_sell_cash = sum(
                -quantity * open_price * (1.0 - policy.cost_rate)
                for symbol, quantity, open_price in raw_orders
                if quantity < 0 and not locked(symbol, day)
            )
            buy_cash_required = sum(
                quantity * open_price * (1.0 + policy.cost_rate)
                for _, quantity, open_price in raw_orders
                if quantity > 0
            )
            buy_scale = (
                min(1.0, max(cash + expected_sell_cash, 0.0) / buy_cash_required)
                if buy_cash_required > 0
                else 1.0
            )
            created = []
            for symbol, raw_quantity, open_price in raw_orders:
                quantity = raw_quantity * buy_scale if raw_quantity > 0 else raw_quantity
                if valuation_rights and (locked(symbol,day) or (raw_quantity > 0 and buy_scale == 0)):
                    quantity = raw_quantity  # Keep an explicit request; no fictitious sell funding.
                if abs(quantity) <= 1e-14:
                    raise ExecutionIntegrityError(
                        "ORPHAN_TARGET_DELTA",
                        "non-zero target delta did not produce an order",
                        trade_date=day.strftime("%Y-%m-%d"),
                        symbol=str(symbol),
                        requested_delta=float(raw_quantity),
                        buy_scale=float(buy_scale),
                    )
                side = "buy" if quantity > 0 else "sell"
                created.append(
                    FrozenOrder(
                        order_id=f"{formation_id}:{symbol}:{side}",
                        formation_id=formation_id,
                        formation_date=formation_date,
                        initial_execution_date=day,
                        symbol=str(symbol),
                        side=side,
                        requested_quantity=quantity,
                        requested_price=open_price,
                        requested_notional=quantity * open_price,
                        remaining_quantity=quantity,
                    )
                )
            pending = tuple(created)
            created_order_count += len(created)

        if share_exchanges:
            kept = []
            for order in pending:
                if order.side == 'buy' and any(order.symbol == e.old_symbol and day >= pd.Timestamp(e.effective_date) for e in share_exchanges):
                    trade_rows.extend(_close_orders([order], trade_date=day, quotes=quotes,
                                      status='expired', reason='old_share_exchange'))
                else: kept.append(order)
            pending = tuple(kept)

        if valuation_rights:
            retained=[]
            for order in pending:
                if locked(order.symbol,day):
                    trade_rows.extend(_close_orders([order],trade_date=day,quotes=quotes,status="expired",reason="locked_valuation_right"))
                else: retained.append(order)
            pending=tuple(retained)

        turnover = 0.0
        total_cost = 0.0
        cash_before_execution = cash
        positions_before_execution = positions_before_day if share_exchanges else dict(positions)
        signed_fill_notional = 0.0
        daily_fill_quantities: dict[str, float] = defaultdict(float)
        if pending:
            result = execute_pending_orders(
                pending,
                quotes,
                positions=positions,
                cash=cash,
                trade_date=day,
                policy=policy,
            )
            pending = result.pending_orders
            positions = result.positions
            cash = result.cash
            trade_rows.extend(result.ledger_rows)
            signed_fill_notional = sum(
                float(row["fill_notional"]) for row in result.ledger_rows
            )
            for row in result.ledger_rows:
                daily_fill_quantities[str(row["ts_code"])] += float(row["fill_quantity"])
            turnover = result.fill_notional / max(open_nav, 1e-12)
            total_cost = result.cost

        close_coverage = require_indexed_position_coverage(
            valuation_market.coverage(day),
            positions,
            price_field="close",
            trade_date=day,
        )
        valuation_coverage_min = min(
            valuation_coverage_min,
            float(close_coverage["coverage"]),
        )
        close_values = {
            symbol: quantity * float(close_marks[symbol])
            for symbol, quantity in positions.items()
            if abs(quantity) > 1e-14
        }
        nav = cash + sum(close_values.values()) + segregated_value
        for e in segregated_cash_rights:
            if day == pd.Timestamp(e.record_date):
                frozen_record_units[e.event_id] = positions.get(e.old_symbol,0.) * rights_map[e.old_symbol].fixed_factor
            if e.event_id in active_claims:
                cash_right_rows.append({"trade_date":day,"event_id":e.event_id,"old_symbol":e.old_symbol,
                    "record_date":pd.Timestamp(e.record_date),"equivalent_units":frozen_record_units[e.event_id],
                    "gross_per_raw_share":e.gross_per_raw_share,"amount_cny":active_claims[e.event_id],"source_sha256":e.source_sha256})
        for symbol in sorted(
            set(positions_before_execution) | set(positions) | set(daily_fill_quantities)
        ):
            position_reconciliation_rows.append(
                {
                    "trade_date": day,
                    "ts_code": symbol,
                    "position_before": positions_before_execution.get(symbol, 0.0),
                    "fill_quantity": daily_fill_quantities.get(symbol, 0.0),
                    "position_after": positions.get(symbol, 0.0),
                    **({'position_adjustment': adjustments[symbol]} if share_exchanges else {}),
                }
            )
        reconciliation_rows.append(
            {
                "trade_date": day,
                "cash_before": cash_before_execution,
                "signed_fill_notional": signed_fill_notional,
                "cost": total_cost,
                "cash_after": cash,
                "market_value": sum(close_values.values()),
                "reported_nav": nav,
                **({"receivables":segregated_value} if valuation_rights else {}),
            }
        )
        daily_rows.append(
            {
                "trade_date": day,
                "nav": nav / declared_aum,
                "daily_return": nav / prior_nav - 1.0 if prior_nav else 0.0,
                "turnover": turnover,
                "cost": total_cost,
                "cash_weight": cash / nav if nav else 0.0,
                **({"segregated_claim_cny":segregated_value,"segregated_claim_accrual_cny":claim_accrual} if valuation_rights else {}),
            }
        )
        total_exposure = sum(close_values.values()) / nav if nav else 0.0
        provenance = valuation_market.provenance(day) if valuation_rights else None
        for symbol in (sorted(set(close_values) | set(transfers)) if share_exchanges else close_values):
            value = close_values.get(symbol, 0.0)
            holding_rows.append(
                {
                    "trade_date": day,
                    "ts_code": symbol,
                    "shares": positions.get(symbol, 0.0),
                    "market_value": value,
                    "weight": value / nav if nav else 0.0,
                    "total_exposure": total_exposure,
                    **(dict(zip(_PROVENANCE, provenance[symbol])) if valuation_rights else {}),
                    **({'position_adjustment': adjustments[symbol], 'noncash_transfer_cny': transfers[symbol]} if share_exchanges else {}),
                }
            )
        prior_nav = nav

    if pending and len(calendar):
        day = pd.Timestamp(calendar[-1])
        trade_rows.extend(
            expire_pending_orders(pending, trade_date=day, quotes=prepared.day(day)[1])
        )

    trades = pd.DataFrame(trade_rows)
    if not trades.empty:
        trades = trades[_LEGACY_LEDGER_COLUMNS + ([c for c in ('source_order_id', 'exchange_event_id') if c in trades] if share_exchanges else [])]
    daily = pd.DataFrame(daily_rows)
    holdings = pd.DataFrame(holding_rows)
    reconciliation, accounting_audit = reconcile_portfolio_accounting(
        pd.DataFrame(reconciliation_rows)
    )
    if position_reconciliation_rows:
        position_reconciliation, position_audit = reconcile_position_accounting(
            pd.DataFrame(position_reconciliation_rows)
        )
    else:
        position_reconciliation = pd.DataFrame()
        position_audit = {"status": "not_applicable", "row_count": 0}
    if trades.empty and requested_delta_count == 0:
        order_audit: dict[str, Any] = {
            "status": "not_applicable",
            "order_count": 0,
            "ledger_row_count": 0,
        }
    else:
        order_audit = validate_one_shot_ledger(trades, cash_values=daily["cash_weight"])
    if created_order_count != requested_delta_count:
        order_audit = {
            **order_audit,
            "status": "failed",
            "orphan_target_delta_count": requested_delta_count - created_order_count,
        }
    compact_target_coverage = {
        key: value
        for key, value in target_coverage.items()
        if key not in {"audit_rows", "missing_rows"}
    }
    execution_contract = build_execution_contract(
        lane_id=lane_id,
        asset_class="equity_or_etf",
        execution_engine_name="quant_research.weight_account",
        execution_engine_version="3",
        formation_clock="formation_date",
        execution_clock=f"formation_plus_{execution_lag}_exchange_sessions_open",
        valuation_clock="close",
        calendar_id="price_panel_trade_dates",
        target_schema_version="formation_weight.v1",
        required_price_fields=("open", "close"),
        missing_execution_price_policy="fail",
        missing_valuation_price_policy="fail",
        cash_policy="target_plus_cost_rounding_and_blocked_orders",
        lot_policy="fractional_compatibility",
        corporate_action_policy=("adjusted_total_return_units; explicit noncash share exchanges; independent locked rights marks; other source lifecycle policies unchanged and unverified" if share_exchanges else "adjusted_total_return_units; documented suspension marks; formally delisted zero recovery"),
        source_watermarks=({'share_exchanges': [{k:v for k,v in e.__dict__.items()
            if k != 'pre_release_old_adjusted_mark' or v is not None} for e in share_exchanges]} if share_exchanges else None),
        cost_model={"cost_bps": int(cost_bps)},
        intended_symbols=target["ts_code"].astype(str).tolist(),
        execution_panel_fingerprint=frame_fingerprint(
            price,
            columns=("trade_date", "ts_code", "open"),
        ),
        valuation_panel_fingerprint=frame_fingerprint(
            price,
            columns=("trade_date", "ts_code", "close"),
        ),
    )
    if valuation_rights:
        from quant_research.markets.weight_integrity import canonical_payload_hash
        execution_contract["source_watermarks"]["locked_valuation"] = {"rights":[e.__dict__ for e in valuation_rights],
            "cash_rights":[e.__dict__ for e in segregated_cash_rights],"raw_quote_fingerprint":PreparedWeightMarket.identity(valuation_quotes),
            "valuation_view_fingerprint":PreparedWeightMarket.identity(valuation),"execution_view_fingerprint":PreparedWeightMarket.identity(price),
            "cash_policy":"segregated_pretax_record_units_no_release"}
        execution_contract["valuation_panel_fingerprint"] = frame_fingerprint(valuation,columns=("trade_date","ts_code","close"))
        execution_contract["corporate_action_policy"] += "; frozen research units; independent locked valuation; segregated pretax rights"
        execution_contract["contract_hash"] = canonical_payload_hash({k:v for k,v in execution_contract.items() if k != "contract_hash"})
    integrity = build_execution_integrity_summary(
        execution_contract=execution_contract,
        target_coverage=compact_target_coverage,
        valuation_coverage_min=valuation_coverage_min,
        order_audit=order_audit,
        accounting_audit=accounting_audit,
        position_audit=position_audit,
    )
    integrity["execution_contract"] = execution_contract
    integrity["reconciliation_row_count"] = len(reconciliation)
    integrity["position_reconciliation_row_count"] = len(position_reconciliation)
    if share_exchanges:
        integrity['noncash_transfers'] = noncash_rows
        integrity['noncash_transfer_audit'] = validate_noncash_transfers(pd.DataFrame(noncash_rows))
    if valuation_rights:
        columns=["trade_date","event_id","old_symbol","record_date","equivalent_units","gross_per_raw_share","amount_cny","source_sha256"]
        claims=pd.DataFrame(cash_right_rows,columns=columns)
        integrity["locked_valuation_audit"] = audit_locked_valuation({"daily_equity":daily,"holdings":holdings,"trade_ledger":trades,"segregated_cash_rights":claims},price,valuation_rights,valuation_quotes,segregated_cash_rights)
        integrity["segregated_cash_rights"] = claims
    if integrity["status"] != "passed":
        raise ExecutionIntegrityError(
            "EXECUTION_INTEGRITY_SUMMARY_FAILED",
            "one-shot execution failed its integrity summary",
            blockers=integrity["blockers"],
        )
    if return_integrity:
        return daily, holdings, trades, integrity
    return daily, holdings, trades

"""Independent frozen event-to-book checks; never replaces cash/source audits."""
import json
import numpy as np
import pandas as pd

from .audit import _equal
from .experiment import EvidenceError
from ..markets.share_exchange import SUPPORTED_EXCHANGES, StockShareExchange601989


def audit_weight_shared_successor(result, prices, events):
    """Reconstruct many-to-one releases independently from pre-release holdings.

    Holdings store aggregate adjustments per symbol/day. Assigning one event ID
    to that aggregate loses the second incoming right. Reconstruct event pairs,
    then compare their sums with every saved quantity and value adjustment.
    """
    from ..markets.weight_integrity import validate_noncash_transfers

    def require(ok, message, **context):
        if not ok:
            raise EvidenceError('accounting', message, **context)

    require(not {e.old_symbol for e in events} & {e.new_symbol for e in events},
            'chained exchanges need a separate chronological entitlement audit')
    days = pd.DatetimeIndex(pd.to_datetime(result['daily_equity'].trade_date))
    held, orders = result['holdings'], result['trade_ledger']
    quantity = held.pivot(index='trade_date', columns='ts_code', values='shares').reindex(days).fillna(0.)
    fills = orders.groupby(['trade_date', 'ts_code']).fill_quantity.sum()
    openings = prices.set_index(['trade_date', 'ts_code']).open
    expected_q, expected_value, pairs = {}, {}, []
    for event in events:
        day = pd.Timestamp(event.release_date)
        if day not in days:
            continue
        prior = quantity.get(event.old_symbol, pd.Series(0., index=days)).shift(1, fill_value=0.).loc[day]
        require(prior >= 0 and np.isfinite(prior), 'invalid pre-release entitlement', event_id=event.event_id)
        if prior == 0:
            continue
        converted = prior*event.unit_ratio
        value = converted*float(openings.loc[day, event.new_symbol])
        for symbol, units, amount in ((event.old_symbol, -prior, -value), (event.new_symbol, converted, value)):
            key = day, symbol
            expected_q[key] = expected_q.get(key, 0.) + units
            expected_value[key] = expected_value.get(key, 0.) + amount
            pairs.append({'trade_date': day, 'event_id': event.event_id, 'ts_code': symbol,
                          'position_adjustment': units, 'noncash_transfer_cny': amount, 'cash_delta': 0.})
    symbols = set(held.ts_code) | set(orders.ts_code) | {s for _, s in expected_q}
    if held.empty or held.duplicated(['trade_date', 'ts_code']).any() or not days.is_unique:
        _per_symbol_transitions(symbols, quantity, fills, held, days, expected_q, expected_value, require)
        return validate_noncash_transfers(pd.DataFrame(pairs))
    # Session x symbol columns built once (EP-3); each check compares the same per-symbol
    # session vectors as before, in the same symbol order.
    zeros = np.zeros(len(days))
    traded = fills.unstack('ts_code', fill_value=0.).reindex(days, fill_value=0.) if len(fills) else None
    saved = held.set_index(['trade_date', 'ts_code'])[['position_adjustment', 'noncash_transfer_cny']]
    saved_q = saved.position_adjustment.unstack('ts_code').reindex(days)
    saved_value = saved.noncash_transfer_cny.unstack('ts_code').reindex(days)
    position = {day: i for i, day in enumerate(days)}
    expected_units, expected_amounts = {}, {}
    for (day, symbol), units in expected_q.items():
        expected_units.setdefault(symbol, zeros.copy())[position[day]] = units
    for (day, symbol), amount in expected_value.items():
        expected_amounts.setdefault(symbol, zeros.copy())[position[day]] = amount
    for symbol in symbols:
        q = quantity[symbol].to_numpy() if symbol in quantity else zeros
        trade = traded[symbol].to_numpy() if traded is not None and symbol in traded else zeros
        expected = expected_units.get(symbol, zeros)
        actual = saved_q[symbol].fillna(0.).to_numpy() if symbol in saved_q else zeros
        moved = q - np.concatenate(([0.], q[:-1])) - trade
        require(np.allclose(actual, expected, rtol=1e-12, atol=1e-8) and
                np.allclose(moved, expected, rtol=1e-12, atol=1e-8),
                'noncash position transition differs', symbol=symbol)
        value = saved_value[symbol].fillna(0.).to_numpy() if symbol in saved_value else zeros
        require(np.allclose(value, expected_amounts.get(symbol, zeros), rtol=0, atol=1e-5),
                'noncash value attribution differs', symbol=symbol)
    return validate_noncash_transfers(pd.DataFrame(pairs))


def _per_symbol_transitions(symbols, quantity, fills, held, days, expected_q, expected_value, require):
    """The original per-symbol form, kept for repeated holding rows or sessions."""
    for symbol in symbols:
        q = quantity.get(symbol, pd.Series(0., index=days))
        trade = (fills.xs(symbol, level='ts_code').reindex(days, fill_value=0.)
                 if symbol in fills.index.get_level_values('ts_code') else pd.Series(0., index=days))
        saved = held.loc[held.ts_code.eq(symbol)].set_index('trade_date').reindex(days)
        expected = pd.Series([expected_q.get((d, symbol), 0.) for d in days], index=days)
        actual = saved.position_adjustment.fillna(0.)
        require(np.allclose(actual, expected, rtol=1e-12, atol=1e-8) and
                np.allclose(q-q.shift(1, fill_value=0.)-trade, expected, rtol=1e-12, atol=1e-8),
                'noncash position transition differs', symbol=symbol)
        values = pd.Series([expected_value.get((d, symbol), 0.) for d in days], index=days)
        require(np.allclose(saved.noncash_transfer_cny.fillna(0.), values, rtol=0, atol=1e-5),
                'noncash value attribution differs', symbol=symbol)


def _stock_record_acquired(result, market, event, q, require):
    """Independent residual FIFO for the six frozen Stock accounts only.

    Fully closed historical lots are not record-date entitlements. Bonus-share
    history, a nonzero live basis or overlapping outstanding old dividends are
    unsupported here; this does not generalize tax allocation or action lots.
    """
    positions = result['positions']
    before = positions[(positions.ts_code == event.old_code) &
                       (positions.trade_date <= event.record_date)]
    require(before.position_adjustment.eq(0).all(), 'stock old action-lot history unsupported')
    orders = result['orders']
    fills = orders[(orders.ts_code == event.old_code) &
                   (orders.trade_date <= event.record_date) & orders.fill_quantity.ne(0)]
    require(fills.trade_date.is_monotonic_increasing, 'stock old fills reordered')
    lots = []
    for row in fills.itertuples():
        amount = row.fill_quantity
        require(np.isfinite(amount) and int(amount) == amount, 'stock old noninteger fill')
        if amount > 0:
            lots.append([pd.Timestamp(row.trade_date), int(amount)])
        else:
            remaining = -int(amount)
            for lot in lots:
                taken = min(remaining, lot[1])
                lot[1] -= taken
                remaining -= taken
            require(remaining == 0, 'stock old sale exceeds acquired FIFO inventory')
    lots = [lot for lot in lots if lot[1] > 0]
    require(len(lots) == 1 and lots[0][1] == q, 'stock record residual lot or quantity differs')
    acquired = lots[0][0]
    for action in market.actions:
        if (action['ts_code'] == event.old_code and
                acquired <= action['record_date'] <= event.record_date and
                any(action[name] for name in ('cash_per_share', 'share_ratio', 'taxable_bonus_per_share'))):
            # This narrow protocol only admits the evidenced zero-basis/no
            # payable residual. Do not infer that payment cancels its tax basis.
            require(False, 'stock live old dividend/tax entitlement unsupported')
    return acquired


def audit_share_exchange(result, market, event):
    if type(event) not in SUPPORTED_EXCHANGES:
        raise ValueError('EXCHANGE_EVENT_UNSUPPORTED')
    event.validate()
    residuals = []

    def require(condition, reason):
        if not condition:
            raise EvidenceError('share_exchange', reason)

    def eq(a, b, reason, tolerance=1e-6):
        if np.ndim(a) > 0 and np.ndim(b) == 0:
            b = np.full(np.shape(a), b)
        residuals.append(_equal(a, b, layer='share_exchange', reason=reason, tolerance=tolerance))

    p, orders = result['positions'], result['orders']
    daily = result['daily_equity'].set_index('trade_date')
    ledger = result['share_exchange_ledger']
    key = 'RIGHTS:' + event.event_id
    old = p[(p.trade_date == event.record_date) & p.ts_code.eq(event.old_code)]
    raw_quantity = old.position_after.sum()
    require(np.isfinite(raw_quantity) and raw_quantity >= 0 and int(raw_quantity) == raw_quantity,
            'record quantity is not a nonnegative integer')
    q = int(raw_quantity)
    numerator = q * event.ratio_numerator
    floor, remainder = divmod(numerator, event.ratio_denominator)
    k = floor + int(event.endpoint == 'ceil' and remainder > 0)
    require(not orders.ts_code.eq(key).any(), 'noncash rights traded')
    require(not result['targets'].get('ts_code', pd.Series(dtype=str)).eq(key).any(),
            'rights entered target universe')
    require(not result['corporate_actions'].get('event_id', pd.Series(dtype=str)).eq(event.event_id).any(),
            'exchange mixed into original dividend source ledger')
    require(not orders[(orders.ts_code == event.old_code) &
                       (orders.trade_date >= event.effective_date)].fill_quantity.ne(0).any(),
            'old securities traded after effective date')
    if q == 0:
        require(ledger.empty and not p.ts_code.eq(key).any(), 'empty event created rights')
        eq(daily.rights_market_value_cny, 0, 'empty event noncash value')
        eq(daily.security_market_value_cny, daily.market_value_cny, 'empty event securities total')
        eq(daily.security_exposure, daily.market_value_cny/daily.nav_cny, 'empty event security exposure', 1e-12)
        eq(result['accounting'].noncash_transfer_net_cny, 0, 'empty event transfer')
        return dict(status='passed', checks=len(residuals), old_quantity=0, selected_units=0,
                    scope='no record exposure/rights; complete cash/source audits still required')
    require(k > 0, 'zero integer endpoint unsupported')
    require(len(old) == 1, 'ambiguous record position')
    require(not ledger.empty, 'missing share exchange ledger')
    require(set(ledger.event_id) == {event.event_id} and set(ledger.endpoint) == {event.endpoint},
            'wrong event or endpoint')
    require(set(ledger.old_code) == {event.old_code} and set(ledger.new_code) == {event.new_code}
            and set(ledger.rights_code) == {key}, 'wrong exchange instrument identity')
    require(set(ledger.protocol_sha) == {event.protocol_sha} and set(ledger.source_sha) == {event.source_sha},
            'wrong protocol or source identity')
    for column, expected in [('record_old_quantity', q), ('numerator', numerator),
                             ('denominator', event.ratio_denominator), ('remainder', remainder),
                             ('selected_integer_units', k), ('cash_delta', 0.),
                             ('fee_cny', 0.), ('dividend_cny', 0.), ('taxable_per_share', 0.)]:
        eq(ledger[column], expected, column, 0)
    eq(ledger.noncash_transfer_net_cny, 0, 'transfer nets to zero')
    # This narrow audit requires positive events to span all three frozen clocks.
    for phase, day in [('capture', event.record_date), ('lock', event.effective_date),
                       ('release', event.release_date)]:
        rows = ledger[ledger.phase.eq(phase)]
        require(len(rows) == 1 and rows.trade_date.iloc[0] == day, 'missing or wrong ' + phase + ' clock')
    if type(event) is StockShareExchange601989:
        acquired = _stock_record_acquired(result, market, event, q, require)
    else:
        bought = orders[(orders.ts_code == event.old_code) &
                        (orders.trade_date <= event.record_date) & orders.fill_quantity.gt(0)]
        require(len(bought) == 1, 'historical old acquisition ancestry unsupported')
        acquired = bought.trade_date.iloc[0]
    available = market.next_session(acquired)
    require(set(pd.to_datetime(ledger.acquired)) == {acquired}, 'acquired ancestry changed')
    require(set(pd.to_datetime(ledger.original_available)) == {available}, 'original availability changed')
    require(set(pd.to_datetime(ledger.released_available)) == {max(available, event.release_date)},
            'released availability changed')
    rights = p[p.ts_code.eq(key)].set_index('trade_date')
    expected_days = market.calendar[(market.calendar >= event.effective_date) &
                                    (market.calendar <= event.release_date)]
    require(list(rights.index) == list(expected_days), 'rights missing/duplicated locked session')
    expected_phases = [(event.record_date, 'capture')] + [
        (day, 'lock' if day == event.effective_date else 'release' if day == event.release_date else 'locked_carry')
        for day in expected_days]
    require(list(zip(ledger.trade_date, ledger.phase)) == expected_phases, 'extra/missing/reordered ledger phase')
    parsed_transfers = {}
    for index, line in ledger.iterrows():
        # Decode independently; legacy dict/Arrow null-expanded objects are not
        # accepted as current format. No values or unknown sides may be dropped.
        require(isinstance(line.noncash_transfers, str), 'transfer must be canonical JSON string')
        def pairs(items):
            value = {}
            for code, amount in items:
                if code in value:
                    raise ValueError('duplicate transfer key')
                value[code] = amount
            return value
        try:
            transfers = json.loads(line.noncash_transfers, object_pairs_hook=pairs)
            require(isinstance(transfers, dict), 'transfer JSON must be an object')
            require(all(code in (event.old_code, event.new_code, key) for code in transfers),
                    'unknown transfer key')
            require(all(type(amount) in (int, float) and np.isfinite(amount)
                        for amount in transfers.values()), 'invalid transfer value')
            require(line.noncash_transfers == json.dumps(transfers, sort_keys=True,
                    separators=(',', ':'), allow_nan=False), 'noncanonical transfer JSON')
        except (ValueError, TypeError, OverflowError) as exc:
            raise EvidenceError('share_exchange', 'invalid transfer JSON') from exc
        expected_sides = ({event.old_code, key} if line.phase == 'lock' else
                          {event.new_code, key} if line.phase == 'release' else set())
        require(set(transfers) == expected_sides, 'wrong transfer sides')
        eq(sum(transfers.values()), line.noncash_transfer_net_cny, 'JSON transfer net')
        parsed_transfers[index] = transfers
    previous_price = None
    for day in expected_days:
        r = rights.loc[day]
        lines = ledger[(ledger.trade_date == day) & ~ledger.phase.eq('capture')]
        require(len(lines) == 1, 'missing/duplicate daily rights audit row')
        line = lines.iloc[0]
        raw = market.quote(day, event.new_code)['close']
        require(np.isfinite(raw) and raw > 0, 'missing same-session successor raw close')
        before = 0 if day == event.effective_date else k
        after = 0 if day == event.release_date else k
        transfer = k * raw if day == event.effective_date else -k * raw if day == event.release_date else 0.
        for value, expected, reason in [
                (r.position_before, before, 'rights opening quantity'),
                (r.position_after, after, 'rights closing quantity'),
                (r.fill_quantity, 0, 'rights fill'),
                (r.position_adjustment, after-before, 'rights adjustment'),
                (line.rights_before, before, 'ledger opening rights'),
                (line.rights_after, after, 'ledger closing rights'),
                (line.rights_adjustment, after-before, 'ledger quantity bridge')]:
            eq(value, expected, reason, 0)
        eq(r.valuation_price, raw, 'same-session actual raw mark')
        eq(r.market_value, after * raw, 'rights value')
        eq(r.noncash_transfer_cny, transfer, 'rights signed transfer')
        eq(r.pnl_contribution_cny, 0. if previous_price is None else k * (raw-previous_price),
           'rights mark-only contribution')
        previous_price = raw
        eq(line.raw_new_close, raw, 'ledger raw close')
        eq(line.rights_market_value, after * raw, 'ledger marked value')
        expected_transfers = ({event.old_code: -k * raw, key: k * raw} if day == event.effective_date
                             else {key: -k * raw, event.new_code: k * raw} if day == event.release_date else {})
        transfers = parsed_transfers[lines.index[0]]
        require(set(transfers) == set(expected_transfers), 'wrong transfer sides')
        for code, value in expected_transfers.items():
            eq(transfers[code], value, 'independent signed transfer')
        eq(line.old_share_adjustment, -q if day == event.effective_date else 0, 'old removal', 0)
        eq(line.new_share_adjustment, k if day == event.release_date else 0, 'new release', 0)
        eq(daily.loc[day].rights_market_value_cny, after * raw, 'daily noncash asset')
        eq(daily.loc[day].security_exposure,
           daily.loc[day].security_market_value_cny / daily.loc[day].nav_cny, 'security-only exposure', 1e-12)
    lock = p[(p.trade_date == event.effective_date) & p.ts_code.eq(event.old_code)]
    require(len(lock) == 1, 'missing/duplicate old removal')
    lock = lock.iloc[0]
    lock_raw = market.quote(event.effective_date, event.new_code)['close']
    eq(lock.position_adjustment, -q, 'old quantity removed', 0)
    eq(lock.noncash_transfer_cny, -k * lock_raw, 'old signed transfer')
    eq(lock.pnl_contribution_cny, k * lock_raw-q * float(old.valuation_price.iloc[0]),
       'lock valuation step retained')
    release = p[(p.trade_date == event.release_date) & p.ts_code.eq(event.new_code)]
    require(len(release) == 1, 'missing/duplicate released security')
    release = release.iloc[0]
    eq(release.position_adjustment, k, 'released real quantity', 0)
    eq(release.noncash_transfer_cny, k * market.quote(event.release_date, event.new_code)['close'],
       'new signed transfer')
    for day, rows in p.groupby('trade_date'):
        eq(rows.noncash_transfer_cny.sum(), 0, 'positions signed transfer sum')
        securities = rows[~rows.ts_code.eq(key)].market_value.sum()
        eq(daily.loc[day].security_market_value_cny, securities, 'security-only asset total')
        eq(daily.loc[day].market_value_cny, securities+rows[rows.ts_code.eq(key)].market_value.sum(),
           'all assets retained')
    return dict(status='passed', checks=len(residuals), max_residual=max(residuals, default=0.),
                old_quantity=q, selected_units=k, endpoint=event.endpoint,
                scope='independent fixed event/actual record fills/raw quotes/rights clocks/quantity/value/attribution; full cash/source audits separately required')

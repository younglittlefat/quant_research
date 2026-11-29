"""Frozen integer research exchanges with independently documented clocks.

Only the quantity endpoint is selectable. Locked rights use same-day successor
raw close as research NAV; neither that valuation nor rounding is broker fact.
"""
from dataclasses import dataclass
from typing import ClassVar
import json

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ShareExchange601989:
    endpoint: str = 'floor'
    event_id: ClassVar[str] = '601989_20250904'
    old_code: ClassVar[str] = '601989.SH'
    new_code: ClassVar[str] = '600150.SH'
    record_date: ClassVar[pd.Timestamp] = pd.Timestamp('2025-09-04')
    effective_date: ClassVar[pd.Timestamp] = pd.Timestamp('2025-09-05')
    release_date: ClassVar[pd.Timestamp] = pd.Timestamp('2025-09-16')
    ratio_numerator: ClassVar[int] = 1339
    ratio_denominator: ClassVar[int] = 10000
    protocol_sha: ClassVar[str] = '87d77e94148cbf465de22a12a0cec0c636032b0a9c894d13183b66854be7420b'
    source_sha: ClassVar[str] = '90d0b5ff7fab215833288a4bd0498071f85e2dc363eeddddc58cca777d11590c'

    def validate(self):
        if self.endpoint not in ('floor', 'ceil'):
            raise ValueError('EXCHANGE_ENDPOINT_UNSUPPORTED')
        if (self.ratio_numerator, self.ratio_denominator) != (1339, 10000):
            raise ValueError('EXCHANGE_FROZEN_RATIO_REQUIRED')
        if (self.record_date, self.effective_date, self.release_date) != (
                pd.Timestamp('2025-09-04'), pd.Timestamp('2025-09-05'), pd.Timestamp('2025-09-16')):
            raise ValueError('EXCHANGE_FROZEN_CLOCK_REQUIRED')
        if (self.event_id, self.old_code, self.new_code, self.protocol_sha, self.source_sha) != (
                '601989_20250904', '601989.SH', '600150.SH',
                '87d77e94148cbf465de22a12a0cec0c636032b0a9c894d13183b66854be7420b',
                '90d0b5ff7fab215833288a4bd0498071f85e2dc363eeddddc58cca777d11590c'):
            raise ValueError('EXCHANGE_FROZEN_SOURCE_IDENTITY_REQUIRED')


@dataclass(frozen=True)
class StockShareExchange601989(ShareExchange601989):
    """Same official event, independently frozen integer Stock contract.

    Only the endpoint is selectable. This is not permission to apply FIRE's
    mandate or to support another security, tax lot model or corporate event.
    """
    protocol_sha: ClassVar[str] = 'c8125ae5e3695dfcce65448becdd930ebbaf2bbfedaae0f2b236e7fbf0208908'

    def validate(self):
        if self.endpoint not in ('floor', 'ceil'):
            raise ValueError('EXCHANGE_ENDPOINT_UNSUPPORTED')
        if (self.ratio_numerator, self.ratio_denominator) != (1339, 10000):
            raise ValueError('EXCHANGE_FROZEN_RATIO_REQUIRED')
        if (self.record_date, self.effective_date, self.release_date) != (
                pd.Timestamp('2025-09-04'), pd.Timestamp('2025-09-05'), pd.Timestamp('2025-09-16')):
            raise ValueError('EXCHANGE_FROZEN_CLOCK_REQUIRED')
        if (self.event_id, self.old_code, self.new_code, self.protocol_sha, self.source_sha) != (
                '601989_20250904', '601989.SH', '600150.SH',
                'c8125ae5e3695dfcce65448becdd930ebbaf2bbfedaae0f2b236e7fbf0208908',
                '90d0b5ff7fab215833288a4bd0498071f85e2dc363eeddddc58cca777d11590c'):
            raise ValueError('EXCHANGE_FROZEN_SOURCE_IDENTITY_REQUIRED')


@dataclass(frozen=True)
class ShareExchange002013(ShareExchange601989):
    """FIRE73's unrestricted SZSE to SSE interpretation, with a separately frozen protocol."""

    event_id: ClassVar[str] = '002013_20230316'
    old_code: ClassVar[str] = '002013.SZ'
    new_code: ClassVar[str] = '600372.SH'
    record_date: ClassVar[pd.Timestamp] = pd.Timestamp('2023-03-16')
    effective_date: ClassVar[pd.Timestamp] = pd.Timestamp('2023-03-17')
    release_date: ClassVar[pd.Timestamp] = pd.Timestamp('2023-04-19')
    ratio_numerator: ClassVar[int] = 6647
    protocol_sha: ClassVar[str] = 'bcca32c18d3b9a95aac8ddb919da92efc38a558aa56346e0cc455ae267ff438c'
    source_sha: ClassVar[str] = 'fca85b941e7b20cc442e0c49a77cb1da209888c8a1c6b5803fe651047c050621'

    def validate(self):
        if self.endpoint not in ('floor', 'ceil'):
            raise ValueError('EXCHANGE_ENDPOINT_UNSUPPORTED')
        if (self.record_date, self.effective_date, self.release_date) != (
                pd.Timestamp('2023-03-16'), pd.Timestamp('2023-03-17'), pd.Timestamp('2023-04-19')):
            raise ValueError('EXCHANGE_FROZEN_CLOCK_REQUIRED')
        if (self.ratio_numerator, self.ratio_denominator) != (6647, 10000):
            raise ValueError('EXCHANGE_FROZEN_RATIO_REQUIRED')
        if (self.event_id, self.old_code, self.new_code, self.protocol_sha, self.source_sha) != (
                '002013_20230316', '002013.SZ', '600372.SH',
                'bcca32c18d3b9a95aac8ddb919da92efc38a558aa56346e0cc455ae267ff438c',
                'fca85b941e7b20cc442e0c49a77cb1da209888c8a1c6b5803fe651047c050621'):
            raise ValueError('EXCHANGE_FROZEN_SOURCE_IDENTITY_REQUIRED')


SUPPORTED_EXCHANGES = (ShareExchange601989, StockShareExchange601989, ShareExchange002013)


LEDGER_COLUMNS = (
    'trade_date event_id phase old_code new_code rights_code endpoint record_old_quantity '
    'selected_integer_units numerator denominator remainder acquired original_available '
    'released_available taxable_per_share rights_before rights_adjustment rights_after '
    'raw_new_close rights_market_value old_share_adjustment new_share_adjustment '
    'noncash_transfers noncash_transfer_net_cny cash_delta fee_cny dividend_cny protocol_sha source_sha'
).split()


class ShareExchangeState:
    def __init__(self, event, market):
        if type(event) not in SUPPORTED_EXCHANGES:
            raise ValueError('EXCHANGE_EVENT_UNSUPPORTED')
        event.validate()
        self.event, self.market = event, market
        self.key = 'RIGHTS:' + event.event_id
        self.captured = None
        self.units = self.units_before = 0
        self.previous_mark = self.phase = None
        self.locked = self.released = False
        self.ledger = []

    def guard(self, lots, events):
        book = [lot for lot in lots[self.event.old_code] if lot.quantity > 0]
        if len(book) > 1:
            raise ValueError('EXCHANGE_MULTIPLE_LOTS_UNSUPPORTED')
        if any(lot.taxable_per_share != 0 for lot in book):
            raise ValueError('EXCHANGE_NONZERO_TAX_BASIS_UNSUPPORTED')
        for action in events.values():
            if (action['ts_code'] == self.event.old_code and not action['paid']
                    and sum(q for _, q in action['record_lots'])
                    and any(action[k] for k in ('cash_per_share', 'share_ratio', 'taxable_bonus_per_share'))):
                raise ValueError('EXCHANGE_PENDING_ENTITLEMENT_UNSUPPORTED')
        return book

    def capture(self, day, lots, events):
        if day != self.event.record_date:
            return
        book = self.guard(lots, events)
        if not book:
            self.captured = {'quantity': 0, 'selected_units': 0}
            return
        lot = book[0]
        q = int(lot.quantity)
        if q != lot.quantity:
            raise ValueError('EXCHANGE_NONINTEGER_OLD_QUANTITY')
        numerator = q * self.event.ratio_numerator
        floor, rem = divmod(numerator, self.event.ratio_denominator)
        k = floor + int(self.event.endpoint == 'ceil' and rem > 0)
        if k == 0:
            raise ValueError('EXCHANGE_ZERO_SELECTED_UNITS_UNSUPPORTED')
        self.captured = dict(quantity=q, selected_units=k, numerator=numerator,
                             remainder=rem, acquired=lot.acquired, available=lot.available,
                             taxable_per_share=lot.taxable_per_share, lot_type=type(lot))
        self.ledger.append(self.row(day, 'capture', 0, 0, 0, 0., {}))

    def raw_mark(self, day):
        if self.event.new_code not in self.market.codes:
            raise ValueError('EXCHANGE_NEW_INSTRUMENT_MISSING')
        value = float(self.market.quote(day, self.event.new_code)['close'])
        if not np.isfinite(value) or value <= 0:
            raise ValueError('EXCHANGE_SAME_DAY_RAW_CLOSE_MISSING')
        return value

    def open(self, day, lots, events, adjustments):
        event = self.event
        self.units_before, self.phase = self.units, None
        transfers = {}
        if day == event.effective_date:
            if self.captured is None:
                if any(lot.quantity > 0 for lot in lots[event.old_code]):
                    raise ValueError('EXCHANGE_RECORD_NOT_CAPTURED')
                self.captured = {'quantity': 0, 'selected_units': 0}
            if self.captured['quantity']:
                book = self.guard(lots, events)
                if len(book) != 1 or book[0].quantity != self.captured['quantity']:
                    raise ValueError('EXCHANGE_RECORDED_LOT_CHANGED')
                mark = self.raw_mark(day)
                q, self.units = self.captured['quantity'], self.captured['selected_units']
                book[0].quantity = 0
                adjustments[event.old_code] -= q
                self.phase, self.locked = 'lock', True
                transfers = {event.old_code: -self.units * mark, self.key: self.units * mark}
        if self.captured and self.captured['quantity']:
            if day > event.effective_date and not self.locked:
                raise ValueError('EXCHANGE_EFFECTIVE_SESSION_MISSING')
            if day > event.release_date and not self.released:
                raise ValueError('EXCHANGE_RELEASE_SESSION_MISSING')
        if event.effective_date < day < event.release_date and self.units:
            self.raw_mark(day)
        if day == event.release_date and self.captured and self.captured['quantity']:
            mark = self.raw_mark(day)
            k = self.units
            if k != self.captured['selected_units']:
                raise ValueError('EXCHANGE_RELEASE_QUANTITY_CHANGED')
            lots[event.new_code].append(self.captured['lot_type'](
                event.new_code, k, self.captured['acquired'],
                max(self.captured['available'], event.release_date), self.captured['taxable_per_share']))
            adjustments[event.new_code] += k
            self.units, self.released, self.phase = 0, True, 'release'
            transfers = {self.key: -k * mark, event.new_code: k * mark}
        return transfers

    def row(self, day, phase, before, after, adjustment, mark, transfers):
        c, event = self.captured or {}, self.event
        return dict(trade_date=day, event_id=event.event_id, phase=phase,
                    old_code=event.old_code, new_code=event.new_code, rights_code=self.key,
                    endpoint=event.endpoint, record_old_quantity=c.get('quantity', 0),
                    selected_integer_units=c.get('selected_units', 0), numerator=c.get('numerator', 0),
                    denominator=event.ratio_denominator, remainder=c.get('remainder', 0), acquired=c.get('acquired'),
                    original_available=c.get('available'),
                    released_available=max(c['available'], event.release_date) if 'available' in c else None,
                    taxable_per_share=c.get('taxable_per_share', 0.), rights_before=before,
                    rights_adjustment=adjustment, rights_after=after, raw_new_close=mark,
                    rights_market_value=after * mark,
                    old_share_adjustment=-c.get('quantity', 0) if phase == 'lock' else 0,
                    new_share_adjustment=c.get('selected_units', 0) if phase == 'release' else 0,
                    # Sparse dicts become Arrow structs with union keys and nulls.
                    # A stable string preserves each phase's actual transfer sides.
                    noncash_transfers=json.dumps(transfers, sort_keys=True, separators=(',', ':'), allow_nan=False),
                    noncash_transfer_net_cny=sum(transfers.values()),
                    cash_delta=0., fee_cny=0., dividend_cny=0.,
                    protocol_sha=event.protocol_sha, source_sha=event.source_sha)

    def close(self, day, before, transfers):
        if not (before or self.units or self.phase):
            return None
        mark = self.raw_mark(day)
        adjustment = self.units - before
        previous = mark if self.previous_mark is None else self.previous_mark
        pnl = before * (mark - previous) + adjustment * mark - transfers.get(self.key, 0.)
        row = dict(trade_date=day, ts_code=self.key, position_before=before,
                   fill_quantity=0, position_adjustment=adjustment, position_after=self.units,
                   valuation_price=mark, market_value=self.units * mark,
                   pnl_contribution_cny=pnl, weight=None, stale_valuation=False,
                   instrument_type='noncash_right', exchange_event_id=self.event.event_id,
                   noncash_transfer_cny=transfers.get(self.key, 0.))
        self.ledger.append(self.row(day, self.phase or 'locked_carry', before,
                                    self.units, adjustment, mark, transfers))
        self.previous_mark = mark
        return row

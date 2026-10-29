"""Golden-tested date indexing for the frozen FIRE FIFO tax checker.

Financial definition remains period_fire_numeric.fifo_tax; no account writes.
"""
from collections import defaultdict
import math
import pandas as pd

def fifo_tax(t, market):
    """Read original fills + record/ex lots. No financial replay or lot mutation on disk."""
    lots = defaultdict(list)
    records = {}
    entitlements = []
    expected = []
    daily = t['daily_equity']
    orders = t['orders']
    sw = t['share_exchange_ledger']
    active = [e for e in market['actions'] if daily.trade_date.iloc[0] <= pd.Timestamp(e['record_date']) <= daily.trade_date.iloc[-1]]
    positive_exchange = bool(len(sw) and sw.record_old_quantity.gt(0).any())
    if positive_exchange:
        return {'status': 'unresolved_positive_exchange_requires_separate_ancestry_read', 'saved_tax_rows': t['tax_ledger'].to_dict('records'), 'saved_exchange_rows': sw.to_dict('records'), 'FIFO_certified': False, 'pending_tax_lots_certified': False}
    calendar = pd.DatetimeIndex(market['calendar'])
    ex_by_day = defaultdict(list)
    record_by_day = defaultdict(list)
    for event in active:
        ex_by_day[pd.Timestamp(event['ex_date'])].append(event)
        record_by_day[pd.Timestamp(event['record_date'])].append(event)
    orders_by_day = {day: list(frame.itertuples()) for (day, frame) in orders[orders.fill_quantity.ne(0)].groupby('trade_date', sort=False)}
    positions_by_day = {day: list(frame.itertuples()) for (day, frame) in t['positions'].groupby('trade_date', sort=False)}
    for day in daily.trade_date:
        for e in ex_by_day.get(day, ()):
            book = records.get(e['event_id'], [])
            record_q = sum((q for (_, q) in book))
            for (lot, qty) in book:
                assert lot['quantity'] == qty, 'original record/ex unsupported-trading interval'
                if e['ts_code'] in market['stocks']:
                    lot['basis'] += e['cash_per_share'] + e['taxable_bonus_per_share']
            shares = int(math.floor(record_q * e['share_ratio'] + 1e-09))
            if shares:
                lots[e['ts_code']].append({'quantity': shares, 'acquired': day, 'available': pd.Timestamp(e['share_available_date']), 'basis': 0.0})
            entitlements.append({'event_id': e['event_id'], 'record_quantity': record_q, 'cash': record_q * e['cash_per_share'], 'shares': shares})
        for z in orders_by_day.get(day, ()):
            if z.fill_quantity > 0:
                i = calendar.get_loc(day)
                assert i + 1 < len(calendar)
                lots[z.ts_code].append({'quantity': int(z.fill_quantity), 'acquired': day, 'available': calendar[i + 1], 'basis': 0.0})
            else:
                remaining = int(-z.fill_quantity)
                for lot in sorted(lots[z.ts_code], key=lambda k: (k['acquired'], k['available'])):
                    if not remaining:
                        break
                    if lot['available'] > day or lot['quantity'] == 0:
                        continue
                    used = min(remaining, lot['quantity'])
                    rate = (0.2 if day <= lot['acquired'] + pd.DateOffset(months=1) else 0.1 if day <= lot['acquired'] + pd.DateOffset(years=1) else 0) if z.ts_code in market['stocks'] else 0
                    due = used * lot['basis'] * rate
                    if due or lot['basis']:
                        expected.append({'trade_date': day, 'ts_code': z.ts_code, 'acquired': lot['acquired'], 'quantity': used, 'taxable_per_share': lot['basis'], 'rate': rate, 'tax_cny': due})
                    lot['quantity'] -= used
                    remaining -= used
                assert remaining == 0, 'sale exceeds source-admitted available FIFO quantity'
        for e in record_by_day.get(day, ()):
            records[e['event_id']] = [(lot, lot['quantity']) for lot in lots[e['ts_code']] if lot['quantity']]
        for z in positions_by_day.get(day, ()):
            assert sum((v['quantity'] for v in lots[z.ts_code])) == z.position_after
    tax = t['tax_ledger']
    if len(tax) == 0 and list(tax.columns) == []:
        assert not expected, 'Saved empty tax ledger contradicts independently reconstructed FIFO taxes'
    else:
        assert {'trade_date', 'ts_code', 'acquired', 'quantity', 'taxable_per_share', 'rate', 'tax_cny'} <= set(tax.columns), 'Unsupported nonempty tax ledger schema'
    expected_frame = pd.DataFrame(expected, columns=list(tax.columns))
    pd.testing.assert_frame_equal(tax.reset_index(drop=True), expected_frame.reset_index(drop=True), check_exact=False, atol=1e-08, rtol=0, check_dtype=False)
    for e in entitlements:
        a = t['corporate_actions']
        ex = a[a.event_id.eq(e['event_id']) & a.phase.eq('ex_entitlement')]
        if e['record_quantity']:
            assert len(ex) == 1 and abs(ex.cash.iloc[0] - e['cash']) < 1e-08 and (ex.shares.iloc[0] == e['shares'])
            src = next((z for z in active if z['event_id'] == e['event_id']))
            paid = a[a.event_id.eq(e['event_id']) & a.phase.isin(['pay_close', 'weekend_pay_open'])]
            if e['cash'] == 0.0:
                expected_zero_pay = int(pd.Timestamp(src['pay_date']) < pd.Timestamp(src['pay_session']) and pd.Timestamp(src['pay_session']) <= daily.trade_date.iloc[-1])
                assert len(paid) == expected_zero_pay
                if expected_zero_pay:
                    assert paid.phase.iloc[0] == 'weekend_pay_open' and paid.cash.iloc[0] == 0.0 and (paid.trade_date.iloc[0] == pd.Timestamp(src['pay_session']))
            elif pd.Timestamp(src['pay_session']) <= daily.trade_date.iloc[-1]:
                assert len(paid) == 1 and abs(paid.cash.iloc[0] - e['cash']) < 1e-08 and (paid.trade_date.iloc[0] == pd.Timestamp(src['pay_session']))
    pending = [{'code': code, **v, 'pending_tax_at_final_saved_day': v['quantity'] * v['basis'] * (0.2 if daily.trade_date.iloc[-1] <= v['acquired'] + pd.DateOffset(months=1) else 0.1 if daily.trade_date.iloc[-1] <= v['acquired'] + pd.DateOffset(years=1) else 0)} for (code, book) in lots.items() for v in book if v['quantity']]
    return {'status': 'numeric_FIFO_original_record_ex_sale_rows_exact', 'expected_tax_rows': expected, 'entitlements': entitlements, 'pending_ending_lots': pending, 'pending_tax_is_unpaid_if_not_sold': True, 'economic_or_scientific_certification': False}

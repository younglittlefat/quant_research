"""Project raw, unadjusted daily ETF quotes and venue entitlements into a Rust order account."""
import csv
from datetime import date
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
from zipfile import ZipFile

from quant_research.adapters.etf_source_capture import read_pages
from quant_research_signal_runtime.dynamic_etf_market import adjudicated_dividends


def iso(day):
    return date(int(day[:4]), int(day[4:6]), int(day[6:])).isoformat()


def projected_market(packet_path, packet_ref, sessions, symbols, halts, share_events,
                     cash_decisions, payment_terms, post_split_cash):
    """Each input uses only the carriers selected after full-universe formation."""
    sessions = list(sessions)
    days = [day.replace('-', '') for day in sessions]
    quotes = {day: {} for day in sessions}
    actions = []
    raw = Path(packet_path).read_bytes()
    if len(raw) != packet_ref['bytes'] or sha256(raw).hexdigest() != packet_ref['sha256']:
        raise ValueError('execution market packet differs')
    with ZipFile(BytesIO(raw)) as packet:
        versions = json.loads(packet.read('metadata.json'))['source_versions']
        for symbol in sorted(symbols):
            name = symbol + '.zip'
            data = packet.read('raw/' + name)
            if len(data) != versions[name]['bytes'] or sha256(data).hexdigest() != versions[name]['sha256']:
                raise ValueError('execution member differs: ' + symbol)
            bars, limits, dividends = {}, {}, []
            for page, rows in read_pages(BytesIO(data)):
                if page['api'] == 'fund_daily':
                    bars.update((v['trade_date'], v) for v in rows)
                elif page['api'] == 'etf_limit':
                    limits.update((v['trade_date'], (v['up_limit'], v['down_limit'])) for v in rows)
                elif page['api'] == 'fund_div':
                    dividends.extend(rows)
            if days[0] < '20200101':
                proxy = 'proxy/' + symbol + '.csv'
                if proxy in packet.NameToInfo:
                    for row in csv.DictReader(StringIO(packet.read(proxy).decode())):
                        limits[row['trade_date']] = (float(row['up_limit']), float(row['down_limit']))
            prior = max((d for d in bars if d < days[0] and bars[d]['close']), default=None)
            mark = bars[prior]['close'] if prior else None
            for day, compact in zip(sessions, days):
                bar = bars.get(compact)
                if bar and bar['close'] and bar['close'] > 0:
                    mark = bar['close']
                if not mark:
                    continue
                price = bar.get('open') if bar else None
                halt = halts.get((symbol, day))
                halted = halt in ('morning', 'full')
                upper, lower = limits.get(compact, (None, None))
                quotes[day][symbol] = dict(
                    open=price or mark, high=(bar or {}).get('high') or mark,
                    low=(bar or {}).get('low') or mark, close=mark,
                    pre_close=(bar or {}).get('pre_close'), volume=((bar or {}).get('vol') or 0.) * 100,
                    observed_open=None if halted else price, up_limit=upper, down_limit=lower,
                    opening_halt=halted, full_session_halt=halt == 'full', valuation_only=halted)
            terms = adjudicated_dividends(symbol, dividends, {r['ex_date'] for r in dividends if r['ex_date']
                                          and days[0] <= r['ex_date'] <= days[-1]}, cash_decisions, payment_terms)
            for ex, (record, pay, cash) in terms.items():
                venue = payment_terms.get((symbol, pay), {})
                event = dict(kind='cash_dividend', symbol=symbol, ex_date=iso(ex),
                             record_date=iso(venue.get('entitled_close', record)), pay_date=iso(pay),
                             cash_per_share=cash)
                if (symbol, ex) in post_split_cash:
                    event['entitlement_basis'] = post_split_cash[symbol, ex]
                actions.append(event)
        for event in share_events:
            effective = event['first_observed_post_record_open']
            if event['symbol'] in symbols and sessions[0] <= effective <= sessions[-1]:
                actions.append(dict(kind='split', symbol=event['symbol'], ex_date=effective,
                                    basis=dict(ratio=event['ratio'], rounding=event['rounding'])))
    if any(not rows for rows in quotes.values()):
        raise ValueError('no source quote for a portfolio session')
    return dict(schema='qr-trend-v2-close-targets-v1', opening_policy='trend_observed_open_v1',
                opening_buy_allocation='proportional_lots_after_sales_v1', initial_cash=100000.,
                sessions=sessions, quotes=quotes, corporate_actions=actions, targets={})

"""Project raw, unadjusted daily ETF quotes and venue entitlements into a Rust order account."""
import csv
from contextlib import contextmanager, ExitStack
from contextvars import ContextVar
from datetime import date
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
from math import isfinite
from threading import Lock
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from quant_research.adapters.etf_source_capture import read_pages
from quant_research_signal_runtime.dynamic_etf_market import adjudicated_dividends


def iso(day):
    return date(int(day[:4]), int(day[4:6]), int(day[6:])).isoformat()


class FrozenMarketCache:
    """Verified member data shared by the projections of one formation operation."""
    def __init__(self, packet_path, packet_ref):
        raw = Path(packet_path).read_bytes()
        if len(raw) != packet_ref['bytes'] or sha256(raw).hexdigest() != packet_ref['sha256']:
            raise ValueError('execution market packet differs')
        self.packet = ZipFile(BytesIO(raw))
        self.versions = json.loads(self.packet.read('metadata.json'))['source_versions']
        self.members = {}
        self.lock = Lock()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.packet.close()
        self.members.clear()

    def member(self, symbol, early):
        with self.lock:
            if symbol not in self.members:
                self.members[symbol] = self._read(symbol)
        bars, limits, proxies, dividends = self.members[symbol]
        return bars, (limits | proxies if early and proxies else limits), dividends

    def _read(self, symbol):
        name = symbol + '.zip'
        data = self.packet.read('raw/' + name)
        if len(data) != self.versions[name]['bytes'] or sha256(data).hexdigest() != self.versions[name]['sha256']:
            raise ValueError('execution member differs: ' + symbol)
        bars, limits, dividends = {}, {}, []
        for page, rows in read_pages(BytesIO(data)):
            if page['api'] == 'fund_daily':
                bars.update((v['trade_date'], v) for v in rows)
            elif page['api'] == 'etf_limit':
                limits.update((v['trade_date'], (v['up_limit'], v['down_limit'])) for v in rows)
            elif page['api'] == 'fund_div':
                dividends.extend(rows)
        proxy = 'proxy/' + symbol + '.csv'
        proxies = {}
        if proxy in self.packet.NameToInfo:
            for row in csv.DictReader(StringIO(self.packet.read(proxy).decode())):
                proxies[row['trade_date']] = (float(row['up_limit']), float(row['down_limit']))
        return bars, limits, proxies, dividends


_batch = ContextVar('dynamic_etf_frozen_market_batch', default=None)


@contextmanager
def frozen_market_batch():
    """One admitted packet and decoded symbol inventory per sequential round."""
    if _batch.get() is not None:
        yield
        return
    with ExitStack() as stack:
        token = _batch.set((stack, {}, Lock()))
        try:
            yield
        finally:
            _batch.reset(token)


@contextmanager
def _packet(path, ref):
    context = _batch.get()
    if context is None:
        with FrozenMarketCache(path, ref) as packet:
            yield packet
        return
    stack, packets, lock = context
    key = ref['sha256'], ref['bytes']
    with lock:
        if key not in packets:
            packets[key] = stack.enter_context(FrozenMarketCache(path, ref))
    yield packets[key]


def projected_market(packet_path, packet_ref, sessions, symbols, halts, share_events,
                     cash_decisions, payment_terms, post_split_cash):
    with _packet(packet_path, packet_ref) as packet:
        return project_members(packet, sessions, symbols, halts, share_events,
                               cash_decisions, payment_terms, post_split_cash)


def project_members(packet, sessions, symbols, halts, share_events,
                    cash_decisions, payment_terms, post_split_cash, *, allow_missing=False):
    sessions = list(sessions)
    days = [day.replace('-', '') for day in sessions]
    quotes = {day: {} for day in sessions}
    actions = []
    for symbol in sorted(symbols):
        bars, limits, dividends = packet.member(symbol, days[0] < '20200101')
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
    if not allow_missing and any(not rows for rows in quotes.values()):
        raise ValueError('no source quote for a portfolio session')
    return dict(schema='qr-trend-v2-close-targets-v1', opening_policy='trend_observed_open_v1',
                opening_buy_allocation='proportional_lots_after_sales_v1', initial_cash=100000.,
                sessions=sessions, quotes=quotes, corporate_actions=actions, targets={})

# Field order is the Rust Quote sequence representation.
QUOTE_FIELDS = ('open', 'close', 'high', 'low', 'pre_close', 'volume', 'valuation_only',
                'up_limit', 'down_limit', 'observed_open', 'opening_halt', 'full_session_halt')


def pack_market(packet_path, packet_ref, sessions, symbols, halts, share_events,
                cash_decisions, payment_terms, post_split_cash, *, scopes=None, cash_scopes=()):
    """Encode each carrier once. Only decision close prices survive the projection."""
    output = BytesIO()
    closes = {day: {} for day in sessions}
    dividends = []
    symbols = sorted(set(symbols))
    cash_scopes = set(cash_scopes)
    quotes_needed = (set(symbols) if scopes is None else
                     {s for role, names in scopes.items() if role not in cash_scopes for s in names})
    placeholder = {}
    marks = {}
    full_symbols = []
    split_days = {}
    for event in share_events:
        day = event['first_observed_post_record_open']
        if sessions[0] < day <= sessions[-1]:
            split_days.setdefault(event['symbol'],set()).add(day)
    split_quotes = {}

    def write_entry(archive, name, value):
        raw = json.dumps(value, separators=(',', ':'), allow_nan=False).encode()
        archive.writestr(ZipInfo(name), raw, compress_type=ZIP_DEFLATED, compresslevel=1)

    with _packet(packet_path, packet_ref) as packet, ZipFile(output, 'w') as archive:
        for symbol in symbols:
            projected = project_members(packet, sessions, [symbol], halts, [], cash_decisions,
                                        payment_terms, post_split_cash, allow_missing=True)
            if _batch.get() is None:
                del packet.members[symbol]
            rows = []
            for i, (day, quotes) in enumerate(projected['quotes'].items()):
                if quotes:
                    quote = quotes[symbol]
                    closes[day][symbol] = quote['close']
                    rows.append((i, [quote[field] for field in QUOTE_FIELDS]))
            if rows:
                # The projection carries the last observed mark across suspensions.
                # A first-mark index is lossless only for a contiguous, positive suffix.
                first = rows[0][0]
                if len(rows) != len(sessions)-first or any(not isfinite(row[1][1]) or row[1][1] <= 0 for row in rows):
                    raise ValueError('invalid close mark history for '+symbol)
                marks[symbol] = first
                if first == 0:
                    for role in cash_scopes:
                        if role not in placeholder and symbol in scopes[role]:
                            placeholder[role] = symbol
                            quotes_needed.add(symbol)
            if symbol in quotes_needed:
                write_entry(archive, str(len(full_symbols)), rows)
                full_symbols.append(symbol)
            else:
                # The historical ledger also marks a zero-share position on split day.
                for day in sorted(split_days.get(symbol, ())):
                    quote = projected['quotes'][day][symbol]
                    split_quotes.setdefault(day,{})[symbol] = [quote[field] for field in QUOTE_FIELDS]
            dividends.extend(projected['corporate_actions'])
        selected = set(symbols)
        splits = [dict(kind='split', symbol=e['symbol'], ex_date=e['first_observed_post_record_open'],
                       basis=dict(ratio=e['ratio'], rounding=e['rounding'])) for e in share_events
                  if e['symbol'] in selected and sessions[0] <= e['first_observed_post_record_open'] <= sessions[-1]]
        metadata = dict(schema='qr-trend-market-v1', sessions=sessions, symbols=full_symbols,
                        corporate_actions=dividends + splits)
        if scopes is not None:
            metadata['scopes'] = {role: dict(carriers=[placeholder[role]], target_symbols=sorted(names))
                                  if role in cash_scopes else dict(carriers=sorted(names))
                                  for role, names in scopes.items()}
            metadata['mark_starts'] = marks
            metadata['split_quotes'] = split_quotes
        write_entry(archive, 'metadata.json', metadata)
    return output.getvalue(), closes

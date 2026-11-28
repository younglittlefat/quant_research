"""Prepare the preregistered two-bank 2024 engineering drafts. No account replay."""

from bisect import bisect_left
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.core.experiment import canonical_hash
from quant_research.core.nas_paths import resolved_nas_unc
from quant_research_backtest_service.listed_cash_runner import _market_inputs
from quant_research_backtest_service.markets.listed_cash_signal import generate_targets


SOURCE = Path('//FNOS/backtesting_archive/quant_research/research/three-lane-new-research-20261118/sources')
SCOPE = '8695b3565f61156d48a4a06cbd983afafff64bc19e8019fece8ee86bd3fc42cb'
BANKS = {
    '600036.SH': ('2002-04-09', '2002-04-09T15:00:00+08:00', '600036-listing-corroboration.pdf',
                  '2024-07-04', '2024-07-10', '2024-07-11', '1.972'),
    '601398.SH': ('2006-10-27', '2006-10-27T00:00:00+08:00', '601398-listing-20061026.pdf',
                  '2024-07-09', '2024-07-15', '2024-07-16', '0.3064'),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reference(path, expected=None):
    body = path.read_bytes()
    digest = sha256(body).hexdigest()
    require(expected is None or expected == digest, f'Bytes differ for {path}')
    return {'path': str(path), 'sha256': digest, 'bytes': len(body)}, body


def write(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('utf-8')
    with path.open('xb') as stream:
        stream.write(raw)
    return reference(path, sha256(raw).hexdigest())[0]


def read_market(start, end, codes):
    bounds = (*codes, start.replace('-', ''), end.replace('-', ''))
    clauses = ' WHERE ts_code IN (%s,%s) AND trade_date BETWEEN %s AND %s ORDER BY trade_date, ts_code'
    with CentralStore().connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute('START TRANSACTION READ ONLY')
            cursor.execute('SELECT trade_date, ts_code, open_price, close_price, volume, adj_factor'
                           " FROM instrument_daily" + clauses.replace(' WHERE ', " WHERE data_type='stock' AND "), bounds)
            daily = cursor.fetchall()
            cursor.execute('SELECT trade_date, ts_code, up_limit, down_limit FROM stk_limit' + clauses, bounds)
            limits = cursor.fetchall()
            cursor.execute('SELECT trade_date, ts_code, suspend_type, suspend_timing FROM suspend_d' + clauses, bounds)
            suspensions = cursor.fetchall()
            cursor.execute('SELECT ts_code, imp_ann_date, record_date, ex_date, pay_date, cash_div_tax, stk_div'
                           " FROM stock_dividend WHERE div_proc=%s AND ts_code IN (%s,%s) AND ex_date BETWEEN %s AND %s"
                           ' ORDER BY ex_date, ts_code', ('实施', *bounds))
            dividends = cursor.fetchall()
        connection.rollback()
    return daily, limits, suspensions, dividends


def prepare(root):
    require(resolved_nas_unc(root) is not None and 'tests' in root.parts, 'Dedicated engineering NAS root required')
    scope_ref, raw = reference(root / 'scope.json', SCOPE)
    scope = json.loads(raw)
    source_start, start, end, settlement = (scope['window'][key] for key in
                                             ('source_start', 'execution_start', 'execution_end', 'settlement_end'))
    codes = tuple(scope['symbols'])
    require(codes == tuple(BANKS), 'Preregistered instrument order differs')
    paths = root / 'evidence'
    public_ref, raw = reference(paths / 'sources-index.json')
    public = json.loads(raw)
    for key in ('600036-dividend-20240704.pdf', '601398-dividend-20240709.pdf',
                '600036-listing-corroboration.pdf', '601398-listing-20061026.pdf'):
        reference(paths / key, public[key]['sha256'])
    calendar_ref, raw = reference(SOURCE / 'official-calendar.json',
                                  'c810b12d0912f7ae98882023899e0ec3e295f6383737737e31e9a4d353d10777')
    calendar = json.loads(raw)
    iso = lambda day: pd.Timestamp(day).strftime('%Y-%m-%d')
    all_days = sorted(iso(row['cal_date']) for row in calendar['rows'] if row['exchange'] == 'SSE' and row['is_open'] == 1)
    first = bisect_left(all_days, source_start)
    close_days = [day for day in all_days if source_start <= day <= end]
    execution_days = [day for day in close_days if start <= day]
    settlement_days = [day for day in all_days if source_start <= day <= settlement]
    require(first and '2024-06-10' not in close_days and len(set(close_days)) == len(close_days), 'SSE calendar differs')
    quote_ref, raw = reference(SOURCE / 'fire-bank-stocks-1117' / 'quotes.parquet',
                                'c37fde8e3b5469685422864b6774cba726f174e343cf1f50454e145fee2d632b')
    quotes = pd.read_parquet(BytesIO(raw))
    source_quotes = quotes.loc[quotes.ts_code.isin(codes)].set_index(['trade_date', 'ts_code'], verify_integrity=True)
    daily, limits, suspensions, dividends = read_market(all_days[first - 1], end, codes)
    day_data = {(iso(day), code): (opening, close, volume, adj) for day, code, opening, close, volume, adj in daily}
    band = {(iso(day), code): (upper, lower) for day, code, upper, lower in limits}
    expected = {(day, code) for day in [all_days[first - 1], *close_days] for code in codes}
    require(len(daily) == len(limits) == len(expected) and set(day_data) == set(band) == expected,
            'Raw source and price bands must cover every symbol/session with unique keys')
    require(not suspensions, 'This narrow frozen fixture does not use suspended sessions')

    def ref_text(ref):
        return 'sha256:' + ref['sha256']

    funds, listings, instruments, factor_diagnostic = [], [], [], {}
    observed = set(dividends)
    for code, (first_trade, listing_visible, listing_file, pub, record, ex_day, amount) in BANKS.items():
        notice = public[f'{code[:6]}-dividend-{pub.replace("-", "")}.pdf']
        rows = [row for row in observed if row[0] == code]
        require(len(rows) == 1, f'{code}: recognized one and only one implemented distribution')
        _, announced, stamped, ex, paid, gross, stock = rows[0]
        require([iso(value) for value in (announced, stamped, ex, paid)] == [pub, record, ex_day, ex_day]
                and gross == Decimal(amount) and (stock is None or stock == 0), f'{code}: distribution or unit differs')
        available = (date.fromisoformat(pub) + timedelta(days=1)).isoformat() + 'T00:00:00+08:00'
        funds.append(dict(action_id=f'{code}:cash-{ex_day}', instrument_id=code, record_day=record,
                          ex_day=ex_day, pay_day=ex_day, per_share=amount, available_at=available,
                          source_ref=ref_text(notice)))
        instruments.append(dict(instrument_id=code, venue='XSHG', issuer_country='CN', listed_from=first_trade, last_trade_day=None))
        listings.append(dict(instrument_id=code, listed_from=first_trade, listing_visible_at=listing_visible,
                             last_trade_day=None, last_trade_visible_at=None, source_ref=ref_text(public[listing_file])))
        chain = [day_data[day, code][3] for day in [all_days[first - 1], *close_days]]
        changed = [(day, old, new) for day, old, new in zip(close_days, chain, chain[1:]) if old != new]
        # Both factors have the same dated reversible vendor glitch. No raw quote is replaced.
        require(all(value is not None and value > 0 for value in chain)
                and [day for day, _, _ in changed] == ['2024-06-25', '2024-06-26', ex_day]
                and changed[0][1] == changed[1][2] and changed[0][2] - changed[0][1] <= Decimal('0.0002'),
                f'{code}: unexpected change in adjustment factor')
        factor_diagnostic[code] = [[day, str(old), str(new)] for day, old, new in changed]

    rows, closes = [], []
    for day, prior_day in zip(close_days, all_days[first - 1:]):
        require(prior_day < day, 'Lagged observation is not strictly prior')
        for code in codes:
            opening, close, volume, _ = day_data[day, code]
            upper, lower = band[day, code]
            _, prior_close, prior_volume, _ = day_data[prior_day, code]
            old = source_quotes.loc[pd.Timestamp(day), code]
            values = (opening, close, volume, upper, lower)
            baseline = (old.open, old.close, old.volume, old.up_limit, old.down_limit)
            require(all(value is not None and value == Decimal(str(saved)) for value, saved in zip(values, baseline))
                    and not old.is_suspended, f'{day} {code}: retained raw quote disagrees with independently read source')
            cash_event = Decimal(BANKS[code][-1]) if day == BANKS[code][-2] else Decimal('0')
            pre_close = (prior_close - cash_event).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            require(Decimal(str(old.pre_close)) == pre_close, f'{day} {code}: unexplained prior-close corporate action')
            shares = Decimal(prior_volume) * 100
            require(shares == shares.to_integral_value() and shares > 0, f'{day} {code}: unrepresentable prior share volume')
            source_ref = f'{ref_text(quote_ref)}#{day}/{code}; prior_session={prior_day}'
            rows.append(dict(day=day, instrument_id=code, open_price=str(opening), close_price=str(close),
                             lower_limit=str(lower), upper_limit=str(upper), halted=False,
                             lagged_shares=int(shares), source_ref=source_ref))
            closes.append(dict(day=day, instrument_id=code, close=str(close), source_ref=source_ref,
                               available_at=day + 'T17:00:00+08:00'))
    history = dict(schema='qr-listed-cash-history-v1', source_ref=ref_text(quote_ref), listings=listings, closes=closes,
                   sessions=[dict(day=day, decision_at=day + 'T17:30:00+08:00', source_ref=ref_text(calendar_ref)) for day in close_days])
    broker = {**scope['broker_assumption'], 'broker_id': 'engineering-hypothetical-cny-2024', 'source_ref': ref_text(scope_ref),
              'valid_from': '2024-01-01', 'valid_through': '2024-12-31', 'commission_per_share': '0',
              'commission_maximum_rate': None, 'passes_sec31': None, 'passes_taf': None,
              'sec_charge_basis': None, 'venue_fees': []}
    slippage = {key: value for key, value in scope['slippage_assumption'].items() if key != 'capacity_basis'}
    market = dict(schema='qr-listed-cash-input-v1', signal_ref=None, account_id='cn-real-two-banks-2024',
                  profile=dict(profile_id='a_share_main_board_cash_v1', currency='CNY', broker=broker, tax_status=scope['tax_status']),
                  initial_cash=scope['initial_cash'], sessions=execution_days, settlement_sessions=settlement_days,
                  instruments=instruments, quotes=rows, dividends=funds, splits=[], max_stale_sessions=0,
                  slippage={**slippage, 'source_ref': ref_text(scope_ref)})
    definition = scope['definition']
    draft = root / 'drafts' / 'a-share-2024-two-banks'
    inputs = {name: write(draft / (name + '.json'), document) for name, document in
              [('definition', definition), ('history', history), ('market-input', market)]}
    # Formation-only verification after all raw input drafts are fixed. The API operator will reform in the child.
    targets, formation = generate_targets(definition, history, **_market_inputs(market))
    require(len(targets) == 2 * len(formation['decisions']) and execution_days and all(fund['pay_day'] in execution_days for fund in funds),
            'Preflight formation or payment coverage incomplete')
    receipt = dict(schema='qr-listed-cash-real-source-preflight-v1', utc=datetime.now(timezone.utc).isoformat(),
                   scope=scope_ref, source_downloads=public_ref, calendar=calendar_ref, original_quotes=quote_ref,
                   drafts=inputs, definition_sha256=canonical_hash(definition),
                   execution_days=len(execution_days), warmup_days=len(close_days) - len(execution_days),
                   price_comparison_rows=len(rows), mysql_daily_rows=len(daily), mysql_band_rows=len(limits),
                   mysql_suspension_rows=len(suspensions), mysql_implemented_dividend_rows=len(dividends),
                   unused_adjustment_factor_changes=factor_diagnostic,
                   implemented_unique_dividends=len(observed), decision_count=len(formation['decisions']), target_count=len(targets),
                   formation_ref=write(paths / 'formation-preflight.json', formation),
                   limits=['SSE notice date bounded at next local midnight, earliest hour not inferred',
                           '17:00 close visibility is the vendor publication-window bound, first publication/revisions unverified',
                           'source volume in hands converted by 100; cap is a prior-session liquidity proxy',
                           'initial adjustment diagnostic rejected a reversible vendor factor anomaly; raw price identity and all previous-close references checked separately',
                           'opening quote and bands are daily retained observations, not broker or auction depth evidence',
                           'broker commission, participation and slippage are preregistered engineering assumptions',
                           'restricted to owner-authorized internal research use'])
    print(json.dumps(write(root / 'preflight.json', receipt), ensure_ascii=False))


if __name__ == '__main__':
    prepare(Path(sys.argv[1]).resolve(strict=True))

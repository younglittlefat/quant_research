"""Reconcile the 33 selected additional ETF/LOF sources and issuer actions."""
from collections import Counter
from pathlib import Path
import argparse
import json
import shutil

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref, read_reference

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'artifacts/trend-history-capital-v1'

# Transcribed issuer terms: code, announcement, record, ex, multiplier, rounding.
SPLITS = [
    ('159813.SZ', '2021-09-07', '2021-09-10', '2021-09-13', '1.5', 'floor_integer'),
    ('159813.SZ', '2026-07-28', '2026-07-31', '2026-08-03', 2, 'floor_integer'),
    ('159876.SZ', '2025-07-29', '2025-08-01', '2025-08-04', 2, 'floor_integer'),
    ('159941.SZ', '2022-06-29', '2022-07-04', '2022-07-05', 4, 'exact_integer'),
    ('159995.SZ', '2026-06-29', '2026-07-06', '2026-07-07', 2, 'floor_integer'),
    ('512040.SH', '2023-09-27', '2023-10-10', '2023-10-11', 2, 'exact_integer'),
    ('512560.SH', '2021-11-03', '2021-11-11', '2021-11-12', 2, 'exact_integer'),
    ('512930.SH', '2026-05-18', '2026-05-21', '2026-05-22', 4, 'exact_integer'),
    ('515050.SH', '2026-05-07', '2026-05-12', '2026-05-13', 3, 'exact_integer'),
    ('515070.SH', '2026-06-30', '2026-07-03', '2026-07-06', 2, 'exact_integer'),
    ('515880.SH', '2026-01-28', '2026-02-02', '2026-02-03', 3, 'exact_integer'),
    ('515880.SH', '2026-06-30', '2026-07-03', '2026-07-06', 2, 'exact_integer'),
    ('515980.SH', '2025-09-24', '2025-09-29', '2025-09-30', 2, 'exact_integer'),
]
CASH = [
    ('512040.SH', '2023-12-08', '2023-12-12', '2023-12-13', '2023-12-18', .104),
    ('512930.SH', '2021-11-03', '2021-11-08', '2021-11-09', '2021-11-12', .15),
    ('512930.SH', '2024-06-19', '2024-06-21', '2024-06-24', '2024-06-27', .054),
    ('515100.SH', '2023-12-18', '2023-12-20', '2023-12-21', '2023-12-26', .437),
    ('515100.SH', '2025-12-18', '2025-12-22', '2025-12-23', '2025-12-26', .1053),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    out = Path(args.out)
    assert not out.exists()
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    latest_ref = file_ref(BASE / 'action-source36-latest.json')
    latest = read_reference(latest_ref)
    receipts = {r['id']: r for r in read_reference(latest['receipts_ref'])}
    request = read_reference(file_ref(BASE / 'source-extension35-request-plan.json'))
    codes = sorted({r['params']['ts_code'] for r in request['requests']})
    assert len(codes) == 33
    captures = read_reference(file_ref(Path(latest['root']) / 'action-documents/capture.json'))
    proofs, source_refs = {}, []

    def proof(code, day):
        records = [r for r in captures['records'] if r['source_record']['code'] == code[:6]
                   and r['source_record']['date'][:10] == day]
        assert len(records) == 1, (code, day)
        record = records[0]
        if record['status'] == 'captured':
            reference = record['raw_ref']
        else:
            assert code == '515980.SH' and day == '2025-09-24'
            reference = file_ref(BASE / 'execution-updates-v1/515980-action-supplement-v1/515980_20250924_X7WZ.pdf')
        assert file_ref(reference['path'])['sha256'] == reference['sha256']
        destination = out / 'proofs' / (reference['sha256'] + '.pdf')
        destination.parent.mkdir(exist_ok=True)
        shutil.copyfile(reference['path'], destination)
        proofs[reference['sha256']] = dict(ref=file_ref(destination), source_record=record['source_record'])
        return dict(source_url=record['url'], source_sha256=reference['sha256'],
                    announcement_date=day, evidence_basis='Issuer terms reviewed from exchange-hosted original PDF; current retrieval is not a first-publication vintage certification.')

    events = []
    for code, ann, record, ex, ratio, rounding in SPLITS:
        events.append(dict(symbol=code, kind='split', record_date=record, ex_date=ex,
                           share_ratio=ratio, rounding=rounding, **proof(code, ann)))
    for code, ann, record, ex, pay, amount in CASH:
        events.append(dict(symbol=code, kind='cash_dividend', record_date=record, ex_date=ex,
                           pay_date=pay, cash_per_share=amount, **proof(code, ann)))

    def table(key):
        receipt = receipts[key]
        assert receipt['status'] == 'returned' and receipt['rows'] < receipt['cap']
        reference = receipt['data_ref']
        assert file_ref(reference['path'])['sha256'] == reference['sha256']
        source_refs.append(dict(id=key, ref=reference))
        return pd.read_parquet(reference['path'])

    cal = table('calendar')
    calendar = pd.DatetimeIndex(pd.to_datetime(cal.loc[cal.is_open.eq(1), 'cal_date'])).sort_values()
    basic, etf = table('fund_basic').set_index('ts_code'), table('etf_basic').set_index('ts_code')
    halt_ref = file_ref(BASE / 'input-preparation/etf-halt-events-v1/events.json')
    halts = read_reference(halt_ref)['events'] + [dict(symbol='512560.SH', date='2021-11-12', kind='full_session',
        source_sha256=next(e['source_sha256'] for e in events if e['symbol'] == '512560.SH'))]
    reports, frames, native, changes, resumed = [], [], [], [], []
    for code in codes:
        raw, adj, limits, div = [table(prefix + '-' + code).copy()
                                  for prefix in ['fund_daily', 'fund_adj', 'etf_limit', 'fund_div']]
        for frame in [raw, adj, limits]:
            frame['trade_date'] = pd.to_datetime(frame.trade_date)
            assert frame.ts_code.eq(code).all() and frame.trade_date.is_unique
        raw = raw.sort_values('trade_date').set_index('trade_date')
        original = raw.copy()
        raw = raw.join(adj.set_index('trade_date')[['adj_factor']]).join(limits.set_index('trade_date')[['up_limit', 'down_limit']])
        factors = raw.adj_factor.copy()
        listing = pd.Timestamp(basic.at[code, 'list_date'])
        instrument = 'ETF'
        if code in etf.index:
            assert listing == pd.Timestamp(etf.at[code, 'list_date'])
        else:
            assert code in ['161128.SZ', '162411.SZ', '164824.SZ'] and 'LOF' in basic.at[code, 'name']
            assert basic.at[code, 'market'] == 'E' and basic.at[code, 'status'] == 'L'
            instrument = 'exchange_listed_QDII_LOF'
        expected = calendar[(calendar >= max(listing, pd.Timestamp('2020-08-13'))) & (calendar <= '2026-09-08')]
        on_code = [e for e in events if e['symbol'] == code]
        code_halts = [e for e in halts if e['symbol'] == code]
        for col in ['open', 'high', 'low', 'close', 'pre_close', 'vol', 'amount', 'adj_factor']:
            raw['observed_' + col] = raw[col]
        raw['valuation_only'] = raw['opening_halt'] = raw['full_session_halt'] = raw['afternoon_halt'] = False
        for halt in sorted(code_halts, key=lambda e: e['date']):
            day, kind = pd.Timestamp(halt['date']), halt['kind']
            previous = raw.loc[raw.index < day].iloc[-1]
            today = [e for e in on_code if e['ex_date'] == halt['date']]
            if kind == 'full_session':
                assert day not in raw.index and all(e['kind'] == 'split' for e in today), (code, day)
                ratio = float(np.prod([float(e['share_ratio']) for e in today]))
                row = previous.copy()
                mark = float(previous['close']) / ratio
                row[['open', 'high', 'low', 'close', 'pre_close']] = mark
                row[['vol', 'amount', 'change', 'pct_chg']] = 0.
                row['adj_factor'] = float(previous['adj_factor']) * ratio
                row[['up_limit', 'down_limit']] = np.nan
                row[[c for c in raw if c.startswith('observed_')]] = np.nan
                row[['valuation_only', 'opening_halt', 'full_session_halt']] = True
                raw.loc[day] = row
                raw = raw.sort_index()
                if today:
                    following = original.index[original.index > day][0]
                    prior = original.index[original.index < day][-1]
                    observed_ratio = float(factors.at[following] / factors.at[prior])
                    price_ratio = float(original.at[prior, 'close'] / original.at[following, 'pre_close'])
                    assert abs(observed_ratio - price_ratio) < .00011
                    resumed.append(dict(symbol=code, split_date=str(day.date()), resume_date=str(following.date()),
                                        issuer_share_ratio=ratio, provider_adjustment_ratio=observed_ratio,
                                        reference_price_ratio=price_ratio))
                changes.append(dict(symbol=code, date=halt['date'], kind=kind, valuation=mark, share_ratio=ratio))
            elif kind == 'opening_hour':
                assert day in raw.index and not today
                raw.at[day, 'open'] = float(previous['close'])
                raw.loc[day, ['valuation_only', 'opening_halt']] = True
                changes.append(dict(symbol=code, date=halt['date'], kind=kind,
                                    valuation=float(previous['close']), observed_first_trade=float(original.at[day, 'open'])))
            else:
                assert kind == 'afternoon_to_close' and day in raw.index
                raw.at[day, 'afternoon_halt'] = True
                changes.append(dict(symbol=code, date=halt['date'], kind=kind))
        missing = expected.difference(raw.index)
        assert not len(missing), (code, [str(d.date()) for d in missing])
        sample = raw.loc[expected]
        numeric = sample[['open', 'high', 'low', 'close', 'pre_close', 'adj_factor']].astype(float)
        assert np.isfinite(numeric).all().all() and numeric.gt(0).all().all(), code
        assert sample.loc[~sample.valuation_only, ['up_limit', 'down_limit']].notna().all().all(), code
        assert np.isfinite(sample[['vol', 'amount']]).all().all() and sample[['vol', 'amount']].ge(0).all().all(), code
        actual = original.loc[original.index.intersection(expected)]
        assert (actual.high + 1e-8 >= actual[['open', 'close', 'low']].max(axis=1)).all(), code
        assert (actual.low - 1e-8 <= actual[['open', 'close', 'high']].min(axis=1)).all(), code
        jumps = raw.adj_factor.pct_change(fill_method=None).abs()
        explained = {pd.Timestamp(e['ex_date']) for e in on_code}
        explained |= {pd.Timestamp(e['resume_date']) for e in resumed if e['symbol'] == code}
        unexplained = [str(d.date()) for d in jumps[jumps > .005].index if d >= pd.Timestamp('2020-08-13') and d not in explained]
        assert not unexplained, (code, unexplained)
        vendor = {(str(r.ex_date), float(r.div_cash), str(r.record_date), str(r.pay_date))
                  for r in div.itertuples() if r.ex_date and '20200813' <= str(r.ex_date) <= '20260908'}
        declared = {(e['ex_date'].replace('-', ''), e['cash_per_share'], e['record_date'].replace('-', ''), e['pay_date'].replace('-', ''))
                    for e in on_code if e['kind'] == 'cash_dividend'}
        assert vendor == declared, (code, vendor ^ declared)
        raw['volume_shares'], raw['amount_cny'] = raw.vol * 100, raw.amount * 1000
        raw['adjusted_close'], raw['listed_date'] = raw.close * raw.adj_factor, listing
        raw['source_admitted'], raw['source_checks_passed'], raw['instrument_type'] = False, True, instrument
        unchanged = ['high', 'low', 'close', 'pre_close', 'vol', 'amount']
        pd.testing.assert_frame_equal(raw.loc[original.index, unchanged], original[unchanged], check_dtype=False, check_exact=True)
        pd.testing.assert_series_equal(raw.loc[original.index, 'adj_factor'], factors, check_dtype=False, check_exact=True)
        raw.to_parquet(out / (code + '.parquet'))
        frames.append(raw.reset_index())
        signal = original[['open', 'high', 'low', 'close']].mul(factors, axis=0)
        signal.columns = ['Open', 'High', 'Low', 'Close']
        signal['Volume'] = original.vol * 100
        signal.to_parquet(out / (code + '-observed-signal-bars.parquet'))
        native.append(dict(symbol=code, ref=file_ref(out / (code + '-observed-signal-bars.parquet'))))
        reports.append(dict(symbol=code, instrument_type=instrument, name=basic.at[code, 'name'],
                            listed_date=str(listing.date()), expected_sessions=len(expected),
                            source_checks_passed=True, source_admitted=False, known_halts=Counter(e['kind'] for e in code_halts),
                            corporate_events=len(on_code), missing_dates=[], unexplained_factor_dates=[]))
        print(json.dumps(dict(symbol=code, sessions=len(expected), halts=len(code_halts), events=len(on_code))), flush=True)
    pd.concat(frames, ignore_index=True).to_parquet(out / 'quotes.parquet', index=False)
    (out / 'actions.json').write_text(json.dumps(events, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    body = dict(schema='trend_early_33_quotes.v1', status='prepared_not_admitted', code_ref=file_ref(__file__),
                source_acquisition_ref=latest_ref, source_receipts_ref=latest['receipts_ref'], source_refs=source_refs,
                issuer_event_proofs=proofs, halt_events_ref=halt_ref, added_halt_event=halts[-1],
                reports=reports, changes=changes, resumed_provider_adjustments=resumed,
                quotes_ref=file_ref(out / 'quotes.parquet'), actions_ref=file_ref(out / 'actions.json'),
                observed_signal_bars=native, provider_api_calls=0, public_source_requests=0, candidate_returns_computed=0,
                boundary='Thirty selected ETFs and three exchange-listed QDII LOFs use actual secondary-market quotes, never fund NAV proxies. '
                'Issuer splits/cash dates are explicit; provider factors retain original observed signals, not account share multipliers. '
                'Known halts block their actual execution interval, with full halts excluded from observed native bars. '
                'Prepared source checks are not formal admission, historical first-publication certification, exhaustive halt absence or opening depth proof.')
    (out / 'preparation.json').write_text(json.dumps(body, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(symbols=len(reports), events=len(events), halts=len(changes), status=body['status'])), flush=True)


if __name__ == '__main__':
    main()

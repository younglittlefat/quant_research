"""Prepare seven blocked ETF sources from exact issuer evidence; no NAV replay."""
from pathlib import Path
import argparse
import json
import shutil

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref, read_reference

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1/input-preparation'
OLD = ROOT / 'artifacts/trend-continuous-v1'
SNAPSHOT = Path('D:/git/quant-research/artifacts/snapshots-v3/etf')
REPAIR193 = Path('D:/bt_shared_data/agent_reviews/aer193-realassets/expanded193/source/r02_boundary_repair_v1')
CAPTURE194 = Path('D:/bt_shared_data/agent_reviews/aer194-broad/20260909/backtest_ready_v1/capture')
SYMBOLS = ['159915.SZ', '159919.SZ', '159948.SZ', '512170.SH', '512480.SH', '512600.SH', '513500.SH']


def prepare(root):
    old_gate = read_reference(json.loads((OLD / 'source-admission-latest.json').read_text(encoding='utf-8'))['admission_ref'])
    receipts_ref = json.loads((OLD / 'source-probe-latest.json').read_text(encoding='utf-8'))['receipts_ref']
    receipts = {r['id']: r for r in read_reference(receipts_ref)}
    source_refs = []

    def table(key):
        receipt = receipts[key]
        assert receipt['status'] == 'returned' and receipt['rows'] < receipt['cap']
        reference = receipt['data_ref']
        assert file_ref(reference['path'])['sha256'] == reference['sha256']
        source_refs.append(dict(id=key, ref=reference))
        return pd.read_parquet(reference['path'])

    def copy_proof(path, expected=None):
        reference = file_ref(path)
        if expected:
            assert reference['sha256'] == expected
        target = root / 'proofs' / reference['sha256']
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(path, target)
        return dict(original=reference, recovered=file_ref(target))

    calendar = table('calendar')
    sessions = pd.DatetimeIndex(pd.to_datetime(calendar.loc[calendar.is_open.eq(1), 'cal_date'])).sort_values()
    basic = table('fund_basic').set_index('ts_code')
    etf_basic = table('etf_basic').set_index('ts_code')
    all_events = read_reference(old_gate['data_refs']['events'])
    events = [e for e in all_events if e['symbol'] in SYMBOLS]
    old_proofs = read_reference(old_gate['data_refs']['event_proofs'])
    split_declarations = json.loads((SNAPSHOT / 'actions_share_actions.json').read_text(encoding='utf-8'))
    declared = {e['source_sha256']: e for e in split_declarations}
    recovered_513500 = OUT / 'etf-split-proof-513500-v1/513500.pdf'
    proofs = {}
    for event in events:
        if not '2020-08-13' <= event['ex_date'] <= '2026-09-08':
            continue
        digest = event['source_sha256']
        if digest in proofs:
            continue
        if digest in old_proofs:
            path = old_proofs[digest]['path']
        elif event['symbol'] == '513500.SH':
            path = recovered_513500
        else:
            path = declared[digest]['source_path']
        proofs[digest] = copy_proof(path, digest)

    raw_159915 = json.loads((REPAIR193 / 'official_szse_attachment_receipt.json').read_text(encoding='utf-8'))
    halt_proofs = []
    for receipt in raw_159915['records']:
        halt_proofs.append(dict(receipt=receipt, proof=copy_proof(receipt['path'], receipt['sha256'])))
    original_cash_receipt = json.loads((CAPTURE194 / 'announcements/receipt.json').read_text(encoding='utf-8'))
    cash_proof = next(r for r in original_cash_receipt['items'] if r.get('chunk_id') == '159919_cash_ex_20210913.html')
    cash_proof = dict(receipt=cash_proof, proof=copy_proof(cash_proof['source_path'], cash_proof['source_sha256']))
    suspension_path = Path('D:/git/quant-research/artifacts/aer-liquidity-repair-v1/suspensions.json')
    suspension = json.loads(suspension_path.read_text(encoding='utf-8'))
    assert suspension['code'] == '159948.SZ' and suspension['reviewed'] is True
    for reference in suspension['source_refs']:
        copy_proof(reference['path'], reference['sha256'])
    full_halts = {('159915.SZ', pd.Timestamp('2021-02-08'))}
    partial_halts = {('159915.SZ', pd.Timestamp('2021-02-09'))}
    for r in suspension['events']:
        target = full_halts if r['kind'] == 'full_session' else partial_halts
        assert r['kind'] in ['full_session', 'opening_hour']
        target.add(('159948.SZ', pd.Timestamp(r['date'])))
    split_halts = {('512170.SH', pd.Timestamp('2021-02-24')),
                   ('512480.SH', pd.Timestamp('2021-03-26')),
                   ('512600.SH', pd.Timestamp('2021-08-13')),
                   ('513500.SH', pd.Timestamp('2022-03-29'))}
    full_halts |= split_halts
    projections, reports, changes, resumed_adjustments = [], [], [], []
    cash_corrections = []
    for code in SYMBOLS:
        raw = table('fund_daily-' + code).copy()
        adjustment = table('fund_adj-' + code).copy()
        limits = table('etf_limit-' + code).copy()
        dividends = table('fund_div-' + code).copy()
        for frame in [raw, adjustment, limits]:
            frame['trade_date'] = pd.to_datetime(frame.trade_date)
            assert frame.ts_code.eq(code).all() and frame.trade_date.is_unique
        raw = raw.sort_values('trade_date').set_index('trade_date')
        original = raw.copy()
        raw = raw.join(adjustment.set_index('trade_date')[['adj_factor']])
        raw = raw.join(limits.set_index('trade_date')[['up_limit', 'down_limit']])
        observed_factors = raw.adj_factor.copy()
        listing = pd.Timestamp(basic.at[code, 'list_date'])
        assert listing == pd.Timestamp(etf_basic.at[code, 'list_date'])
        expected = sessions[(sessions >= max(listing, pd.Timestamp('2020-08-13'))) & (sessions <= '2026-09-08')]
        missing = expected.difference(raw.index)
        assert all((code, d) in full_halts for d in missing), (code, missing)
        symbol_events = [e for e in events if e['symbol'] == code]
        # Preserve source OHLC separately; a partial-session first trade is not a 09:30 mark.
        for column in ['open', 'high', 'low', 'close', 'pre_close', 'vol', 'amount', 'adj_factor']:
            raw['observed_' + column] = raw[column]
        raw['valuation_only'] = False
        raw['opening_halt'] = False
        raw['full_session_halt'] = False
        for day in sorted(d for symbol, d in full_halts if symbol == code):
            assert day not in raw.index, (code, day, 'halt conflicts with an actual trade row')
            previous = raw.loc[raw.index < day].iloc[-1]
            on_day = [e for e in symbol_events if pd.Timestamp(e['ex_date']) == day]
            assert all(e['kind'] == 'split' for e in on_day)
            ratio = np.prod([float(e['share_ratio']) for e in on_day])
            if (code, day) in split_halts:
                assert len(on_day) == 1 and ratio > 1
                resume = original.index[original.index > day][0]
                previous_actual_day = original.index[original.index < day][-1]
                provider_ratio = float(observed_factors.loc[resume] / observed_factors.loc[previous_actual_day])
                reference_ratio = float(original.loc[previous_actual_day, 'close'] / original.loc[resume, 'pre_close'])
                assert abs(provider_ratio - reference_ratio) < .00011
                resumed_adjustments.append(dict(symbol=code, split_date=str(day.date()), resume_date=str(resume.date()),
                                                issuer_share_ratio=ratio, provider_adjustment_ratio=provider_ratio,
                                                prior_close_to_resume_reference_ratio=reference_ratio,
                                                policy='Preserve original observed signal factor; never use it as the share multiplier or backfill the earlier halt day from the later resume reference.'))
            mark = float(previous['close']) / ratio
            row = previous.copy()
            row[['open', 'high', 'low', 'close', 'pre_close']] = mark
            row[['vol', 'amount', 'change', 'pct_chg']] = 0.
            row['adj_factor'] = float(previous['adj_factor']) * ratio
            row[['up_limit', 'down_limit']] = np.nan
            row[[c for c in raw.columns if c.startswith('observed_')]] = np.nan
            row[['valuation_only', 'opening_halt', 'full_session_halt']] = True
            raw.loc[day] = row
            raw = raw.sort_index()
            changes.append(dict(symbol=code, date=str(day.date()), kind='full_halt_valuation',
                                prior_close=float(previous['close']), ratio=ratio, valuation_price=mark,
                                adjusted_value_difference=mark * float(row['adj_factor']) -
                                float(previous['close']) * float(previous['adj_factor'])))
        for day in sorted(d for symbol, d in partial_halts if symbol == code):
            assert day in original.index and not any(pd.Timestamp(e['ex_date']) == day for e in symbol_events)
            previous = raw.loc[raw.index < day].iloc[-1]
            raw.loc[day, 'open'] = float(previous['close'])
            raw.loc[day, ['valuation_only', 'opening_halt']] = True
            changes.append(dict(symbol=code, date=str(day.date()), kind='partial_halt_opening_mark',
                                observed_first_trade_open=float(original.loc[day, 'open']),
                                valuation_open=float(previous['close']), close=float(raw.loc[day, 'close'])))
        # The exchange notice identifies one Sep13 event. The provider's extra Sep10 row is a duplicate with a wrong ex-date.
        if code == '159919.SZ':
            wrong = dividends.ex_date.eq('20210910') & dividends.record_date.eq('20210910') & dividends.div_cash.eq(.07)
            assert wrong.sum() == 1
            cash_corrections.extend(json.loads(dividends.loc[wrong].to_json(orient='records')))
            dividends = dividends.loc[~wrong].copy()
        vendor_cash = {(str(r.ex_date), float(r.div_cash), str(r.record_date), str(r.pay_date))
                       for r in dividends.itertuples() if r.ex_date and '20200813' <= str(r.ex_date) <= '20260908'}
        frozen_cash = {(e['ex_date'].replace('-', ''), float(e['cash_per_share']),
                        e['record_date'].replace('-', ''), e['pay_date'].replace('-', ''))
                       for e in symbol_events if e['kind'] == 'cash_dividend' and '2020-08-13' <= e['ex_date'] <= '2026-09-08'}
        assert vendor_cash == frozen_cash, (code, vendor_cash ^ frozen_cash)
        raw['volume_shares'] = raw.vol * 100
        raw['amount_cny'] = raw.amount * 1000
        raw['adjusted_close'] = raw.close * raw.adj_factor
        raw['listed_date'] = listing
        raw['source_admitted'] = False
        raw['source_checks_passed'] = True
        sample = raw.loc[expected]
        numeric = sample[['open', 'high', 'low', 'close', 'pre_close', 'adj_factor']].astype(float)
        assert np.isfinite(numeric).all().all() and numeric.gt(0).all().all()
        assert sample.loc[~sample.valuation_only, ['up_limit', 'down_limit']].notna().all().all()
        assert np.isfinite(sample[['vol', 'amount']]).all().all() and sample[['vol', 'amount']].ge(0).all().all()
        original_sample = original.loc[original.index.intersection(expected)]
        assert (original_sample.high + 1e-8 >= original_sample[['open', 'close', 'low']].max(axis=1)).all()
        assert (original_sample.low - 1e-8 <= original_sample[['open', 'close', 'high']].min(axis=1)).all()
        jumps = raw.adj_factor.pct_change(fill_method=None).abs()
        explained_days = {pd.Timestamp(e['ex_date']) for e in symbol_events}
        explained_days |= {pd.Timestamp(r['resume_date']) for r in resumed_adjustments if r['symbol'] == code}
        unexpected = [str(d.date()) for d in jumps[jumps > .005].index
                      if d >= pd.Timestamp('2020-08-13') and d not in explained_days]
        assert not unexpected, (code, unexpected)
        unchanged = ['high', 'low', 'close', 'pre_close', 'vol', 'amount']
        pd.testing.assert_frame_equal(raw.loc[original.index, unchanged], original[unchanged], check_dtype=False, check_exact=True)
        raw.to_parquet(root / (code + '.parquet'))
        # Native strategies historically had no bar on a full halt. Keep that observation clock.
        signal = original[['open', 'high', 'low', 'close']].mul(observed_factors, axis=0)
        signal.columns = [c.title() for c in signal.columns]
        signal['Volume'] = original.vol * 100
        signal.to_parquet(root / (code + '-observed-signal-bars.parquet'))
        projections.append(raw.reset_index())
        reports.append(dict(symbol=code, expected_sessions=len(expected), source_checks_passed=True,
                            source_admitted=False, source_current_revision=True,
                            full_halts=sorted(str(d.date()) for s, d in full_halts if s == code),
                            partial_opening_halts=sorted(str(d.date()) for s, d in partial_halts if s == code),
                            corporate_events=len(symbol_events), unexplained_factor_dates=unexpected))
    pd.concat(projections, ignore_index=True).to_parquet(root / 'quotes.parquet', index=False)
    (root / 'events.json').write_text(json.dumps(events, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    body = dict(schema='trend_etf_source_repair_preparation.v1', status='prepared_not_admitted',
                code_ref=file_ref(__file__), source_receipts_ref=receipts_ref, source_refs=source_refs,
                old_admission=old_gate['data_refs'], issuer_event_proofs=proofs, halt_159915_proofs=halt_proofs,
                cash_159919_proof=cash_proof, suspension_159948_ref=file_ref(suspension_path),
                symbols=reports, projections=changes, resumed_provider_adjustments=resumed_adjustments,
                discarded_provider_duplicate_rows=cash_corrections,
                quotes_ref=file_ref(root / 'quotes.parquet'), events_ref=file_ref(root / 'events.json'),
                provider_api_calls=0, public_source_requests=0, candidate_returns_computed=0,
                boundary='Only documented halts receive marks. Full split-day valuation divides prior price by the issuer ratio '
                'and multiplies the valuation factor by it; no fake trade or return is inserted. Original observed signal bars '
                'retain their provider factors and contain no artificial halt bar. A resumed reference-price factor is '
                'separately reconciled and is never substituted for the issuer share ratio. Partial-day actual closes and observed '
                'signal OHLC stay available, but valuation_only prevents 09:30 trading. This scope is for opening-only ETF '
                'accounts, not intraday routing. Exact historic opening depth, exhaustive absence of other partial halts and '
                'first-publication vintage are not certified. Formal source admission and account validation must be registered separately.')
    (root / 'preparation.json').write_text(json.dumps(body, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')
    print(json.dumps(dict(symbols=reports, projections=changes, provider_duplicate_rows=len(cash_corrections)), indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    root = Path(args.out)
    assert not root.exists()
    root.mkdir(parents=True)
    prepare(root)


if __name__ == '__main__':
    main()

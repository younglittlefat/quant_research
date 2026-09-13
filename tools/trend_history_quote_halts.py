"""Prepare the existing 62 ETF sources with explicit known halt intervals, no NAV."""
from collections import Counter
from pathlib import Path
import argparse
import json
import shutil

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref, read_reference


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    root = Path(args.out)
    assert not root.exists()
    root.mkdir(parents=True)
    shutil.copyfile(__file__, root / Path(__file__).name)
    base = Path(__file__).resolve().parents[1] / 'artifacts'
    prep = base / 'trend-history-capital-v1/input-preparation'
    old_ref = json.loads((base / 'trend-continuous-v1/source-admission-latest.json').read_text(encoding='utf-8'))['admission_ref']
    old = read_reference(old_ref)
    seven_path = prep / 'etf-source-repair-v2/preparation.json'
    seven = json.loads(seven_path.read_text(encoding='utf-8'))
    halt_path = prep / 'etf-halt-events-v1/events.json'
    halt = json.loads(halt_path.read_text(encoding='utf-8'))
    for reference in [old['data_refs']['quotes'], seven['quotes_ref']]:
        assert file_ref(reference['path'])['sha256'] == reference['sha256']
    original = pd.read_parquet(old['data_refs']['quotes']['path'])
    repaired = pd.read_parquet(seven['quotes_ref']['path'])
    repaired_symbols = set(repaired.ts_code)
    quotes = pd.concat([original.loc[~original.ts_code.isin(repaired_symbols)], repaired], ignore_index=True)
    assert quotes.ts_code.nunique() == 62
    calendar = pd.DatetimeIndex(read_reference(old['data_refs']['calendar'])['sessions'])
    actions = read_reference(old['data_refs']['events'])
    for column in ['open', 'high', 'low', 'close', 'pre_close', 'vol', 'amount', 'adj_factor']:
        observed = 'observed_' + column
        mask = ~quotes.ts_code.isin(repaired_symbols) & ~quotes.valuation_only
        quotes.loc[mask, observed] = quotes.loc[mask, column]
    for column in ['opening_halt', 'full_session_halt']:
        quotes[column] = quotes[column].fillna(False).astype(bool)
    quotes['afternoon_halt'] = False
    reports, projected, changes, signal_refs = [], [], [], []
    for code, rows in quotes.groupby('ts_code', sort=True):
        frame = rows.sort_values('trade_date').set_index('trade_date').copy()
        assert frame.index.is_unique
        untouched = frame.copy()
        signal = frame.loc[frame.observed_close.notna(), ['observed_open', 'observed_high', 'observed_low', 'observed_close']]
        signal = signal.mul(frame.loc[signal.index, 'observed_adj_factor'], axis=0)
        signal.columns = ['Open', 'High', 'Low', 'Close']
        signal['Volume'] = frame.loc[signal.index, 'observed_vol'] * 100
        signal.to_parquet(root / (code + '-observed-signal-bars.parquet'))
        signal_refs.append(dict(symbol=code, ref=file_ref(root / (code + '-observed-signal-bars.parquet'))))
        code_halts = [e for e in halt['events'] if e['symbol'] == code]
        for event in code_halts:
            date = pd.Timestamp(event['date'])
            kind = event['kind']
            if kind == 'full_session':
                if date in frame.index:
                    assert bool(frame.at[date, 'valuation_only']) and float(frame.at[date, 'vol']) == 0, (code, date)
                    frame.loc[date, ['full_session_halt', 'opening_halt']] = True
                    changes.append(dict(symbol=code, date=event['date'], kind=kind, action='retain_previously_evidenced_valuation'))
                else:
                    assert not any(e['symbol'] == code and e['ex_date'] == event['date'] for e in actions), (code, date)
                    previous = frame.loc[frame.index < date].iloc[-1]
                    row = previous.copy()
                    mark = float(previous['close'])
                    row[['open', 'high', 'low', 'close', 'pre_close']] = mark
                    row[['vol', 'amount', 'change', 'pct_chg', 'volume_shares', 'amount_cny']] = 0.
                    row[['up_limit', 'down_limit']] = np.nan
                    row[[c for c in frame if c.startswith('observed_')]] = np.nan
                    row[['valuation_only', 'opening_halt', 'full_session_halt']] = True
                    row['afternoon_halt'] = False
                    row['adjusted_close'] = mark * float(row['adj_factor'])
                    frame.loc[date] = row
                    frame = frame.sort_index()
                    changes.append(dict(symbol=code, date=event['date'], kind=kind, action='insert_evidenced_valuation', price=mark))
            elif kind == 'opening_hour':
                assert date in frame.index and pd.notna(frame.at[date, 'observed_close']), (code, date)
                assert not any(e['symbol'] == code and e['ex_date'] == event['date'] for e in actions), (code, date)
                mark = float(frame.loc[frame.index < date, 'close'].iloc[-1])
                frame.loc[date, 'open'] = mark
                frame.loc[date, ['valuation_only', 'opening_halt']] = True
                changes.append(dict(symbol=code, date=event['date'], kind=kind, action='opening_valuation_only',
                                    observed_first_trade=float(frame.at[date, 'observed_open']), opening_mark=mark))
            else:
                assert kind == 'afternoon_to_close' and date in frame.index
                assert not bool(frame.at[date, 'opening_halt'])
                frame.at[date, 'afternoon_halt'] = True
                changes.append(dict(symbol=code, date=event['date'], kind=kind, action='opening_allowed_closing_execution_blocked'))
        for column in ['high', 'low', 'close', 'pre_close', 'vol', 'amount', 'adj_factor']:
            pd.testing.assert_series_equal(frame.loc[untouched.index, column], untouched[column], check_exact=True, check_dtype=False)
        actual_days = frame.observed_close.notna()
        assert frame.loc[actual_days, 'close'].eq(frame.loc[actual_days, 'observed_close']).all()
        assert frame.loc[actual_days, 'vol'].eq(frame.loc[actual_days, 'observed_vol']).all()
        assert not frame.loc[frame.full_session_halt, 'observed_close'].notna().any()
        listing = pd.Timestamp(frame.listed_date.iloc[0])
        expected = calendar[(calendar >= max(listing, pd.Timestamp('2020-08-13'))) & (calendar <= '2026-09-08')]
        missing = expected.difference(frame.index)
        sample = frame.loc[frame.index.intersection(expected)]
        numeric = sample[['open', 'high', 'low', 'close', 'pre_close', 'adj_factor']].astype(float)
        assert np.isfinite(numeric).all().all() and numeric.gt(0).all().all(), code
        assert np.isfinite(sample[['vol', 'amount']]).all().all() and sample[['vol', 'amount']].ge(0).all().all(), code
        assert sample.loc[~sample.valuation_only, ['up_limit', 'down_limit']].notna().all().all(), code
        old_report = next(r for r in old['symbols'] if r['symbol'] == code)
        if code in repaired_symbols:
            assert next(r for r in seven['symbols'] if r['symbol'] == code)['source_checks_passed']
        else:
            assert set(old_report['blockers']) <= {'unexplained_missing_daily_quotes'}, (code, old_report['blockers'])
        frame['source_admitted'] = False
        frame['source_checks_passed'] = len(missing) == 0
        frame.to_parquet(root / (code + '.parquet'))
        projected.append(frame.reset_index())
        reports.append(dict(symbol=code, source_checks_passed=len(missing) == 0, source_admitted=False,
                            expected_sessions=len(expected), observed_sessions=len(sample),
                            missing_dates=[str(d.date()) for d in missing],
                            known_halts=Counter(e['kind'] for e in code_halts),
                            prior_blockers=old_report['blockers']))
    assert [r['symbol'] for r in reports if not r['source_checks_passed']] == ['510190.SH']
    assert next(r for r in reports if r['symbol'] == '510190.SH')['missing_dates'] == ['2022-03-02']
    pd.concat(projected, ignore_index=True).to_parquet(root / 'quotes.parquet', index=False)
    (root / 'actions.json').write_text(json.dumps(actions, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    body = dict(schema='trend_known_halt_quotes.v1', status='prepared_not_admitted', code_ref=file_ref(__file__),
                original_admission_ref=old_ref, seven_symbol_preparation_ref=file_ref(seven_path),
                halt_events_ref=file_ref(halt_path), quotes_ref=file_ref(root / 'quotes.parquet'),
                actions_ref=file_ref(root / 'actions.json'), observed_signal_bars=signal_refs,
                reports=reports, changes=changes, pending_halt_symbols=sorted({e['symbol'] for e in halt['events']} - set(quotes.ts_code)),
                candidate_returns_computed=0, provider_api_calls=0, public_source_requests=0,
                boundary='Prepares 62 existing sources; 61 have complete evaluated sessions under the existing checks. '
                '510190 on 2022-03-02 remains unfilled and unqualified. This does not certify first-publication vintages, '
                'exhaustive halt absence, opening liquidity depth, or candidate eligibility. valuation_only is for opening '
                'execution; afternoon_halt additionally blocks close routing. All observed prices and native signal bars '
                'retain their actual observation clocks. No source admission or new NAV was performed.')
    (root / 'preparation.json').write_text(json.dumps(body, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(symbols=len(reports), passed=sum(r['source_checks_passed'] for r in reports),
                         changes=len(changes), pending_halt_symbols=body['pending_halt_symbols']), ensure_ascii=False))


if __name__ == '__main__':
    main()

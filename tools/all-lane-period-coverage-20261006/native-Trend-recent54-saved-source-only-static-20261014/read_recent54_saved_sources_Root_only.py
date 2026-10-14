"""Default STOP. Read existing exact recent54 source bytes; never prepare or replay."""
from pathlib import Path
import argparse
import hashlib
import json
import os

P = Path('D:/git/quant-research-period-coverage-20261006')
INPUTS = Path('D:/git/quant-research-period-history-scopes-20261006/reports/all-lane-period-coverage-20261006/native-Trend-recent54-saved-source-only-static-20261014/frozen-original-source-inputs.json')
INPUTS_SHA = '376f8c14e837bfbcc1bf11d99fa96e872bbe3b2166c0536ce378a17a3f7c43b2'
CID = '24018fa58e898d6446064e586831ff8a5d356dcb2f492ea700ae04e6f2ee59cf'
SELECTED = [('I28-B01', 0.31460820511546433), ('I35-B02', 0.3156867668528198), ('I40-02', 0.31664432687689387)]


def verify(r):
    p = Path(r['path'])
    assert p.is_file(), ('Missing exact ref', r)
    assert hashlib.sha256(p.read_bytes()).hexdigest() == r['sha256'], ('SHA differs', r)
    if 'bytes' in r:
        assert p.stat().st_size == r['bytes'], ('Bytes differ', r)
    return p


def read(r):
    return json.loads(verify(r).read_text(encoding='utf-8'))


def local_ref(p):
    p = Path(p).resolve()
    return {'path': str(p), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'bytes': p.stat().st_size}


def main(a):
    assert Path.cwd().resolve() == P.resolve()
    assert Path(os.environ['PYTHONPATH']).resolve() == (P/'src').resolve()
    assert os.sys.executable.lower().replace('\\', '/') == 'd:/miniconda3/envs/backtesting/python.exe'
    assert not os.sys.flags.optimize
    q = read({'path': a.request, 'sha256': a.request_sha})
    assert q['schema'] == 'Root_recent54_saved_source_only_authorization_v1'
    assert q['author'] == '/root' and q['status'] == 'authorized_saved_source_read_only'
    assert q['actual_Root_original_definition_and_checker_read'] is True
    assert q['actual_Root_unique_Python_window_verified'] is True
    assert q['source_only_authorized'] is True
    assert all(q[k] is False for k in ('target_generation_authorized', 'PUBLIC_prepare_authorized', 'financial_calls_authorized', 'Source_changes_authorized', 'central_research_writes_authorized'))
    assert q['helper_ref'] == local_ref(__file__)
    assert q['input_ref'] == local_ref(INPUTS) and q['input_ref']['sha256'] == INPUTS_SHA
    original = read(q['input_ref'])
    assert original['candidate_id'] == CID and len(original['canonical_eight_windows']) == 8
    assert original['initial_cash'] == 100000 and original['statistics']['bootstrap_draws'] == 10000
    assert original['calibration_start'] == '2020-08-14' and original['calibration_end'] == '2024-09-06'
    # Verify every explicitly observed original/CAS same-byte binding, never search
    # or restore a retired file and never substitute an embedded plan for bytes.
    registry = {}
    checked_refs = []
    for binding in original['transport']:
        source, resolved = binding['original_ref'], binding['resolved_ref']
        assert resolved is not None, ('Exact bytes unavailable', source)
        verify(resolved)
        assert resolved['sha256'] == source['sha256']
        if Path(source['path']).is_file():
            verify(source)  # A changed live literal must STOP, not fall back to CAS.
        key = (source['path'], source['sha256'])
        assert key not in registry or registry[key] == resolved
        registry[key] = resolved
        checked_refs.append(binding)

    def bound(r):
        key = (r['path'], r['sha256'])
        assert key in registry, ('No explicit transport', r)
        return registry[key]

    # Only the public pure identity function. Do not import historical policies,
    # providers, engines, CLI, CentralStore, runner, or any account helper.
    from quant_research.continuity.delivery import candidate_identity
    from quant_research.core.experiment import canonical_hash
    import numpy as np
    import pandas as pd
    status = read(bound(original['original_status_ref']))
    for row in original['original_trials']:
        trial = status['state']['trials'][row['trial_id']]
        assert trial['experiment'] == row['experiment']
        assert trial['plan_hash'] == row['plan_hash'] and trial['planned_at'] == row['planned_at']
        assert candidate_identity(trial['experiment']) == CID
    assert status['state']['trials']['TREND-RISK-RECENT-54']['status'] == 'blocked'
    corrected = status['state']['trials']['TREND-RISK-RECENT-54C']
    assert corrected['status'] == 'completed' and corrected['repair_of'] == 'TREND-RISK-RECENT-54'
    assert corrected['experiment'] == original['corrected_experiment']
    contract = read(bound(original['contract_ref']))
    runtime = read(bound(original['runtime_ref']))
    screening = read(bound(original['screening_ref']))
    policies = read(bound(original['policies_ref']))
    assert contract['initial_cash'] == runtime['initial_cash'] == 100000
    assert contract['cohorts'] == original['original_cohorts']
    assert contract['calibration_end'] == original['calibration_end']
    assert contract['statistics'] == original['statistics']
    assert contract['reused_screening_ref']['sha256'] == original['screening_ref']['sha256']
    assert [(s['definition_id'], s['k']) for s in screening['selected']] == SELECTED
    assert all(s['calibration_sessions'] == 988 for s in screening['selected'])
    dates = pd.DatetimeIndex(runtime['dates'])
    assert dates.is_unique and dates.is_monotonic_increasing
    assert dates[0].date().isoformat() == '2020-08-13' and dates[-1].date().isoformat() == '2026-09-08'
    quotes_ref = runtime['sources']['quotes']
    quotes = pd.read_parquet(verify(bound(quotes_ref)))
    assert {'trade_date', 'ts_code', 'close', 'source_admitted'} <= set(quotes.columns)
    assert ('volume_shares' in quotes) or ('volume' in quotes)
    quotes = quotes.copy()
    quotes['trade_date'] = pd.to_datetime(quotes['trade_date'])
    assert not quotes.duplicated(['trade_date', 'ts_code']).any()
    admitted = quotes[quotes['source_admitted']].copy()
    volume = admitted['volume_shares'] if 'volume_shares' in admitted else admitted['volume']
    halt = admitted['full_session_halt'] if 'full_session_halt' in admitted else admitted.get('valuation_only', pd.Series(False, index=admitted.index))
    available = admitted['close'].gt(0) & np.isfinite(admitted['close']) & volume.gt(0) & ~halt
    admitted['original_formation_available'] = available
    # This is a measured raw-source diagnostic, NOT a new 63-session rule or
    # proof of all inner policy features, adjusted returns, PIT, or implementability.
    observations = []
    for row in original['records']:
        fixed, record = row['fixed_selection'], row['original_policy_record']
        did = fixed['definition_id']
        matches = [p for p in policies['records'] if p['definition_id'] == did and p['role'] == 'candidate']
        assert len(matches) == 1 and matches[0] == record
        assert record['targets_ref']['sha256'] == fixed['targets_verified_CAS_ref']['sha256']
        target = pd.read_parquet(verify(bound(fixed['targets_verified_CAS_ref'])))
        assert 'formation_date' in target.columns
        target_dates = pd.DatetimeIndex(target['formation_date'])
        assert target_dates.is_unique and target_dates.is_monotonic_increasing
        symbols = record['execution_policy']['symbol_order']
        assert list(target.drop(columns='formation_date').columns) == symbols
        assert np.isfinite(target.drop(columns='formation_date').to_numpy(float)).all()
        assert target_dates[0].date().isoformat() == record['first_formation']
        assert target_dates[-1].date().isoformat() == record['last_formation']
        assert record['source_end'] == '2026-09-08'
        for formation in ('2024-09-06', '2025-09-08'):
            prefix = dates[dates <= formation][-63:]
            assert len(prefix) == 63 and prefix[-1].date().isoformat() == formation
            by_symbol = []
            for symbol in symbols:
                raw = admitted[admitted.ts_code.eq(symbol)]
                part = raw[raw.trade_date.isin(prefix)]
                first_2025 = raw[raw.trade_date.dt.year.eq(2025)].trade_date.min()
                by_symbol.append({'symbol': symbol, 'prefix_sessions': 63,
                    'actual_source_rows': len(part), 'original_formation_available_rows': int(part.original_formation_available.sum()),
                    'first_admitted_quote': None if raw.empty else str(raw.trade_date.min().date()),
                    'first_2025_admitted_quote': None if pd.isna(first_2025) else str(first_2025.date()),
                    'finite_positive_close_rows': int((np.isfinite(part.close) & part.close.gt(0)).sum())})
            observations.append({'definition_id': did, 'formation': formation,
                'T_prefix_start': str(prefix[0].date()), 'T_prefix_end': str(prefix[-1].date()),
                'counts_are_not_new_admission_rule': True, 'symbols': by_symbol})
    events = read(bound(runtime['sources']['events']))
    assert isinstance(events, list)
    assert all('symbol' in e and 'ex_date' in e for e in events)
    for cohort in contract['cohorts']:
        marks = dates[(dates >= cohort['formation_start']) & (dates <= cohort['end_date'])]
        assert len(marks) == cohort['expected_return_sessions'] + 1
        assert marks[0].date().isoformat() == cohort['formation_start']
        assert marks[1].date().isoformat() == cohort['start_date']
    scope_calendar = read(bound(original['official_scope_calendar_ref']))
    official_days = pd.DatetimeIndex([r['date'] for r in scope_calendar['rows'] if r['is_open']])
    assert official_days.is_unique and official_days.is_monotonic_increasing
    tail = official_days[(official_days > dates[-1]) & (official_days <= '2026-09-30')]
    assert len(tail) == 15
    canonical_start_observations = []
    for cell in original['canonical_eight_windows']:
        start = pd.Timestamp(cell['window']['start'])
        prefix = official_days[official_days <= start][-63:]
        canonical_start_observations.append({'cohort': cell['cohort'], 'window': cell['window'],
            'official_prefix_marks': len(prefix), 'saved_runtime_prefix_marks': int(dates.isin(prefix).sum()),
            'not_63_policy_feature_or_PIT_certification': True})
    # Full historical scope stays intact. No shortening or target ffill occurs.
    source_tail = [{'cohort': c['cohort'], 'window': c['window'], 'extends_beyond_saved_source': c['window']['end'] > str(dates[-1].date())}
                   for c in original['canonical_eight_windows']]
    out = Path(q['output_directory'])
    assert str(out.resolve()) == str(Path(a.out).resolve()) and not out.exists()
    out.mkdir(parents=True)
    result = {'schema': 'recent54_actual_saved_source_read_only_v1',
        'status': 'saved_sources_read_only_not_PUBLIC_PURE_or_source_admission', 'author': '/root',
        'candidate_id': CID, 'input_ref': q['input_ref'], 'request_ref': local_ref(a.request),
        'helper_ref': local_ref(__file__), 'initial_cash': 100000, 'bootstrap_draws': 10000,
        'calibration_end': contract['calibration_end'], 'fixed_selection': SELECTED,
        'original_experiment_sha256': canonical_hash(original['corrected_experiment']),
        'original_source_clock': runtime['source_clock'], 'runtime_calendar_start': str(dates[0].date()),
        'runtime_calendar_end': str(dates[-1].date()), 'observations': observations,
        'actual_official_tail15_after_saved_source': tail.strftime('%Y-%m-%d').tolist(),
        'canonical_start_source_observations': canonical_start_observations,
        'quotes_rows': len(quotes), 'admitted_quote_rows': len(admitted), 'events_count': len(events),
        'checked_transport_refs': checked_refs, 'full_eight_windows_source_tail': source_tail,
        'existing_PUBLIC_eight_window_receipts_present': False,
        'source_record_provenance_receipts': [r['original_policy_record'] for r in original['records']],
        'raw_quotes_are_not_first_publication_PIT_or_feature_recovery': True,
        'current_missing_verified': False, 'Root_source_adoption': False, 'PUBLIC_binding': False,
        'scientific_promotion': False, 'N_increment': 0, 'targets_generated': 0, 'accounts_created': 0,
        'API_calls': 0, 'Central_calls': 0, 'Source_changes': 0, 'financial_calls': 0}
    (out/'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--Root-source-only', action='store_true', dest='Root_source_only')
    parser.add_argument('--request'); parser.add_argument('--request-sha'); parser.add_argument('--out')
    args = parser.parse_args()
    if not args.Root_source_only:
        parser.exit(message='DEFAULT STOP: Root actual saved-source-only authorization required.\n')
    if not all((args.request, args.request_sha, args.out)):
        parser.error('Exact Root request/SHA and unused output leaf required.')
    main(args)
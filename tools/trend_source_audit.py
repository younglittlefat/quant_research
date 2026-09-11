"""Calendar, issuer-event and byte-level data admission before strategy design."""
from pathlib import Path
import shutil
import time
import zipfile

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from quant_research.core.experiment import EvidenceError

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-continuous-v1'
TRIAL = 'TREND-DATA-AUDIT-09'


def ref(path):
    return {'path': str(Path(path).resolve()), 'sha256': file_hash(path)}


def normalize_events(snapshot, base):
    events = [dict(e) for e in base]
    for e in events:
        if 'source_sha256' not in e:
            e['source_sha256'] = file_hash(OUT/'base-recovery/corporate_actions.json')
            e['evidence_basis'] = 'original immutable Base event file; compare current raw fund_div independently'
    for e in read_json(snapshot.root/'actions_share_actions.json'):
        events.append({'symbol': e['ts_code'], 'kind': 'split', 'ex_date': e['effective_date'],
            'record_date': e['record_date'], 'known_date': e['known_date'],
            'share_ratio': str(e['ratio']), 'rounding': e.get('rounding', 'exact_integer'),
            'source_sha256': e['source_sha256'], 'source_url': e.get('source_uri'),
            'suspended': e.get('suspended')})
    basis = read_json(snapshot.root/'post_split_dividend_basis.json')
    for e in read_json(snapshot.root/'actions_cash_events.json'):
        action = basis.get(e['event_id'])
        events.append({'symbol': e['ts_code'], 'kind': 'cash_dividend',
            'ex_date': e['ex_date'], 'record_date': e['record_date'], 'pay_date': e['pay_date'],
            'known_date': e['known_date'], 'cash_per_share': e['cash_per_share'],
            'entitlement_basis': action,
            'source_sha256': e['source_sha256']})
    assert len({(e['symbol'], e['kind'], e['ex_date']) for e in events}) == len(events)
    return events


def audit(receipts, snapshot, root, partial_halts):
    by_id = {r['id']: r for r in receipts}
    assert len(by_id) == len(receipts)
    assert all(r['status'] == 'returned' and r['points'] <= 8000 and r['rows'] < r['cap'] for r in receipts)
    def table(key):
        r = by_id[key]
        frame = pd.read_parquet(verify_ref(r['data_ref'], ROOT))
        assert len(frame) == r['rows']
        return frame
    calendar = table('calendar')
    sessions = pd.DatetimeIndex(pd.to_datetime(calendar.loc[calendar.is_open.eq(1), 'cal_date'])).sort_values()
    assert sessions.is_unique
    basic = table('fund_basic').set_index('ts_code')
    etf_basic = table('etf_basic').set_index('ts_code')
    events = normalize_events(snapshot, read_json(OUT/'base-recovery/corporate_actions.json'))
    write_json(root/'corporate_actions.json', events)
    proofs = {}
    source_by_hash = {e['sha256']: snapshot.root/e['file'] for e in snapshot.manifest['entries'].values()}
    source_by_hash[file_hash(OUT/'base-recovery/corporate_actions.json')] = OUT/'base-recovery/corporate_actions.json'
    with zipfile.ZipFile(OUT/'base-recovery/frozen_inputs.zip') as archive:
        for name in archive.namelist():
            if 'corporate_action_notices/' in name:
                content = archive.read(name)
                import hashlib
                digest = hashlib.sha256(content).hexdigest()
                target = root/'proofs'/digest
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
                proofs[digest] = ref(target)
    missing_proofs = set()
    for e in events:
        digest = e['source_sha256']
        if digest in proofs:
            continue
        source = source_by_hash.get(digest)
        if source is None:
            try:
                source = CentralStore().resolve(digest)
            except EvidenceError as exc:
                if 'object is not registered' not in str(exc):
                    raise
                missing_proofs.add(digest)
                continue
        assert file_hash(source) == digest
        target = root/'proofs'/digest
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        proofs[digest] = ref(target)
    write_json(root/'event-proof-index.json', proofs)
    base_admission = read_json(OUT/'base-recovery/data_admission.json')
    verified_halts = {(r['symbol'], pd.Timestamp(d)) for r in base_admission['symbols'] for d in r['verified_halts']}
    # Partial-session histories stay outside this initial execution-data scope.
    # Their observed daily open cannot certify the planned 09:30 fill.
    partial_codes = {partial_halts['code']}
    reports, frames = [], []
    for code in sorted(r['params']['ts_code'] for r in receipts if r['endpoint'] == 'fund_daily'):
        quotes = table('fund_daily-'+code).copy()
        adj = table('fund_adj-'+code).copy()
        limits = table('etf_limit-'+code).copy()
        div = table('fund_div-'+code)
        blockers = []
        listing = pd.Timestamp(basic.loc[code, 'list_date'])
        if code not in etf_basic.index or pd.Timestamp(etf_basic.loc[code, 'list_date']) != listing:
            blockers.append('listing_identity_disagreement')
        for f in [quotes, adj, limits]:
            f['trade_date'] = pd.to_datetime(f.trade_date)
            if f.trade_date.duplicated().any() or not f.ts_code.eq(code).all():
                blockers.append('duplicate_or_wrong_symbol')
        quotes = quotes.sort_values('trade_date').set_index('trade_date')
        expected = sessions[(sessions >= max(listing, pd.Timestamp('2020-08-13'))) & (sessions <= '2026-09-08')]
        missing = expected.difference(quotes.index)
        unresolved = [d for d in missing if (code, d) not in verified_halts]
        if unresolved:
            blockers.append('unexplained_missing_daily_quotes')
        if code in partial_codes:
            blockers.append('known_partial_session_halts_need_execution_clock_proof')
        for day in missing:
            if (code, day) not in verified_halts:
                continue
            previous = quotes.loc[quotes.index < day].iloc[-1]
            quotes.loc[day] = previous
            quotes.loc[day, ['open', 'high', 'low', 'close', 'pre_close']] = previous['close']
            quotes.loc[day, ['vol', 'amount', 'change', 'pct_chg']] = 0.
        quotes = quotes.sort_index()
        quotes['valuation_only'] = [((code, d) in verified_halts) for d in quotes.index]
        quotes = quotes.join(adj.set_index('trade_date')[['adj_factor']], how='left')
        quotes = quotes.join(limits.set_index('trade_date')[['up_limit', 'down_limit']], how='left')
        # Only a proven full-day halt may inherit the preceding factor for valuation.
        quotes.loc[quotes.valuation_only, 'adj_factor'] = quotes.adj_factor.ffill().loc[quotes.valuation_only]
        sample = quotes.loc[quotes.index >= max(listing, pd.Timestamp('2020-08-13'))]
        numeric = sample[['open', 'high', 'low', 'close', 'pre_close', 'adj_factor']]
        if not (np.isfinite(numeric).all().all() and numeric.gt(0).all().all()):
            blockers.append('invalid_required_price_or_adjustment')
        if not ((sample.high+1e-8 >= sample[['open', 'close', 'low']].max(axis=1)).all() and
                (sample.low-1e-8 <= sample[['open', 'close', 'high']].min(axis=1)).all()):
            blockers.append('invalid_OHLC_order')
        if sample.loc[~sample.valuation_only, ['up_limit', 'down_limit']].isna().any().any():
            blockers.append('missing_daily_price_limits')
        if not (np.isfinite(sample[['vol', 'amount']]).all().all() and sample[['vol', 'amount']].ge(0).all().all()):
            blockers.append('invalid_volume_or_amount')
        symbol_events = [e for e in events if e['symbol'] == code]
        if any(e['source_sha256'] in missing_proofs for e in symbol_events):
            blockers.append('issuer_event_proof_not_in_archive')
        event_days = {pd.Timestamp(e['ex_date']) for e in symbol_events}
        factor_jumps = quotes.adj_factor.pct_change(fill_method=None).abs()
        unexplained_factor = [d for d in factor_jumps[factor_jumps > .005].index
            if d >= pd.Timestamp('2020-08-13') and d not in event_days]
        if unexplained_factor:
            blockers.append('unexplained_factor_event')
        vendor_cash = set()
        if len(div):
            for r in div.itertuples():
                if not r.ex_date or not ('20200813' <= str(r.ex_date) <= '20260908'):
                    continue
                vendor_cash.add((str(r.ex_date), float(r.div_cash), str(r.record_date), str(r.pay_date)))
        old_cash = {(e['ex_date'].replace('-', ''), float(e['cash_per_share']),
                     e['record_date'].replace('-', ''), e['pay_date'].replace('-', ''))
                    for e in symbol_events if e['kind'] == 'cash_dividend' and '2020-08-13' <= e['ex_date'] <= '2026-09-08'}
        if vendor_cash != old_cash:
            blockers.append('cash_event_source_difference')
        quotes['volume_shares'] = quotes.vol*100
        quotes['amount_cny'] = quotes.amount*1000
        quotes['adjusted_close'] = quotes.close*quotes.adj_factor
        quotes['listed_date'] = listing
        quotes['source_admitted'] = not blockers
        frames.append(quotes.reset_index())
        reports.append({'symbol': code, 'list_date': str(listing.date()), 'expected_sessions': len(expected),
            'observed_sessions': len(sample), 'missing_quote_dates': [str(d.date()) for d in missing],
            'unexplained_quote_dates': [str(d.date()) for d in unresolved],
            'unexplained_factor_dates': [str(d.date()) for d in unexplained_factor],
            'cash_event_differences': {'vendor_only': sorted(vendor_cash-old_cash), 'archive_only': sorted(old_cash-vendor_cash)},
            'blockers': sorted(set(blockers)), 'data_ready': not blockers})
    frame = pd.concat(frames, ignore_index=True)
    frame.to_parquet(root/'quotes.parquet', index=False)
    write_json(root/'calendar.json', {'sessions': [str(d.date()) for d in sessions]})
    report = {'status': 'scoped', 'symbol_count': len(reports), 'symbols': reports,
        'ready_symbols': [r['symbol'] for r in reports if r['data_ready']],
        'blocked_symbols': [r['symbol'] for r in reports if not r['data_ready']],
        'candidate_designs': 0, 'candidate_returns': 0,
        'missing_event_proof_hashes': sorted(missing_proofs),
        'information_clock': 'T close forms decisions from data through T only; provider historical series is current revision, not original historical first-release evidence.',
        'execution_scope': 'daily observed open/limit inputs for explicit historical simulation; known partial-session halts excluded. Exact opening depth and final deployment qualification still need independent validation.',
        'units': {'raw_vol': '100-share lots', 'volume_shares': 'shares', 'raw_amount': 'thousand CNY', 'amount_cny': 'CNY'},
        'valuation_only_halts_ref': ref(OUT/'base-recovery/data_admission.json'),
        'data_refs': {'quotes': ref(root/'quotes.parquet'), 'calendar': ref(root/'calendar.json'),
            'events': ref(root/'corporate_actions.json'), 'event_proofs': ref(root/'event-proof-index.json')}}
    write_json(root/'admission.json', report)
    return report


def main():
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']
    receipts_ref = read_json(OUT/'source-probe-latest.json')['receipts_ref']
    if TRIAL not in state['trials']:
        ledger.plan({'trial_id': TRIAL, 'direction_id': 'trend-source-base-admission', 'kind': 'diagnostic',
            'stage': 'source_check', 'window': {'start': '2020-08-13', 'end': '2026-09-08'},
            'expected': 'Each admitted instrument has complete listed-session quotes/limits, valid units, exact supported issuer events and no unexplained factor or cash-event differences.',
            'falsifier': 'Any unexplained cell, event, symbol identity or partial-session execution-clock gap blocks that instrument before candidate design.',
            'resources': {'seconds': 900., 'data_calls': 0, 'storage_bytes': 134217728},
            'memory_application': 'Retain old suspension/split/cash entitlement fixes. Source fixes do not imply alpha, and partial historical coverage cannot become zero-return evidence.',
            'diagnostic_question': 'Which sources are now directly usable by a cash/share backtest before any new economic design?',
            'diagnostic_code_ref': ref(Path(__file__)), 'data_refs': [receipts_ref,
                ref(OUT/'base-recovery/corporate_actions.json'),
                ref(Path('D:/git/quant-research/artifacts/snapshots-v3/etf/manifest.json'))],
            'repair_of': 'TREND-DATA-AUDIT-08',
            'repair_reason': 'Correct variable scope in per-instrument missing-proof handling; add isolated tests before running real source admission.',
            'repair_refs': [ref(OUT/'source-audit-scope-failure.json')]})
    state = ledger.status()['state']
    if state['trials'][TRIAL]['status'] == 'completed':
        print('Already audited; existing source admission retained.')
        return
    verify_ref(state['trials'][TRIAL]['diagnostic_code_ref'], ROOT)
    lease = ledger.claim(TRIAL, owner='trend-continuous', lease_seconds=900)
    root = OUT/TRIAL/lease['token']
    root.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    try:
        snapshot = Snapshot('D:/git/quant-research/artifacts/snapshots-v3/etf')
        partial_halts = read_json('D:/git/quant-research/artifacts/aer-liquidity-repair-v1/suspensions.json')
        report = audit(read_json(verify_ref(receipts_ref, ROOT)), snapshot, root, partial_halts)
        bundle = CentralStore().freeze_tree(root)
        ledger.finish(lease['token'], outcome={'finding': {'source_ready_symbols': report['ready_symbols'],
            'blocked_symbols': report['blocked_symbols'], 'candidate_designs': 0, 'candidate_returns': 0},
            'evidence_refs': [bundle, ref(root/'admission.json')]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in root.rglob('*') if p.is_file())},
            reflection={'observed': f"{len(report['ready_symbols'])} instruments passed initial data checks; {len(report['blocked_symbols'])} remain blocked with exact reasons.",
                'explanation': 'Actual API rows were joined to official sessions/listing dates and checked against independently frozen issuer events. Only previously proven full-day halts receive valuation-only marks.',
                'next_action': 'Resolve Base source differences and execution variants, then freeze the fully executable admitted subset before any economic design.',
                'memory_application': 'Do not fill unexplained prices, infer split rounding from factors, or use unverified post-split dividend entitlement.',
                'failure_boundary': 'Readiness is instrument/period/clock specific. Current-revision historical prices and daily ADV do not certify original release vintage or opening depth.'})
        write_json(OUT/'source-admission-latest.json', {'admission_ref': ref(root/'admission.json'), 'bundle': bundle})
        print('Data admission archived.', {'ready': len(report['ready_symbols']), 'blocked': report['blocked_symbols']})
    except Exception as exc:
        ledger.fail(lease['token'], kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise


if __name__ == '__main__':
    main()

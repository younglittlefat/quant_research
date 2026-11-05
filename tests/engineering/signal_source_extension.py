"""Verify a captured FSTA source tail without running strategies or old tools.

This bounded integration check consumes previously captured responses. It never
fetches data, grants Source admission, or replaces the original frozen snapshot.
"""
import argparse
from datetime import datetime, timedelta
from pathlib import Path
import time

import pandas as pd

from quant_research.adapters.fsta_source_tail import extend_prices, extend_monthly_base
from quant_research.adapters.storage import Snapshot, RunStore, read_json, file_hash
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.session import reference


def response(path):
    body = read_json(path)
    assert body['code'] == 0 and body['data'] is not None
    return pd.DataFrame(body['data']['items'], columns=body['data']['fields'])


def run(root, snapshot_root, output):
    assert not output.exists(), 'retain previous attempts; choose an explicit new attempt'
    output.mkdir(parents=True)
    snapshot = Snapshot(snapshot_root)
    approval = root/'observed-membership-resolution/user-authorization.json'
    decision = read_json(approval)
    assert decision['source_basis'] == 'retained_version_observed_availability'
    captures = read_json(root/'latest-membership-primary/result.json')
    for capture in captures:
        verify_ref(capture['ref'], Path.cwd())
    # Capture timestamps were recorded before the HTTP request. Use its measured
    # completion upper bound, not the start, as retained-version availability.
    available = max(datetime.fromisoformat(c['retrieved_at']) + timedelta(seconds=c['seconds'])
                    for c in captures)
    scope = {'snapshot': reference(snapshot_root/'manifest.json'), 'authorization_ref': reference(approval),
             'source_capture_refs': [c['ref'] for c in captures], 'available_at': available.isoformat(),
             'decision_clock': '23:59 Asia/Shanghai, original next-session execution',
             'clock_correction': 'The authorization recording said 15:00; the unchanged FSTA definition is 23:59. No targets or accounts were produced using 15:00.',
             'source_basis': decision['source_basis'], 'cutoff': decision['cutoff'],
             'max_seconds': 120, 'code_ref': reference(Path(__file__)),
             'adapter_ref': reference(Path('src/quant_research/adapters/fsta_source_tail.py')),
             'source_admission': False, 'returns_or_accounts': False}
    RunStore(output).freeze('scope.json', scope)
    begin = time.perf_counter()
    tables = {name: snapshot.table(name) for name in snapshot.manifest['entries']}
    call_log = read_json(root/'latest-tail-capture/result.json')
    assert call_log['completed'] and not any(c.get('error') for c in call_log['calls'])
    by_api = {}
    for call in call_log['calls']:
        path = root/'latest-tail-capture'/call['file']
        assert file_hash(path) == call['sha256']
        by_api.setdefault(call['api'], []).append(response(path))
    captured = {api: pd.concat(frames, ignore_index=True) for api, frames in by_api.items()}
    lifecycle = captured.pop('stock_basic').rename(columns={'list_status': 'status'})
    calendar_frame = response(root/'latest-source-probe/trade_cal-raw.json')
    tail = pd.to_datetime(calendar_frame.loc[calendar_frame.is_open.eq(1), 'cal_date'], format='%Y%m%d')
    calendar = pd.DatetimeIndex(pd.to_datetime(tables['prices'].trade_date).unique()).union(tail)
    calendar = calendar[calendar <= decision['cutoff']].sort_values()
    current = pd.read_parquet(root/'latest-membership-primary/memberships.parquet')
    names = ['l1_name', 'l2_name', 'l3_name']
    classification = tables['memberships'][names+['subindustry']].drop_duplicates()
    assert not classification.duplicated(names).any()
    current = current.merge(classification, on=names, validate='many_to_one', how='left')
    assert current.subindustry.notna().all(), 'unreviewed financial classification'
    vintage = {'retrieved_at': available.isoformat(), 'memberships': current}
    extended, receipt = extend_prices(tables, captured, calendar, lifecycle)
    assert not receipt['unresolved_gaps']
    extended.update(extend_monthly_base(tables, extended['raw_daily'], calendar,
        current_memberships=current, membership_vintages=[vintage]))
    # This fixed study ends before the first monthly formation that can use the
    # revision. Sector-history features therefore retain the original vintage;
    # extending this study past that formation requires its matching as-of map.
    formations = pd.DatetimeIndex(extended['base_targets'].formation_date.unique())
    assert all(day.tz_localize('Asia/Shanghai') + pd.Timedelta(hours=23, minutes=59) < available
               for day in formations), 'extend the sector-history vintage mapping before later formations'
    for name in ('raw_daily', 'prices', 'base_targets', 'financial_targets'):
        pd.testing.assert_frame_equal(extended[name].iloc[:len(tables[name])], tables[name])
    assert set(extended['lifecycle'].ts_code) == set(tables['lifecycle'].ts_code)
    assert not any(any(c['different_rows'].values()) for c in receipt['overlap_checks'])
    refs = {}
    for name, frame in extended.items():
        path = output/(name+'.parquet')
        frame.to_parquet(path, index=False)
        refs[name] = {**reference(path), 'bytes': path.stat().st_size, 'rows': len(frame)}
    receipt.update(refs=refs, scope_ref=reference(output/'scope.json'),
                   old_prefix_exact=True, lifecycle_rows=len(extended['lifecycle']),
                   prospective_revision_formations=0, seconds=time.perf_counter()-begin)
    RunStore(output).freeze('result.json', receipt)
    assert receipt['seconds'] <= scope['max_seconds']
    print({k: receipt[k] for k in ('status', 'seconds', 'old_prefix_exact', 'lifecycle_rows',
                                  'prospective_revision_formations', 'tail_sessions')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('root', 'snapshot', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    run(args.root, args.snapshot, args.output)

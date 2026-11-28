"""Read only one sealed historical account in an ordered-substage ABBA."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import statistics
from time import perf_counter, process_time

import pandas as pd

from quant_research.adapters.storage import read_json
from quant_research.core.nas_paths import resolved_nas_unc
from quant_research_backtest_service.historical_readback import OriginalTables
from quant_research_backtest_service.historical_replay import _Accounts, _frozen_frame, _participation
from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope


def frames(manifest, folder, workspace, arm):
    reader = OriginalTables() if arm == 'B' else None
    prepare = reader.frame if reader is not None else _frozen_frame
    formation = [prepare(folder, manifest, table, workspace) for table in ('frozen_targets', 'formation_receipt')]
    tables = (reader.account(folder, manifest, workspace) if reader is not None else
              {table: _frozen_frame(folder, manifest, table, workspace) for table in manifest['tables']})
    return formation, tables


def measure(manifest, folder, workspace, *, blocks):
    order = 'ABBA' * blocks
    timings, original, optimized = [], None, None
    held_read_parquet = pd.read_parquet
    decode_calls = 0

    def counted(*args, **kwargs):
        nonlocal decode_calls
        decode_calls += 1
        return held_read_parquet(*args, **kwargs)

    pd.read_parquet = counted
    try:
        for arm in order:
            started, begin, cpu_begin = datetime.now(timezone.utc), perf_counter(), process_time()
            decode_calls = 0
            observed = frames(manifest, folder, workspace, arm)
            timings.append({'arm': arm, 'started_at': started.isoformat(), 'wall_seconds': perf_counter() - begin,
                            'cpu_seconds': process_time() - cpu_begin, 'decode_calls': decode_calls})
            if original is None:
                original = observed
            else:
                assert list(original[1]) == list(observed[1])
                for wanted, actual in zip([*original[0], *original[1].values()], [*observed[0], *observed[1].values()]):
                    pd.testing.assert_frame_equal(actual, wanted, check_exact=True)
            if arm == 'B':
                optimized = observed[1]
    finally:
        pd.read_parquet = held_read_parquet
    return timings, optimized


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('descriptor', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--item', default='FIRE80-01')
    parser.add_argument('--cohort', default='cash_start_2020')
    parser.add_argument('--account', default='candidate:normal')
    parser.add_argument('--cpu', type=int, required=True)
    parser.add_argument('--blocks', type=int, default=3)
    args = parser.parse_args()
    target = args.output.resolve()
    if args.blocks <= 0 or resolved_nas_unc(target) is None or 'tests' not in target.parts or target.exists():
        raise ValueError('benchmark needs a fresh independent NAS tests report and a positive block count')
    from service_performance import _place

    placement = _place(args.cpu)
    row = read_json(args.descriptor)
    if 'rows' in row:
        row, = [entry for entry in row['rows'] if (entry['item_id'], entry['cohort']) == (args.item, args.cohort)]
    if row['lane'] != 'bank_fire_cashflow':
        raise ValueError('read-only accounting audit witness uses a sealed FIRE account')
    execution = row['execution']
    original, = [entry for entry in row['account_inventory'] if entry['name'] == args.account]
    ref = original['manifest_ref']
    path = Path(ref['path'])
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != ref['sha256']:
        raise ValueError('original readback benchmark manifest changed')
    manifest = json.loads(raw)
    workspace = Path(execution['workspace'])
    with historical_catalog_scope(execution):
        timings, tables = measure(manifest, path.parent, workspace, blocks=args.blocks)

        # One independent financial audit of the existing saved book. It is
        # outside the I/O clocks and never invokes account.replay.
        workload = _Accounts(execution)
        adapter, targets, _, kwargs, _ = workload.by_name(args.account)
        audit = _participation(tables, adapter.audit(tables, targets, kwargs['cost']), manifest['identity'])
        if audit != manifest['audit']:
            raise ValueError('independent audit of sealed sample differs from its original')
    wall = {arm: statistics.median(row['wall_seconds'] for row in timings if row['arm'] == arm) for arm in 'AB'}
    result = {'schema': 'qr_historical_original_readback_abba_v1', 'item': row['item_id'], 'cohort': row['cohort'],
              'original_manifest': ref, 'scope': 'Original two formation reads and full original table loading only',
              'cache_scope': 'Existing OS and NAS read caches were retained', 'order': ''.join(row['arm'] for row in timings),
              'placement': placement, 'timings': timings, 'wall_median': wall, 'B_over_A': wall['B'] / wall['A'],
              'account_tables': len(manifest['tables']), 'original_table_bytes': sum(
                  (path.parent / table['file']).stat().st_size for table in manifest['tables'].values()),
              'every_original_file_read_hashed': True, 'every_frame_exact': True,
              'independent_audits': 1, 'audit_same_as_original': True, 'funded_replays': 0}
    with target.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
        stream.write('\n')
    print(json.dumps({'wall_median': wall, 'B_over_A': result['B_over_A'], 'report_sha256': sha256(target.read_bytes()).hexdigest()}))


if __name__ == '__main__':
    main()

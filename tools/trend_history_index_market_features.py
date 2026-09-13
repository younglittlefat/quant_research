"""Original I22 event features from explicitly frozen stock observations."""
from pathlib import Path
import argparse
import shutil
import sys
import time

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]


def main(changes_path, snapshot_path, out):
    require(not out.exists(), 'index feature preparation already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    try:
        from scripts.research.trend_following import trend_iter22_index_reconstitution_features as native
        contract = native._contract()
        changes_ref, snapshot_ref = ref(changes_path), ref(snapshot_path)
        changes = pd.read_parquet(verify_ref(changes_ref, ROOT))
        snapshot = read_json(verify_ref(snapshot_ref, ROOT))
        for reference in snapshot['code_refs']:
            verify_ref(reference, ROOT)
        require(snapshot['original_observation_start'] == native.SOURCE_START and snapshot['requested_end'] == '20260908',
                'stock observation interval differs')
        source_refs = [r['source_ref'] for r in snapshot['records']]
        frames = [pd.read_parquet(verify_ref(reference, ROOT)) for reference in source_refs]
        daily = pd.concat(frames, ignore_index=True)
        require(not daily.duplicated(['ts_code', 'trade_date']).any(), 'duplicate stock observations')
        expected = set(changes.con_code.astype(str))
        require(expected <= set(snapshot['codes']), 'new index constituent absent from frozen query scope')
        def frozen(codes, *, start_date, end_date):
            require(set(codes) == expected and start_date == native.SOURCE_START and end_date == '20260908',
                    'original stock-loader consumption changed')
            return daily[daily.ts_code.isin(codes)].copy()
        native._load_component_daily = frozen
        original_end = contract.OFFICIAL_END
        contract.OFFICIAL_END = '2026-09-08'
        features, coverage = native.build_component_market_features(changes)
        scores, audit = native.build_event_score_panel(features)
        for name, frame in [('component-features', features), ('stock-coverage', coverage), ('event-scores', scores), ('event-audit', audit)]:
            frame.to_parquet(out / (name + '.parquet'), index=False)
        write_json(out / 'preparation.json', dict(status='original_index_event_features_prepared_not_recent_admission',
            changes_ref=changes_ref, stock_snapshot_ref=snapshot_ref, source_refs=source_refs,
            code_refs=[ref(out / Path(__file__).name), ref(native.__file__), ref(contract.__file__)],
            original_end=original_end, requested_end='2026-09-08', events=int(changes.event_id.nunique()),
            event_date_min=str(changes.event_date.min()), event_date_max=str(changes.event_date.max()),
            feature_ref=ref(out / 'component-features.parquet'), event_scores_ref=ref(out / 'event-scores.parquet'),
            event_audit_ref=ref(out / 'event-audit.parquet'), stock_coverage_ref=ref(out / 'stock-coverage.parquet'),
            candidate_returns_computed=0, provider_calls=0, mysql_queries=0, seconds=time.perf_counter() - started,
            boundary='The unmodified original feature and event-score functions consume exact source observations. The loader is replaced only by its frozen query frames and the requested end is extended. This covers only supplied events; missing later index months remain unresolved, and original historical publication/source limitations remain.'))
        print(dict(events=int(changes.event_id.nunique()), constituents=len(expected), feature_rows=len(features), seconds=time.perf_counter() - started), flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--changes', required=True)
    parser.add_argument('--snapshot', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    main(Path(args.changes), Path(args.snapshot), Path(args.out))

"""Freeze I21's original macro source queries and registered old factor panel."""
from pathlib import Path
import argparse
import shutil
import sys
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'


def main(out):
    require(not out.exists(), 'macro snapshot output already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started, receipts = time.perf_counter(), []
    try:
        sys.path.insert(0, str(OUT / 'input-preparation/extended-inputs-v2/native_runtime'))
        from common.mysql_manager import MySQLManager
        from scripts.research.trend_following import trend_iter21_macro_rate_curve_features as native
        contract = native._contract()
        original_ref = CentralStore().legacy_document(contract.RUN_ID, 'artifact_paths/macro_factor_panel')
        shutil.copyfile(verify_ref(original_ref, ROOT), out / 'original-macro-factor-panel.csv')
        write_json(out / 'original-source.json', original_ref)
        extension_ref = ref(OUT / 'input-preparation/extended-inputs-v2/extension.json')
        extension = read_json(verify_ref(extension_ref, ROOT))
        inputs = pd.read_pickle(verify_ref(extension['new_input_ref'], ROOT))
        require(inputs['calendar'][-1] == pd.Timestamp('2026-09-08'), 'macro requested horizon changed')
        contract.OFFICIAL_END = '2026-09-08'
        manager = MySQLManager(initialize_schema=False)
        with manager.get_connection() as connection, connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            def query(sql, params=()):
                require(sql.lstrip().upper().startswith('SELECT'), 'macro loader attempted mutation')
                begin = time.perf_counter()
                cursor.execute(sql, params)
                frame = pd.DataFrame(list(cursor.fetchall()), columns=[c[0] for c in cursor.description])
                path = out / f'query-{len(receipts) + 1:03d}.parquet'
                frame.to_parquet(path, index=False)
                receipts.append(dict(sql=sql, params=list(params), rows=len(frame), source_ref=ref(path), seconds=time.perf_counter() - begin))
                write_json(out / 'query-receipts.json', receipts)
                return frame
            native._query_frame = query
            sources, audit = native.load_macro_sources()
            connection.rollback()
        audit.to_parquet(out / 'original-source-profile.parquet', index=False)
        records = []
        for name, frame in sources.items():
            path = out / (name + '.parquet')
            frame.to_parquet(path, index=False)
            dates = native._parse_source_dates(frame.source_date)
            records.append(dict(source=name, source_ref=ref(path), rows=len(frame), first=str(dates.min()), last=str(dates.max())))
        write_json(out / 'snapshot.json', dict(status='macro_source_snapshot_not_recent_coverage_admission',
            original_factor_ref=original_ref, extension_ref=extension_ref, sources=records, query_receipts_ref=ref(out / 'query-receipts.json'),
            code_refs=[ref(out / Path(__file__).name), ref(native.__file__), ref(contract.__file__)],
            seconds=time.perf_counter() - started, mysql_queries=len(receipts), provider_calls=0, candidate_returns_computed=0,
            boundary='Three original read-only source queries with the selected extended endpoint. The native profile uses its historical2025 cutoff and cannot certify2026 coverage; Chinese curve gaps await the registered capture. Reconcile original factor values and targets before any recent account.'))
        print(records, flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), completed_queries=len(receipts), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    main(Path(parser.parse_args().out))

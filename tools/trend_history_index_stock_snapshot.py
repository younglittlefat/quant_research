"""Freeze original-loader stock observations for the prepared recent I22 events."""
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
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-final'


def main(out):
    require(not out.exists(), 'index stock snapshot already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started, receipts = time.perf_counter(), []
    try:
        sys.path.insert(0, str(OUT / 'input-preparation/extended-inputs-v2/native_runtime'))
        from common.mysql_manager import MySQLManager
        from scripts.research.trend_following import trend_iter22_index_reconstitution_features as native
        prefix_ref = ref(PREP / 'index-reconstitution-source-prefix-v2/preparation.json')
        prefix = read_json(verify_ref(prefix_ref, ROOT))
        require(prefix['original_weight_source_prefix_matches'], 'original index weights not reproduced')
        codes = prefix['recent_constituents']
        require(len(codes) == len(set(codes)) == 1798, 'prepared recent index-stock scope differs')
        manager = MySQLManager(initialize_schema=False)
        with manager.get_connection() as connection, connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            for chunk in native._chunks(codes, 150):
                sql = 'SELECT ts_code, trade_date, open_price, high_price, low_price, close_price, amount, adj_factor FROM instrument_daily WHERE data_type = %s AND ts_code IN (' + ','.join(['%s'] * len(chunk)) + ') AND trade_date BETWEEN %s AND %s ORDER BY ts_code, trade_date'
                params = ('stock', *chunk, native.SOURCE_START, '20260908')
                begin = time.perf_counter()
                cursor.execute(sql, params)
                frame = pd.DataFrame(list(cursor.fetchall()), columns=[c[0] for c in cursor.description])
                path = out / f'query-{len(receipts) + 1:03d}.parquet'
                frame.to_parquet(path, index=False)
                receipts.append(dict(sql=sql, params=list(params), rows=len(frame), source_ref=ref(path), seconds=time.perf_counter() - begin))
                write_json(out / 'query-receipts.json', receipts)
                print(dict(queries=len(receipts), rows=len(frame), seconds=time.perf_counter() - begin), flush=True)
            connection.rollback()
        write_json(out / 'snapshot.json', dict(status='index_stock_source_snapshot_not_recent_admission', prefix_ref=prefix_ref,
            query_receipts_ref=ref(out / 'query-receipts.json'), records=receipts, codes=codes,
            code_refs=[ref(out / Path(__file__).name), ref(native.__file__)],
            original_observation_start=native.SOURCE_START, requested_end='20260908',
            mysql_queries=len(receipts), provider_calls=0, candidate_returns_computed=0, seconds=time.perf_counter() - started,
            boundary='Original stock fields,150-code chunks and full original observation start are retained; a fixed calendar warmup could lose prior observations for suspended stocks. These12 SELECTs are separate preparation charges outside active source41. The original recent event grid currently ends2026-07-31 and still requires later index-weight coverage before recent account admission.'))
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), completed_queries=len(receipts), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    main(Path(parser.parse_args().out))

"""Read-only current financial rows for original I37-I41 feature preparation."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import time

import pandas as pd

from trend_early_definitions import file_ref

TABLES = {
    'debt': 'adaptive_etf_iter173_balance_debt_detail',
    'interest': 'adaptive_etf_iter173_income_interest_detail',
    'quality': 'adaptive_etf_iter175_income_quality_detail',
    'balance': 'research_emn51_balance_detail',
    'income': 'research_emn51_income_detail',
    'cashflow': 'research_emn51_cashflow_detail',
    'claimants': 'stock_income_statement',
}


def main(root):
    from common.mysql_manager import MySQLManager
    root = Path(root)
    assert not root.exists()
    root.mkdir(parents=True)
    shutil.copyfile(__file__, root / Path(__file__).name)
    manager = MySQLManager(initialize_schema=False)
    started, receipts = time.perf_counter(), []
    with manager.get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            for label, table in TABLES.items():
                # New formations start after20251201; this includes more than
                # the original550-calendar-day reporting-period eligibility.
                sql = f'SELECT * FROM {table} WHERE end_date >= %s'
                params = ['20240331']
                cursor.execute(sql, params)
                frame = pd.DataFrame(list(cursor.fetchall()), columns=[r[0] for r in cursor.description])
                path = root / (label + '.parquet')
                frame.to_parquet(path, index=False)
                receipts.append(dict(label=label, sql=sql, params=params, rows=len(frame),
                                     result_ref=file_ref(path), columns=list(frame.columns)))
                (root / 'receipts.json').write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
                print(json.dumps(dict(label=label, rows=len(frame))), flush=True)
            sql = "SELECT curve_code,curve_type,curve_term,MIN(trade_date) AS first_date,MAX(trade_date) AS last_date,COUNT(*) AS row_count FROM market_yield_curve_cb WHERE curve_code='1001.CB' AND curve_term IN (1,5,10) GROUP BY curve_code,curve_type,curve_term"
            cursor.execute(sql)
            profile = list(cursor.fetchall())
            receipts.append(dict(label='curve_type_profile', sql=sql, params=[], result=profile))
        connection.rollback()
    body = dict(status='read_only_raw_snapshot_not_admitted', receipts=receipts, queries=len(receipts),
        code_ref=file_ref(__file__), read_at=datetime.now(timezone.utc).isoformat(), seconds=time.perf_counter() - started,
        provider_calls=0, candidate_returns_computed=0,
        boundary='One read-only consistent MySQL snapshot, original columns and row order retained. No claim of first-vintage availability or source completeness; old frozen PIT prefix remains separate and exact. Q2debt/interest/quality provider acquisition is still required.')
    (root / 'snapshot.json').write_text(json.dumps(body, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')
    print(json.dumps(dict(queries=len(receipts), seconds=body['seconds'], curve_profile=profile), default=str), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    main(args.out)

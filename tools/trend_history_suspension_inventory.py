"""Inspect existing suspension rows for all frozen ETF source symbols."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil

from trend_early_definitions import file_ref, read_reference


def main():
    from common.mysql_manager import MySQLManager
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    root = Path(args.out)
    assert not root.exists()
    root.mkdir(parents=True)
    base = Path(__file__).resolve().parents[1]
    early = base / 'artifacts/trend-history-capital-v1/input-preparation/early-source-metadata-v1/inventory.json'
    symbols = set(json.loads(early.read_text(encoding='utf-8'))['symbols'])
    receipt_ref = json.loads((base / 'artifacts/trend-continuous-v1/source-probe-latest.json').read_text(encoding='utf-8'))['receipts_ref']
    symbols.update(r['id'].removeprefix('fund_daily-') for r in read_reference(receipt_ref) if r['id'].startswith('fund_daily-'))
    symbols = sorted(symbols)
    placeholders = ','.join(['%s'] * len(symbols))
    manager = MySQLManager(initialize_schema=False)
    with manager.get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            cursor.execute('SHOW COLUMNS FROM suspend_d')
            columns = list(cursor.fetchall())
            sql = f'SELECT * FROM suspend_d WHERE ts_code IN ({placeholders}) AND trade_date BETWEEN %s AND %s ORDER BY ts_code,trade_date'
            params = [*symbols, '20190101', '20260908']
            cursor.execute(sql, params)
            records = list(cursor.fetchall())
        connection.rollback()
    shutil.copyfile(__file__, root / Path(__file__).name)
    body = dict(schema='trend_suspension_inventory.v1', read_at=datetime.now(timezone.utc).isoformat(),
                symbols=symbols, columns=columns, records=records, code_ref=file_ref(__file__),
                inputs=[file_ref(early), receipt_ref], sql=sql, params=params, provider_api_calls=0,
                candidate_returns_computed=0, source_admitted=False,
                boundary='Existing provider suspension rows only; empty coverage does not certify an absence of suspensions.')
    (root / 'inventory.json').write_text(json.dumps(body, ensure_ascii=False, indent=2, default=str) + '\n', encoding='utf-8')
    print(json.dumps(dict(symbols=len(symbols), rows=len(records), columns=columns), default=str))


if __name__ == '__main__':
    main()

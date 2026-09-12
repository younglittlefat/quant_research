"""Read existing source metadata for the frozen early pool; no new API fetch."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json

from trend_early_definitions import file_ref


def main():
    from common.mysql_manager import MySQLManager
    parser=argparse.ArgumentParser()
    parser.add_argument('--definitions',required=True)
    parser.add_argument('--runtime',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    definitions=json.loads(Path(args.definitions).read_text(encoding='utf-8'))
    runtime=json.loads(Path(args.runtime).read_text(encoding='utf-8'))
    symbols=sorted({s for r in definitions['records'] for c in r['components'] for s in c['symbols']})
    admitted={s.removesuffix('.csv') for s in runtime['new_market_identity']}
    placeholders=','.join(['%s']*len(symbols))
    queries={
        'daily_coverage':(f"SELECT ts_code,COUNT(*) AS rows_count,MIN(trade_date) AS first_date,MAX(trade_date) AS last_date,SUM(adj_factor IS NULL OR adj_factor<=0) AS invalid_adjustments,SUM(open_price IS NULL OR close_price IS NULL OR pre_close IS NULL) AS missing_prices,MAX(updated_at) AS last_updated FROM instrument_daily WHERE data_type='etf' AND ts_code IN ({placeholders}) AND trade_date BETWEEN %s AND %s GROUP BY ts_code ORDER BY ts_code",[*symbols,'20200813','20260908']),
        'dividend_coverage':(f"SELECT ts_code,COUNT(*) AS rows_count,MIN(ex_date) AS first_ex_date,MAX(ex_date) AS last_ex_date,MAX(updated_at) AS last_updated FROM fund_dividend WHERE ts_code IN ({placeholders}) AND ex_date BETWEEN %s AND %s GROUP BY ts_code ORDER BY ts_code",[*symbols,'20200813','20260908']),
        'limit_coverage':(f"SELECT ts_code,COUNT(*) AS rows_count,MIN(trade_date) AS first_date,MAX(trade_date) AS last_date,MAX(updated_at) AS last_updated FROM stk_limit WHERE ts_code IN ({placeholders}) AND trade_date BETWEEN %s AND %s GROUP BY ts_code ORDER BY ts_code",[*symbols,'20200813','20260908']),
        'instrument_identity':(f"SELECT ts_code,name,data_type,list_date,found_date,delist_date,status,updated_at FROM instrument_basic WHERE ts_code IN ({placeholders}) ORDER BY ts_code,data_type",symbols),
        'etf_identity':(f"SELECT ts_code,csname,list_date,list_status,updated_at FROM tushare_etf_basic WHERE ts_code IN ({placeholders}) ORDER BY ts_code",symbols),
        'northbound_coverage':("SELECT LEFT(trade_date,4) AS year,COUNT(*) AS rows_count,SUM(north_money IS NULL) AS null_rows,SUM(north_money=0) AS zero_rows,SUM(north_money<>0) AS nonzero_rows,MIN(trade_date) AS first_date,MAX(trade_date) AS last_date,MAX(CASE WHEN north_money<>0 THEN trade_date END) AS last_nonzero_date,MAX(updated_at) AS last_updated FROM market_moneyflow_hsgt WHERE trade_date BETWEEN %s AND %s GROUP BY LEFT(trade_date,4) ORDER BY year",['20190101','20260908']),
    }
    manager=MySQLManager(initialize_schema=False)
    results={}
    with manager.get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            for name,(sql,params) in queries.items():
                cursor.execute(sql,params)
                results[name]=list(cursor.fetchall())
        connection.rollback()
    output=dict(status='metadata_preparation_not_source_admission',symbols=symbols,
        already_admitted_symbols=sorted(set(symbols)&admitted),missing_admission_symbols=sorted(set(symbols)-admitted),
        refs=[file_ref(args.definitions),file_ref(args.runtime),file_ref(__file__)],
        query_receipts=[dict(name=name,sql=sql,params=params,rows=len(results[name])) for name,(sql,params) in queries.items()],
        results=results,read_at=datetime.now(timezone.utc).isoformat(),provider_api_calls=0,candidate_returns_computed=0,
        boundary='Existing database metadata only. Row counts and latest revisions do not certify sessions, actions, original publication vintage or source admission. Empty limit coverage requires a separately registered provider request; unavailable flow must not become an assumed zero or indefinitely stale state.')
    (root/'inventory.json').write_text(json.dumps(output,ensure_ascii=False,sort_keys=True,indent=2,default=str)+'\n',encoding='utf-8')
    print(json.dumps(dict(symbols=len(symbols),missing_admission=len(set(symbols)-admitted),
        counts={k:len(v) for k,v in results.items()},northbound_coverage=results['northbound_coverage']),ensure_ascii=False,indent=2,default=str))


if __name__=='__main__':
    main()

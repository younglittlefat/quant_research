"""Inventory native derivative source coverage without computing candidate NAV."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json

from trend_early_definitions import file_ref


def main():
    from common.mysql_manager import MySQLManager
    from scripts.research.trend_following import trend_iter11_common_beta_convexity_crisis_alpha_replacement as original
    parser=argparse.ArgumentParser()
    parser.add_argument('--selection',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    selection=json.loads(Path(args.selection).read_text(encoding='utf-8'))
    definitions=[d for d in selection['definitions'] if d['selected'] and d['category']=='native_derivatives']
    assert len(definitions)==42
    roots=list(original.ALL_ROOTS);placeholders=','.join(['%s']*len(roots))
    tables=['tushare_fut_mapping','tushare_fut_daily','tushare_fut_basic',
        'tushare_etf_option_daily','tushare_etf_option_basic','research_report','market_shibor']
    queries={
        'columns':('SELECT TABLE_NAME,COLUMN_NAME,DATA_TYPE FROM information_schema.columns WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME IN ('+','.join(['%s']*len(tables))+') ORDER BY TABLE_NAME,ORDINAL_POSITION',tables),
        'futures_mapping':(f'''SELECT m.ts_code AS root_code,COUNT(*) AS mapped_rows,
            COUNT(DISTINCT m.trade_date) AS mapped_sessions,MIN(m.trade_date) AS first_date,MAX(m.trade_date) AS last_date,
            SUM(d.ts_code IS NULL) AS missing_daily_rows,SUM(b.ts_code IS NULL) AS missing_contract_identity,
            SUM(d.close IS NULL OR d.close<=0) AS invalid_close,SUM(d.settle IS NULL OR d.settle<=0) AS invalid_settle,
            SUM(b.multiplier IS NULL OR b.multiplier<=0) AS invalid_multiplier,
            MIN(d.close*b.multiplier) AS minimum_contract_notional,MAX(d.close*b.multiplier) AS maximum_contract_notional
            FROM tushare_fut_mapping m LEFT JOIN tushare_fut_daily d ON d.ts_code=m.mapping_ts_code AND d.trade_date=m.trade_date
            LEFT JOIN tushare_fut_basic b ON b.ts_code=m.mapping_ts_code
            WHERE m.ts_code IN ({placeholders}) AND m.trade_date BETWEEN %s AND %s
            GROUP BY m.ts_code ORDER BY m.ts_code''',[*roots,'20200813','20260908']),
        'options':('''SELECT d.underlying_code,LEFT(d.trade_date,4) AS year,COUNT(*) AS quote_rows,
            COUNT(DISTINCT d.trade_date) AS sessions,MIN(d.trade_date) AS first_date,MAX(d.trade_date) AS last_date,
            SUM(b.ts_code IS NULL) AS missing_contract_identity,SUM(b.per_unit IS NULL OR b.per_unit<=0) AS invalid_multiplier,
            SUM(d.close IS NULL OR d.close<=0) AS invalid_close,SUM(d.settle IS NULL OR d.settle<=0) AS invalid_settle,
            SUM(d.maturity_date IS NULL) AS missing_maturity
            FROM tushare_etf_option_daily d LEFT JOIN tushare_etf_option_basic b ON b.ts_code=d.ts_code
            WHERE d.underlying_code IN ('OP510050.SH','OP510300.SH','OP159919.SZ') AND d.trade_date BETWEEN %s AND %s
            GROUP BY d.underlying_code,LEFT(d.trade_date,4) ORDER BY d.underlying_code,year''',['20200813','20260908']),
        'reports':('''SELECT LEFT(trade_date,4) AS year,COUNT(*) AS rows_count,COUNT(DISTINCT report_id) AS report_count,
            MIN(trade_date) AS first_date,MAX(trade_date) AS last_date,
            SUM(title IS NULL OR title='') AS missing_title,SUM(abstract_text IS NULL OR abstract_text='') AS missing_abstract
            FROM research_report WHERE trade_date BETWEEN %s AND %s GROUP BY LEFT(trade_date,4) ORDER BY year''',['2017-01-01','2026-09-08']),
        'shibor':('''SELECT LEFT(trade_date,4) AS year,COUNT(*) AS rows_count,MIN(trade_date) AS first_date,MAX(trade_date) AS last_date,
            SUM(rate_1m IS NULL OR rate_3m IS NULL) AS missing_rates FROM market_shibor WHERE trade_date BETWEEN %s AND %s
            GROUP BY LEFT(trade_date,4) ORDER BY year''',['20200813','20260908']),
    }
    results={};manager=MySQLManager(initialize_schema=False)
    with manager.get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            for name,(sql,params) in queries.items():
                cursor.execute(sql,params);results[name]=list(cursor.fetchall())
        connection.rollback()
    result=dict(status='metadata_preparation_not_source_admission',definition_ids=[d['definition_id'] for d in definitions],
        refs=[file_ref(args.selection),file_ref(__file__),file_ref(original.__file__)],
        query_receipts=[dict(name=k,sql=q,params=p,rows=len(results[k])) for k,(q,p) in queries.items()],results=results,
        provider_api_calls=0,candidate_returns_computed=0,read_at=datetime.now(timezone.utc).isoformat(),
        original_cash_model='synthetic parent NAV plus derivative PnL; not a funded combined portfolio',
        authorized_cash_model='100000 CNY shared book; ETF first, new derivative trades use only remaining available cash',
        boundary='Coverage metadata is not source, fill, margin, expiry, delivery or point-in-time admission. Original fixed15percent futures margin and option5CNY plus50bps costs remain explicitly diagnostic assumptions. Position reductions, cash-limited zero fills and missing sources must be distinguished from economic failure.')
    (root/'inventory.json').write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2,default=str)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in results.items() if k!='columns'},ensure_ascii=False,default=str,indent=2))


if __name__=='__main__':main()

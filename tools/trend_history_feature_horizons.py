"""Inspect existing original-formula source horizons without signal or NAV replay."""
from datetime import datetime,timezone
from pathlib import Path
import argparse
import ast
import json
import re

import pandas as pd

from trend_early_definitions import file_ref


def main():
    from common.mysql_manager import MySQLManager
    from scripts.research.trend_following import trend_iter09_constituent_event_absorption_state_transition as i09
    parser=argparse.ArgumentParser();parser.add_argument('--native-root',required=True);parser.add_argument('--out',required=True)
    args=parser.parse_args();root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    native=Path(args.native_root)/'scripts/research/trend_following';code=[];tables=set()
    for path in sorted(native.glob('trend_iter*.py')):
        if any(s in path.stem for s in ['retrospective','backfill','workflow','campaign']):continue
        tree=ast.parse(path.read_text(encoding='utf-8'));found=set()
        for node in ast.walk(tree):
            if isinstance(node,ast.Constant) and isinstance(node.value,str) and re.search(r'\bSELECT\b',node.value,re.I):
                found.update(re.findall(r'\b(?:FROM|JOIN)\s+([A-Za-z][A-Za-z0-9_]*)',node.value,re.I))
        found={s for s in found if s.lower() not in {'the','a','this','historical','current','original','one','all','source','frozen','same','different','their','new','old'}}
        if found:code.append(dict(code_ref=file_ref(path),sql_tables=sorted(found)));tables.update(found)
    manager=MySQLManager(initialize_schema=False);rows=[];queries=[]
    with manager.get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            placeholders=','.join(['%s']*len(tables))
            sql=f'SELECT TABLE_NAME,COLUMN_NAME,DATA_TYPE FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME IN ({placeholders}) ORDER BY TABLE_NAME,ORDINAL_POSITION'
            cursor.execute(sql,tuple(sorted(tables)))
            metadata=list(cursor.fetchall());columns=pd.DataFrame(metadata,columns=[c[0] for c in cursor.description])
            columns.columns=['table','column','dtype']
            assert columns.notna().all().all()
            columns.to_parquet(root/'columns.parquet',index=False)
            queries.append(dict(sql=sql,params=sorted(tables),rows=len(metadata)))
            for table,group in columns.groupby('table'):
                dates=[c for c in group.column if c in ['trade_date','ann_date','end_date','float_date','date','report_date','nav_date','month','rq','start_date']]
                # Metadata and maximum timestamps do not certify full row coverage.
                for column in dates:
                    assert re.fullmatch('[A-Za-z0-9_]+',table) and re.fullmatch('[A-Za-z0-9_]+',column)
                    sql=f'SELECT MIN(`{column}`),MAX(`{column}`) FROM `{table}` WHERE `{column}` IS NOT NULL AND CAST(`{column}` AS CHAR)<>%s'
                    cursor.execute(sql,('',));raw=cursor.fetchone()
                    result=list(raw.values()) if isinstance(raw,dict) else raw
                    rows.append(dict(table=table,column=column,first=result[0],last=result[1]))
                    queries.append(dict(sql=sql,params=[''],rows=1))
                print(f'{table}: {len(dates)} date columns inspected',flush=True)
        connection.rollback()
    caches=[]
    for label,path in [('I09_holder_events',i09.iter140_contracts.HOLDER_CACHE),('I09_holder_ledger',i09.iter140_contracts.HOLDER_LEDGER)]:
        path=Path(path)
        if not path.is_file():caches.append(dict(label=label,path=str(path),status='missing_native_input'));continue
        frame=pd.read_csv(path,dtype=str,low_memory=False)
        cache=dict(label=label,ref=file_ref(path),rows=len(frame),columns=list(frame.columns),status='present_not_admitted')
        for key in ['ann_date','start_date','end_date','trade_date','query_start','query_end']:
            if key in frame:cache[key]=dict(first=frame[key].dropna().min(),last=frame[key].dropna().max())
        if 'status' in frame:cache['status_counts']=frame.status.value_counts(dropna=False).to_dict()
        caches.append(cache)
    body=dict(schema='trend_original_feature_horizons.v1',status='source_metadata_preparation_not_admitted',
        code_ref=file_ref(__file__),native_code_queries=code,source_date_bounds=rows,query_receipts=queries,
        table_columns_ref=file_ref(root/'columns.parquet'),missing_tables=sorted(tables-set(columns.table)),native_caches=caches,
        read_at=datetime.now(timezone.utc).isoformat(),provider_api_calls=0,candidate_returns_computed=0,
        boundary='Literal source tables from original formula modules, not a complete dynamic call graph. Table-wide first/last dates are upper bounds and do not certify constituent/date coverage, current publication provenance or zero absent events. Native local input caches are hashed without changing their paths or contents. No candidate feature, weight, or return is evaluated.')
    (root/'inventory.json').write_text(json.dumps(body,ensure_ascii=False,sort_keys=True,indent=2,default=str)+'\n',encoding='utf-8')
    print(json.dumps(dict(tables=len(set(columns.table)),bounds=len(rows),native_caches=caches),ensure_ascii=False,indent=2,default=str))


if __name__=='__main__':main()

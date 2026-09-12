"""Recover original northbound observations and the documented semantic boundary."""
from datetime import datetime,timezone
from pathlib import Path
import argparse
import json
import shutil

import numpy as np
import pandas as pd
import requests

from trend_early_definitions import file_ref

PUBLIC=[
    ('sse-disclosure-change.html','https://big5.sse.com.cn/site/cht/www.sse.com.cn/lawandrules/sselawsrules2025/global/hkexsc/c/c_20250613_10781806.shtml'),
    ('hkex-adjustment.pdf','https://www.hkex.com.hk/-/media/HKEX-Market/Services/Circulars-and-Notices/Participant-and-Members-Circulars/SEHK/2024/CT03824E.pdf'),
    ('provider-field-documentation.html','https://tushare.pro/document/2?doc_id=47'),
]


def main():
    from common.mysql_manager import MySQLManager
    from web_api.services.research_context_features import load_northbound_flow_state_frame
    parser=argparse.ArgumentParser();parser.add_argument('--selection',required=True);parser.add_argument('--runtime',required=True)
    parser.add_argument('--raw-dir');parser.add_argument('--out',required=True);args=parser.parse_args();root=Path(args.out)
    assert not root.exists();root.mkdir(parents=True)
    selection=json.loads(Path(args.selection).read_text(encoding='utf-8'))
    runtime=json.loads(Path(args.runtime).read_text(encoding='utf-8'))
    manager=MySQLManager(initialize_schema=False)
    sql='SELECT trade_date,ggt_ss,ggt_sz,hgt,sgt,north_money,south_money,updated_at FROM market_moneyflow_hsgt WHERE trade_date BETWEEN %s AND %s ORDER BY trade_date'
    params=('20190101','20260908')
    if args.raw_dir:frame=pd.read_parquet(Path(args.raw_dir)/'original-source.parquet')
    else:
        with manager.get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY');cursor.execute(sql,params)
                frame=pd.DataFrame(list(cursor.fetchall()),columns=[c[0] for c in cursor.description])
            connection.rollback()
    frame.to_parquet(root/'original-source.parquet',index=False)
    for column in ['ggt_ss','ggt_sz','hgt','sgt','north_money','south_money']:frame[column]=pd.to_numeric(frame[column],errors='coerce')
    assert frame.trade_date.is_unique and frame.trade_date.is_monotonic_increasing
    receipts=[]
    for filename,url in PUBLIC:
        path=root/filename
        if args.raw_dir:
            source=Path(args.raw_dir)/filename;shutil.copyfile(source,path)
            receipt=dict(url=url,ref=file_ref(path),reused_ref=file_ref(source))
        else:
            response=requests.get(url,timeout=30);response.raise_for_status();path.write_bytes(response.content)
            receipt=dict(url=url,http_status=response.status_code,ref=file_ref(path),read_at=datetime.now(timezone.utc).isoformat())
        receipt['status']='captured' if path.stat().st_size>1000 else 'response_does_not_contain_required_document'
        receipts.append(receipt)
    cohorts=[];queries=[]
    class Source:
        def fetchall(self,query,values,cache_key=None):
            assert query.lstrip().upper().startswith('SELECT') and 'FROM market_moneyflow_hsgt' in query
            start,end=values;assert params[0]<=start<=end<=params[1]
            part=frame[frame.trade_date.between(start,end)][['trade_date','north_money']]
            queries.append(dict(sql=query,params=list(values),rows=len(part)))
            return part.to_dict(orient='records')
    all_sessions=pd.DatetimeIndex(pd.to_datetime(runtime['dates']))
    for cohort in selection['cohorts']:
        dates=all_sessions[(all_sessions>=cohort['formation_start'])&(all_sessions<=cohort['end_date'])]
        state,metadata=load_northbound_flow_state_frame(start_date=dates[0],end_date=dates[-1],flow_window_bars=20,
            zscore_lookback_bars=120,zscore_threshold=.25,lag_bars=1,manager=Source())
        path=root/(cohort['window_id']+'.parquet');state.rename_axis('trade_date').reset_index().to_parquet(path,index=False)
        aligned=state.reindex(dates,method='ffill');raw_lagged=aligned.state_raw.shift(1,fill_value=False)
        clock_difference=raw_lagged.ne(aligned.state_applied).sum()
        missing=dates.difference(state.index)
        end=pd.Timestamp(cohort['end_date']);boundary=pd.Timestamp('2024-08-19')
        cohorts.append(dict(cohort_id=cohort['window_id'],start=str(dates[0].date()),end=str(end.date()),
            original_state_ref=file_ref(path),source_metadata=metadata,
            missing_observation_dates=missing.strftime('%Y-%m-%d').tolist(),
            china_session_lag_vs_original_observation_lag_different_days=int(clock_difference),
            status='requires_post_disclosure_change_net_flow_provenance' if end>=boundary else 'historical_source_and_calendar_admission_pending',
            semantic_change_first_date='2024-08-19' if end>=boundary else None,
            source_admitted=False))
    before=frame[frame.trade_date.lt('20240819')];after=frame[frame.trade_date.ge('20240819')]
    summary=[]
    for label,part in [('before_20240819',before),('from_20240819',after)]:
        summary.append(dict(period=label,rows=len(part),first=part.trade_date.min(),last=part.trade_date.max(),
            negative_rows=int(part.north_money.lt(0).sum()),zero_rows=int(part.north_money.eq(0).sum()),
            positive_rows=int(part.north_money.gt(0).sum()),missing_rows=int(part.north_money.isna().sum()),
            median=float(part.north_money.median()),maximum=float(part.north_money.max()),
            hgt_sgt_sum_max_difference=float((part.north_money-part.hgt-part.sgt).abs().max())))
    sample=frame[frame.trade_date.between('20240812','20240823')].to_dict(orient='records')
    body=dict(schema='trend_northbound_source_preparation.v1',status='prepared_not_admitted',
        code_ref=file_ref(__file__),native_code_ref=file_ref(Path(load_northbound_flow_state_frame.__code__.co_filename)),
        selection_ref=file_ref(args.selection),runtime_ref=file_ref(args.runtime),original_source_ref=file_ref(root/'original-source.parquet'),
        database_query=dict(sql=sql,params=list(params),rows=len(frame)),native_query_projections=queries,
        primary_sources=receipts,semantic_boundary='2024-08-19',source_summary=summary,boundary_date_rows=sample,
        cohorts=cohorts,provider_api_calls=0,public_source_requests=0 if args.raw_dir else len(receipts),candidate_returns_computed=0,
        boundary='Exchange rules stop separately publishing Northbound daily buy/sell totals from2024-08-19. The database still has numeric north_money; numeric continuity and the provider field name do not establish net-flow continuity. Values are preserved without relabeling them as net flow, replacing missing values with zero, or executing a candidate. Before-boundary observations still need source/calendar admission. Raw-state China-session order timing differs from the original observation-row lag when calendars differ; counts are recorded.')
    (root/'preparation.json').write_text(json.dumps(body,ensure_ascii=False,sort_keys=True,indent=2,default=str)+'\n',encoding='utf-8')
    print(json.dumps(dict(summary=summary,cohort_statuses=pd.Series([c['status'] for c in cohorts]).value_counts().to_dict(),
        boundary_date_rows=[{k:r[k] for k in ['trade_date','hgt','sgt','north_money']} for r in sample]),indent=2,default=str))


if __name__=='__main__':main()

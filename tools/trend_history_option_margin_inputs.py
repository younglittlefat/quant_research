"""Read existing option execution fields and prepare exchange minimum margin."""
from datetime import datetime,timezone
from pathlib import Path
import argparse
import json

import numpy as np
import pandas as pd
import requests

from trend_early_definitions import file_ref


def main():
    from common.mysql_manager import MySQLManager
    parser=argparse.ArgumentParser();parser.add_argument('--terms',required=True);parser.add_argument('--out',required=True)
    parser.add_argument('--raw-dir')
    args=parser.parse_args();root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    prepared=json.loads(Path(args.terms).read_text(encoding='utf-8'))
    reference=prepared['proposed_option_ref'];assert file_ref(reference['path'])==reference
    corrected=pd.read_parquet(reference['path']);manager=MySQLManager(initialize_schema=False)
    statements={
        'daily':("SELECT trade_date,ts_code,pre_settle,pre_close,open,high,low,close,settle,vol,amount,oi FROM tushare_etf_option_daily WHERE underlying_code=%s AND trade_date BETWEEN %s AND %s ORDER BY trade_date,ts_code",['OP510300.SH','20200814','20260908']),
        'underlying':("SELECT trade_date,ts_code,pre_close,close_price FROM instrument_daily WHERE data_type=%s AND LEFT(ts_code,6)=%s AND trade_date BETWEEN %s AND %s ORDER BY trade_date,ts_code",['etf','510300','20200813','20260908']),
    }
    frames={};receipts=[]
    with manager.get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            for name,(sql,params) in statements.items():
                if args.raw_dir:frame=pd.read_parquet(Path(args.raw_dir)/(name+'-raw.parquet'))
                else:cursor.execute(sql,params);frame=pd.DataFrame(list(cursor.fetchall()))
                frame.to_parquet(root/(name+'-raw.parquet'),index=False)
                receipts.append(dict(sql=sql,params=params,rows=len(frame),ref=file_ref(root/(name+'-raw.parquet')),
                    reused_source_ref=file_ref(Path(args.raw_dir)/(name+'-raw.parquet')) if args.raw_dir else None))
                frame.trade_date=pd.to_datetime(frame.trade_date);frames[name]=frame
                for column in set(frame.columns)-{'trade_date','ts_code'}:frame[column]=pd.to_numeric(frame[column],errors='raise').astype(float)
        connection.rollback()
    original=frames['daily'];spot=frames['underlying']
    assert not original.duplicated(['trade_date','ts_code']).any()
    assert spot.groupby('trade_date')[['pre_close','close_price']].nunique().le(1).all().all()
    spot=spot.drop_duplicates('trade_date').rename(columns={'pre_close':'underlying_pre_close','close_price':'underlying_close'})
    joined=corrected.merge(original,on=['trade_date','ts_code'],how='left',validate='one_to_one',suffixes=('','_raw'))
    for key in ['close','settle']:
        assert np.allclose(joined[key],joined[key+'_raw'],equal_nan=True,rtol=0,atol=0)
    joined=joined.drop(columns=['close_raw','settle_raw']).merge(spot[['trade_date','underlying_pre_close','underlying_close']],
        on='trade_date',how='left',validate='many_to_one')
    assert joined.underlying_pre_close.gt(0).all() and joined.underlying_close.gt(0).all()
    put=joined.call_put.eq('P');call=joined.call_put.eq('C');assert (put|call).all()
    p=joined.underlying_pre_close;k=joined.exercise_price;m=joined.per_unit
    put_otm=np.maximum(p-k,0.);call_otm=np.maximum(k-p,0.)
    put_margin=np.minimum(joined.pre_settle+np.maximum(.12*p-put_otm,.07*k),k)*m
    call_margin=(joined.pre_settle+np.maximum(.12*p-call_otm,.07*p))*m
    joined['opening_margin']=np.where(put,put_margin,call_margin)
    joined['margin_source_valid']=joined.pre_settle.gt(0)&joined.opening_margin.gt(0)&np.isfinite(joined.opening_margin)
    joined['source_admitted']=False
    joined.to_parquet(root/'proposed-execution-quotes.parquet',index=False)
    sources=[]
    for name,url in [
        ('contract','https://big5.sse.com.cn/assortment/options/contract/c/c_20230303_5717360.shtml'),
        ('combination','https://www.sse.com.cn/lawandrules/sselawsrules2025/option/c/c_20250610_10781452.shtml'),
    ]:
        response=requests.get(url,timeout=25);response.raise_for_status();path=root/(name+'.html');path.write_bytes(response.content)
        sources.append(dict(url=url,ref=file_ref(path)))
    result=dict(schema='trend_option_margin_input_preparation.v1',created_at=datetime.now(timezone.utc).isoformat(),
        code_ref=file_ref(__file__),terms_ref=file_ref(args.terms),queries=receipts,exchange_sources=sources,
        proposed_quote_ref=file_ref(root/'proposed-execution-quotes.parquet'),rows=len(joined),
        invalid_margin_rows=int((~joined.margin_source_valid).sum()),nonpositive_volume_rows=int((~joined.vol.gt(0)).sum()),
        no_execution_close_rows=int((~joined.close.gt(0)).sum()),provider_api_calls=0,public_source_requests=2,candidate_returns_computed=0,
        source_admitted=False,boundary='Existing vendor pre-settlement and underlying pre-close feed the published exchange minimum formula. Broker uplifts, historical override notices, actual close auction liquidity and combination acceptance are not certified. Opening and releasing a put spread require interim individual short margin; zero combination margin cannot be assumed before construction. Original 5 CNY and 50 bps option costs remain diagnostic assumptions.')
    (root/'preparation.json').write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ['rows','invalid_margin_rows','nonpositive_volume_rows','no_execution_close_rows']}),flush=True)


if __name__=='__main__':main()

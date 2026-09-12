"""Extend the original event-source projection in a research-only directory."""
from pathlib import Path
from hashlib import sha256
from copy import deepcopy
import argparse
import json
import shutil
import time

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref, read_reference


def block_projection(raw, prices, calendar, workflow, contracts):
    result = raw.copy()
    for column in ['price', 'vol', 'amount']:
        result[column] = pd.to_numeric(result[column], errors='coerce')
    result = result.merge(prices[['ts_code','trade_date','pre_close','volume']],
        on=['ts_code','trade_date'], how='left', validate='many_to_one').rename(columns={'volume':'daily_volume'})
    result['discount'] = result.price.div(result.pre_close.replace(0.,np.nan))-1.
    result['volume_share'] = result.vol.mul(100.).div(result.daily_volume.replace(0.,np.nan))
    for party in ['buyer','seller']:
        result[party] = result[party].fillna('').astype(str)
        result[party+'_norm'] = result[party].map(workflow._normalize_branch)
        result[party+'_inst'] = result[party].str.contains(contracts.INSTITUTION_PATTERN, regex=True, na=False).astype(int)
    result['visible_date_t1'] = result.trade_date.map(lambda day: workflow._visible_date(day,calendar,1))
    result['event_key'] = result[contracts.BLOCK_TRADE_FIELDS].fillna('').astype(str).agg('|'.join,axis=1).map(
        lambda value: sha256(value.encode('utf-8')).hexdigest())
    result['trade_dt'] = pd.to_datetime(result.trade_date.astype(str),errors='coerce')
    result['visible_dt'] = pd.to_datetime(result.visible_date_t1.astype(str),format='%Y%m%d',errors='coerce')
    return result.drop_duplicates('event_key',keep='last')


def main():
    from common.mysql_manager import MySQLManager
    from scripts.research.adaptive_etf_rotation import adaptive_etf_rotation_iter138_block_trade_workflow as workflow
    from scripts.research.adaptive_etf_rotation import adaptive_etf_rotation_iter138_block_trade_contracts as contracts
    parser=argparse.ArgumentParser()
    parser.add_argument('--snapshot',required=True)
    parser.add_argument('--recent',required=True)
    parser.add_argument('--query-cache')
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    out=Path(args.out);assert not out.exists();out.mkdir(parents=True)
    shutil.copyfile(__file__,out/Path(__file__).name)
    started=time.perf_counter()
    snapshot_ref,recent_ref=file_ref(args.snapshot),file_ref(args.recent)
    snapshot,recent=read_reference(snapshot_ref),read_reference(recent_ref)
    assert recent['finding']['status']=='source_acquired_not_admitted'
    def frame(reference):
        assert file_ref(reference['path'])['sha256']==reference['sha256']
        return pd.read_parquet(reference['path'])
    old_block,old_holder=[frame(snapshot['source_refs'][k]) for k in ['block','holder']]
    raw_block=frame(recent['finding']['raw_refs']['block_trade'])
    raw_holder=frame(recent['finding']['raw_refs']['stk_holdertrade'])
    queries=[];manager=MySQLManager(initialize_schema=False)
    with manager.get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            def select(sql,params):
                assert sql.lstrip().upper().startswith('SELECT')
                query_started=time.perf_counter()
                cached=Path(args.query_cache)/f'query-{len(queries)+1:03d}.parquet' if args.query_cache else None
                if cached is not None:
                    assert cached.exists()
                    result=pd.read_parquet(cached)
                else:
                    cursor.execute(sql,params)
                    result=pd.DataFrame(list(cursor.fetchall()),columns=[c[0] for c in cursor.description])
                path=out/f'query-{len(queries)+1:03d}.parquet';result.to_parquet(path,index=False)
                queries.append(dict(sql=sql,params=list(params),rows=len(result),result_ref=file_ref(path),seconds=time.perf_counter()-query_started,
                    reused_query_result_ref=file_ref(cached) if cached else None))
                (out/'query-receipts.json').write_text(json.dumps(queries,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
                print(json.dumps(dict(query=len(queries),rows=len(result))),flush=True)
                return result
            # Preserve the source builder's original HS300 inventory interval.
            weights=select('SELECT con_code, trade_date, weight FROM index_weight WHERE index_code=%s AND trade_date<=%s ORDER BY trade_date, con_code',
                (contracts.INDEX_CODE,contracts.HISTORY_END_DATE))
            weights.trade_date=pd.to_datetime(weights.trade_date.astype(str),format='%Y%m%d',errors='raise')
            weights.weight=pd.to_numeric(weights.weight,errors='coerce')
            weights=weights.dropna().drop_duplicates(['trade_date','con_code'],keep='last')
            valid,weight_audit=workflow.filter_complete_weight_snapshots(weights)
            codes=sorted(valid[valid.trade_date.between(pd.Timestamp(contracts.PLANNED_START_DATE),pd.Timestamp(contracts.PLANNED_END_DATE))].con_code.astype(str).unique())
            assert set(old_block.ts_code)<=set(codes),'old source has codes outside reconstructed original inventory'
            weight_audit.to_parquet(out/'original-universe-audit.parquet',index=False)
            calendar=select('SELECT DISTINCT trade_date FROM instrument_daily WHERE ts_code=%s AND trade_date BETWEEN %s AND %s ORDER BY trade_date',
                (contracts.RISK_ETF,contracts.HISTORY_START_DATE,'20260908')).trade_date.astype(str).tolist()
            selected=raw_block[raw_block.ts_code.isin(codes)].copy()
            price_codes=sorted(selected.ts_code.unique());parts=[]
            for number in range(0,len(price_codes),100):
                chunk=price_codes[number:number+100]
                parts.append(select("SELECT ts_code,trade_date,pre_close,volume FROM instrument_daily WHERE data_type='stock' AND trade_date BETWEEN %s AND %s AND ts_code IN ("+','.join(['%s']*len(chunk))+') ORDER BY trade_date,ts_code',
                    ('20260414','20260908',*chunk)))
        connection.rollback()
    prices=pd.concat(parts,ignore_index=True)
    prices.trade_date=prices.trade_date.astype(str)
    for column in ['pre_close','volume']:prices[column]=pd.to_numeric(prices[column],errors='coerce')
    assert not prices.duplicated(['ts_code','trade_date']).any()
    new_block=block_projection(selected,prices,calendar,workflow,contracts)
    assert new_block[['pre_close','daily_volume']].notna().all().all(),'recent selected block events lack actual stock denominators'
    assert new_block.pre_close.gt(0).all() and new_block.daily_volume.gt(0).all()
    assert set(new_block.event_key).isdisjoint(set(old_block.event_key))
    # The original fetcher requested the eleven default fields and deduplicated
    # exact responses before adding its derived ratio and date columns.
    holder_fields=['ts_code','ann_date','holder_name','holder_type','in_de','change_vol','change_ratio','after_share','after_ratio','avg_price','total_share']
    new_holder=raw_holder[holder_fields].drop_duplicates().copy()
    for column in holder_fields:
        new_holder[column]=new_holder[column].map(lambda value: str(value) if pd.notna(value) else np.nan)
    selected_holder=new_holder[new_holder.ts_code.isin(snapshot['stock_codes'])].copy()
    selected_holder['ann_dt']=pd.to_datetime(selected_holder.ann_date.astype(str),errors='coerce')
    ratio=pd.to_numeric(selected_holder.change_ratio,errors='coerce').abs()
    fallback=pd.to_numeric(selected_holder.change_vol,errors='coerce').abs()/pd.to_numeric(selected_holder.total_share,errors='coerce').replace(0.,np.nan)*100.
    selected_holder['ratio']=ratio.fillna(fallback).fillna(0.).div(100.).clip(0.,1.)
    selected_holder['in_de']=selected_holder.in_de.astype(str).str.upper()
    selected_holder=selected_holder.dropna(subset=['ann_dt'])
    combined_block=pd.concat([old_block,new_block[old_block.columns]],ignore_index=True)
    combined_holder=pd.concat([old_holder,selected_holder],ignore_index=True)
    pd.testing.assert_frame_equal(combined_block.iloc[:len(old_block)].reset_index(drop=True),old_block.reset_index(drop=True),check_dtype=False)
    pd.testing.assert_frame_equal(combined_holder.iloc[:len(old_holder)][old_holder.columns].reset_index(drop=True),old_holder.reset_index(drop=True),check_dtype=False)
    combined_block.to_parquet(out/'block-extended.parquet',index=False)
    combined_holder.to_parquet(out/'holder-extended.parquet',index=False)
    (out/'query-receipts.json').write_text(json.dumps(queries,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    result=deepcopy(snapshot)
    result.update(status='recent_event_projection_prepared_not_admitted',parent_snapshot_ref=snapshot_ref,recent_capture_ref=recent_ref)
    result['source_refs'].update(block=file_ref(out/'block-extended.parquet'),holder=file_ref(out/'holder-extended.parquet'))
    result['normalization']=dict(original_block_universe=codes,original_block_universe_size=len(codes),
        new_block_source_rows=len(raw_block),new_block_selected_rows=len(new_block),original_block_rows=len(old_block),
        new_holder_full_field_unique_rows=len(raw_holder),new_holder_original_default_field_rows=len(new_holder),new_holder_selected_rows=len(selected_holder),
        original_holder_rows=len(old_holder),old_rows_unchanged=True,original_code_universe_end=contracts.PLANNED_END_DATE,
        block_volume_units='Provider block vol is10000 shares; instrument_daily volume retains provider daily vol in100-share hands, so original multiplier100 remains.',
        holder_ratio_boundary='Original fallback to total_share and clipping are preserved; no change to original economic formula.',
        query_receipts_ref=file_ref(out/'query-receipts.json'),queries=0 if args.query_cache else len(queries),
        reused_queries=len(queries) if args.query_cache else 0,seconds=time.perf_counter()-started,
        candidate_returns_computed=0,provider_requests=0,code_refs=[file_ref(__file__),file_ref(workflow.__file__),file_ref(contracts.__file__)])
    (out/'snapshot.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result['normalization']),flush=True)


if __name__=='__main__':main()

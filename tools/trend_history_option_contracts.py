"""Prepare dated 510300 option terms from six primary exchange adjustments.

This preserves the old rows and records their difference; it does not execute
an account, rewrite provider storage, or grant research source admission.
"""
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
import argparse
import json
import sys

import numpy as np
import pandas as pd
import requests

from trend_early_definitions import file_ref

ANNOUNCEMENTS = [
    ('2021-01-18',10132,'https://www.sse.com.cn/assortment/options/disclo/update/c/c_20210115_5303230.shtml'),
    ('2022-01-19',10156,'https://www.sse.com.cn/assortment/options/disclo/update/c/c_20220118_5686273.shtml'),
    ('2023-01-16',10157,'https://www.sse.com.cn/assortment/options/disclo/update/c/c_20230113_5715181.shtml'),
    ('2024-01-18',10214,'https://www.sse.com.cn/assortment/options/disclo/update/c/c_20240117_5734705.shtml'),
    ('2025-06-18',10226,'https://www.sse.com.cn/assortment/options/disclo/update/c/c_20250617_10782153.shtml'),
    ('2026-01-19',10260,'https://star.sse.com.cn/assortment/options/disclo/update/c/c_20260116_10805396.shtml'),
]


def corrections(original, rules):
    """Change historical terms only where an exact exchange table row matches."""
    output=original.copy();output['terms_rule']='standard_10000_or_post_adjustment'
    output['terms_effective_date']=pd.NaT
    assert not output.duplicated(['trade_date','ts_code']).any()
    assert output.groupby('ts_code').per_unit.nunique().eq(1).all()
    assert output.groupby('ts_code').exercise_price.nunique().eq(1).all()
    assert set(output.per_unit.unique()) <= {10000,*rules}
    differences=[]
    for multiplier,rule in rules.items():
        selected=output.per_unit.eq(multiplier)
        output.loc[selected,'terms_effective_date']=pd.Timestamp(rule['effective_date'])
        table=rule['table'];lookup={round(row['new_strike'],3):row['old_strike'] for row in table}
        assert len(lookup)==len(table)
        assert set(output.loc[selected,'exercise_price'].round(3)) <= set(lookup), 'strike absent from exchange table'
        before=selected & output.trade_date.lt(pd.Timestamp(rule['effective_date']))
        output.loc[before,'per_unit']=10000.
        output.loc[before,'exercise_price']=output.loc[before,'exercise_price'].round(3).map(lookup)
        output.loc[before,'terms_rule']='exchange_exact_table_restore_pre_adjustment'
        differences.append(dict(effective_date=rule['effective_date'],adjusted_multiplier=multiplier,
            affected_contracts=int(output.loc[before,'ts_code'].nunique()),changed_rows=int(before.sum()),
            source_ref=rule['html_ref']))
    assert np.isfinite(output[['exercise_price','per_unit']].to_numpy()).all()
    assert output[['exercise_price','per_unit']].gt(0).all().all()
    pd.testing.assert_frame_equal(original.drop(columns=['exercise_price','per_unit']),
        output[original.columns].drop(columns=['exercise_price','per_unit']),check_exact=True)
    return output,differences


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--sources',required=True)
    parser.add_argument('--native',required=True);parser.add_argument('--old-trades',required=True)
    parser.add_argument('--out',required=True);parser.add_argument('--exchange-dir');args=parser.parse_args()
    root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    source=json.loads(Path(args.sources).read_text(encoding='utf-8'))
    ref=source['sources']['I11']['options']['ref'];assert file_ref(ref['path'])==ref
    original=pd.read_parquet(ref['path']);rules={};requests_count=0
    for effective,multiplier,url in ANNOUNCEMENTS:
        path=root/f'exchange-{effective}.html'
        if args.exchange_dir:
            raw=(Path(args.exchange_dir)/path.name).read_bytes()
        else:
            response=requests.get(url,timeout=25);requests_count+=1;response.raise_for_status();raw=response.content
        path.write_bytes(raw)
        html=raw.decode('utf-8');tables=pd.read_html(StringIO(html))
        candidates=[t for t in tables if t.shape[1]==5 and str(multiplier) in t.to_string(index=False)]
        assert len(candidates)==1,(effective,len(candidates))
        numeric=candidates[0].apply(pd.to_numeric,errors='coerce').dropna()
        assert len(numeric)>=10 and numeric.iloc[:,3].eq(10000).all() and numeric.iloc[:,4].eq(multiplier).all()
        rules[multiplier]=dict(effective_date=effective,url=url,html_ref=file_ref(path),
            table=[dict(old_strike=float(row[1]),new_strike=float(row[2]),old_multiplier=int(row[3]),
                        new_multiplier=int(row[4])) for row in numeric.itertuples(index=False,name=None)])
        print(f'Captured exchange adjustment {effective}: {len(numeric)} strike rows',flush=True)
    output,differences=corrections(original,rules)
    path=root/'proposed-dated-options.parquet';output.to_parquet(path,index=False)
    changed=output.exercise_price.ne(original.exercise_price)|output.per_unit.ne(original.per_unit)
    diff=output.loc[changed].copy();diff['old_exercise_price']=original.loc[changed,'exercise_price'];diff['old_per_unit']=original.loc[changed,'per_unit']
    diff.to_parquet(root/'historical-term-differences.parquet',index=False)
    old=pd.read_csv(args.old_trades,float_precision='round_trip');old=old[old.asset_class.eq('option')].copy()
    old.trade_date=pd.to_datetime(old.trade_date)
    compared=old.merge(output,on=['trade_date','ts_code'],how='left',validate='many_to_one',suffixes=('','_source'))
    compared['source_missing']=~compared.close.gt(0)&~compared.settle.gt(0)
    compared['price_difference']=(compared.execution_price-compared.close.where(compared.close.gt(0),compared.settle)).abs()
    compared['multiplier_difference']=compared.multiplier-compared.per_unit
    compared.to_parquet(root/'original-option-fill-comparison.parquet',index=False)
    # Missing/stale old holding marks are retained as failures, not normalized.
    sys.path.insert(0,str(Path(args.native)))
    from scripts.research.trend_following import trend_iter11_common_beta_convexity_crisis_alpha_replacement as native
    spot_ref=source['sources']['I11']['underlying_close']['ref'];assert file_ref(spot_ref['path'])==spot_ref
    spot=pd.read_parquet(spot_ref['path']).set_index('trade_date').underlying_close
    old_dates=dict(tuple(original.groupby('trade_date',sort=False)));new_dates=dict(tuple(output.groupby('trade_date',sort=False)))
    selections=[]
    for date,frame in old_dates.items():
        if date not in spot.index:continue
        for item in ['I11-B01','I11-B02','I11-B03','I11-B04','I11-B05']:
            a=native.select_option_structure(item,date=date,frame=frame,underlying_close=float(spot.loc[date]))
            b=native.select_option_structure(item,date=date,frame=new_dates[date],underlying_close=float(spot.loc[date]))
            old_ids=tuple(x.ts_code for x in a);new_ids=tuple(x.ts_code for x in b)
            selections.append(dict(trade_date=date,item_id=item,old_contracts=';'.join(old_ids),new_contracts=';'.join(new_ids),
                changed_contract_selection=old_ids!=new_ids,
                changed_terms=tuple((x.ts_code,x.per_unit,x.exercise_price) for x in a)!=tuple((x.ts_code,x.per_unit,x.exercise_price) for x in b)))
    selections=pd.DataFrame(selections);selections.to_parquet(root/'daily-selection-term-comparison.parquet',index=False)
    result=dict(schema='trend_option_dated_terms_preparation.v1',created_at=datetime.now(timezone.utc).isoformat(),
        source_ref=file_ref(args.sources),original_option_ref=ref,proposed_option_ref=file_ref(path),
        code_ref=file_ref(__file__),native_code_ref=file_ref(native.__file__),rules=rules,differences=differences,
        original_price_rows_preserved=len(original),changed_term_rows=int(changed.sum()),
        historical_option_fills=len(compared),old_fills_with_changed_multiplier=int(compared.multiplier_difference.abs().gt(1e-9).sum()),
        max_old_fill_price_difference=float(compared.price_difference.max()),
        old_fills_missing_current_quote=int(compared.source_missing.sum()),
        old_fills_with_changed_price=int(compared.price_difference.gt(1e-9).sum()),
        hypothetical_daily_selections=len(selections),changed_daily_selections=int(selections.changed_contract_selection.sum()),
        changed_daily_selection_terms=int(selections.changed_terms.sum()),public_source_requests=requests_count,provider_api_calls=0,
        candidate_returns_computed=0,execution_admitted=False,
        boundary='Primary exchange tables restore only the 510300 historical contract terms. Old intentions and failures remain frozen. Daily selection comparison is an input diagnostic, not an executed path. Other underlying option terms, volume, source horizons, cash, combinations and expiry handling are separate checks.')
    (root/'preparation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ['original_price_rows_preserved','changed_term_rows','old_fills_with_changed_multiplier','changed_daily_selections','candidate_returns_computed']}),flush=True)


if __name__=='__main__':main()

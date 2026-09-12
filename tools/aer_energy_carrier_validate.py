"""Read raw159930inputs and PDF pages; no normalization/account or candidate calculation."""
from decimal import Decimal
from pathlib import Path
import json
import platform
import sys
import pandas as pd
from pypdf import PdfReader
from quant_research.adapters.storage import read_json, write_json, file_hash

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/aer-energy-carrier-source-v1'


def main():
    assert not (OUT/'raw-validation.json').exists()
    plan = read_json(OUT/'plan.json'); receipts = read_json(OUT/'provider/receipt.json')
    assert receipts['calls'] == 3 and len(receipts['requests']) == 3
    assert plan['source_contract']['code_refs'][Path(__file__).name]['sha256'] == file_hash(__file__)
    assert file_hash(OUT/'prior-database.json') == read_json(OUT/'prior-freeze.json')['object_ref']['sha256']
    frames = {}; receipt_checks = []
    for row in receipts['requests']:
        ok = row['status'] in ['received','empty_response']
        receipt_checks.append({'endpoint': row['endpoint'], 'received': ok, 'minimum_points': row['minimum_points'], 'status': row['status']})
        if ok:
            path = OUT/'provider'/row['file']; assert file_hash(path) == row['sha256']
            frames[row['endpoint']] = pd.read_parquet(path)
    result = {'receipts': receipt_checks, 'new_provider_calls': 3, 'current43scope_unchanged': True,
        'candidate_returns': None, 'candidate_designed': False, 'full_native_input_or_Base_validation': False}
    if len(frames) == 3:
        daily, adj, div = [frames[k].copy() for k in ['fund_daily','fund_adj','fund_div']]
        calendar = pd.read_parquet(OUT/'calendar.parquet')
        days = sorted(pd.to_datetime(calendar.loc[calendar.is_open.astype(int).eq(1), 'cal_date']).dt.strftime('%Y%m%d').tolist())
        assert len(days) == 1222
        for f in [daily, adj]:
            f['trade_date'] = pd.to_datetime(f.trade_date).dt.strftime('%Y%m%d')
        unique = all(not f.duplicated(['ts_code','trade_date']).any() for f in [daily, adj])
        result['daily_rows'] = len(daily); result['adj_rows'] = len(adj); result['rights_rows'] = len(div)
        result['unique_code_dates'] = unique
        result['symbol_identity'] = all(set(f.ts_code) <= {'159930.SZ'} for f in [daily, adj, div])
        result['daily_missing_dates'] = sorted(set(days)-set(daily.trade_date)); result['daily_extra_dates'] = sorted(set(daily.trade_date)-set(days))
        result['adj_missing_dates'] = sorted(set(days)-set(adj.trade_date)); result['adj_extra_dates'] = sorted(set(adj.trade_date)-set(days))
        if unique:
            joined = daily.merge(adj, on=['ts_code','trade_date'], how='outer', validate='one_to_one').sort_values('trade_date')
            cols = ['open','high','low','close','pre_close','vol','amount','adj_factor']
            numeric = joined[cols].apply(pd.to_numeric, errors='coerce')
            result['null_numeric_cells'] = int(numeric.isna().sum().sum())
            positive = numeric[['open','high','low','close','pre_close','adj_factor']].gt(0).all(axis=1)
            relation = numeric.high.ge(numeric[['open','close','low']].max(axis=1)) & numeric.low.le(numeric[['open','close','high']].min(axis=1))
            valid = positive & relation & numeric[['vol','amount']].ge(0).all(axis=1)
            result['invalid_numeric_dates'] = joined.loc[~valid,'trade_date'].tolist()
            result['zero_volume_dates'] = joined.loc[numeric.vol.eq(0),'trade_date'].tolist()
            prior = read_json(OUT/'prior-database.json'); mapping = {'open_price':'open','high_price':'high','low_price':'low',
                'close_price':'close','pre_close':'pre_close','volume':'vol','amount':'amount','adj_factor':'adj_factor'}
            indexed = joined.set_index('trade_date'); differences = []; checked = 0; old_nulls = []; absent = []
            for row in prior['daily']:
                date = row['trade_date']
                if date not in indexed.index: absent.append(date); continue
                for old, new in mapping.items():
                    value = indexed.loc[date,new]
                    if row[old] is None:
                        old_nulls.append({'date':date,'field':old,'new':None if pd.isna(value) else float(value)}); continue
                    checked += 1
                    if pd.isna(value) or Decimal(str(row[old])) != Decimal(str(value)):
                        differences.append({'date':date,'field':old,'old':row[old],'new':None if pd.isna(value) else float(value),
                            'absolute_difference': None if pd.isna(value) else str(abs(Decimal(str(row[old]))-Decimal(str(value))))})
            old_dates = {r['trade_date'] for r in prior['daily']}
            added = joined.loc[~joined.trade_date.isin(old_dates), ['trade_date']+cols]
            changes = joined.loc[joined.adj_factor.ne(joined.adj_factor.shift()) & joined.adj_factor.shift().notna(), ['trade_date','adj_factor']]
            write_json(OUT/'old-new-comparison.json', {'old_daily_rows':len(prior['daily']), 'non_null_cells_checked':checked,
                'strict_decimal_differences':differences, 'old_null_cells':old_nulls, 'old_dates_absent_from_new':absent,
                'added_dates_and_values':added.to_dict('records'), 'prior_rights_rows':prior['rights'], 'new_rights_rows':div.to_dict('records'),
                'original_rows_not_overwritten':True, 'unit_conversion_applied_to_raw_comparison':False})
            result.update(old_non_null_cells_checked=checked, strict_old_new_differences=len(differences),
                old_null_cells=old_nulls, added_dates=added.trade_date.tolist(), added_dates_all_positive_volume=bool(added.vol.gt(0).all()),
                adjustment_changes=changes.to_dict('records'), empty_dividend_response_not_no_action_proof=div.empty)
            result['full_raw_market_numeric_coverage'] = bool(result['symbol_identity'] and not any(result[k] for k in ['daily_missing_dates','daily_extra_dates','adj_missing_dates','adj_extra_dates','invalid_numeric_dates','null_numeric_cells']))
    docs = read_json(OUT/'document-capture.json'); pages = {}; inventory = []
    for row in docs['requests']:
        if row['status'] != 'received':
            inventory.append({'id':row['id'],'status':row['status']}); continue
        path = OUT/'documents'/row['file']; assert file_hash(path) == row['sha256']
        reader = PdfReader(path); extracted = [p.extract_text() or '' for p in reader.pages]
        pages[row['id']] = [{'page':i+1,'text':v} for i,v in enumerate(extracted)]
        inventory.append({'id':row['id'],'status':row['status'],'pages':len(extracted),'sha256':row['sha256'],
            'identity_pages':[i+1 for i,v in enumerate(extracted) if '159930' in v],
            'action_pages':[i+1 for i,v in enumerate(extracted) if any(s in v for s in ['利润分配','份额折算','分红','停牌'])]})
    write_json(OUT/'document-pages.json', pages); write_json(OUT/'document-inventory.json', inventory)
    write_json(OUT/'raw-validation.json', result)
    write_json(OUT/'validation-runtime.json', {'python':sys.version,'executable':sys.executable,'platform':platform.platform(),
        'validator_sha256':file_hash(__file__), 'pandas_version':pd.__version__})
    print(json.dumps({'raw':result,'documents':inventory}, ensure_ascii=False), flush=True)


if __name__ == '__main__': main()

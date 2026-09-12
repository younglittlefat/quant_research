"""Complete the source request inventory from the original variable-table loaders."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import argparse
import json

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_history_recent_source_plan import ROOT, PREP


def main(out):
    require(not out.exists(), 'source plan already exists')
    prior_ref = ref(PREP / 'recent-source-request-plan-v3.json')
    prior = read_json(verify_ref(prior_ref, ROOT))
    verify_ref(prior['code_ref'], ROOT)
    body = deepcopy(prior)
    inputs = pd.read_pickle(verify_ref(body['calendar_ref'], ROOT))
    calendar = pd.DatetimeIndex(inputs['calendar'])
    requests = body['requests']
    for date in calendar[calendar >= pd.Timestamp('2026-05-16')].strftime('%Y%m%d'):
        requests.append(dict(endpoint='top_inst', mode='single', cap=10000,
            params=dict(trade_date=date), date_field='trade_date'))
        for market in ['1', '3']:
            requests.append(dict(endpoint='hsgt_top10', mode='single', cap=11,
                params=dict(trade_date=date, market_type=market), date_field='trade_date',
                cap_basis='Semantic maximum10 ranked stocks per market/date. Ranks and unique identifiers are validated; missing buy/sell fields remain unavailable observations.'))
    # Table-wide max dates covered only six funds. Query actual daily scope for
    # the whole recent interval, then retain only original peer/target mappings.
    for date in calendar[calendar >= pd.Timestamp('2025-12-02')].strftime('%Y%m%d'):
        requests.append(dict(endpoint='fund_share', mode='pages', page_limit=2000, max_pages=10,
            params=dict(trade_date=date, limit=2000, offset=0), date_field='trade_date',
            source_scope='All returned fund rows, later intersected with the original1720 static peers and20 original target ETFs. Date is the provider share observation/change date.'))
    body['fields']['balancesheet_vip'] += ',comp_type,total_liab,total_hldr_eqy_exc_min_int,cip,fix_assets,use_right_assets'
    body['fields']['income_vip'] += ',oth_impair_loss_assets,rd_exp'
    body['fields']['cashflow_vip'] = 'ts_code,ann_date,f_ann_date,end_date,report_type,comp_type,update_flag,n_cashflow_act,free_cashflow,c_pay_acq_const_fiolta'
    body['fields']['top_inst'] = 'trade_date,ts_code,exalter,side,buy,buy_rate,sell,sell_rate,net_buy,reason'
    body['fields']['hsgt_top10'] = 'trade_date,ts_code,name,close,change,rank,market_type,amount,net_amount,buy,sell'
    body['fields']['fund_share'] = 'ts_code,trade_date,fd_share'
    for endpoint in ['income_vip', 'balancesheet_vip', 'cashflow_vip']:
        for period in ['20251231', '20260331', '20260630']:
            if any(r['endpoint'] == endpoint and r['params'].get('period') == period for r in requests):
                continue
            requests.append(dict(endpoint=endpoint, mode='pages', page_limit=2000, max_pages=20,
                params=dict(period=period, report_type='1', limit=2000, offset=0),
                date_field='end_date', expected_period=period))
    for number, request in enumerate(requests, 1):
        request.update(query_id=f'Q{number:04d}', attempt=1, parent=None)
    docs_prior = body['docs_ref']
    docs = read_json(verify_ref(docs_prior, ROOT))
    docs.update(previous_ref=docs_prior, documentation_tool_operations=65,
        counting=docs['counting'] + ' Added3 source searches,3 raw documentation opens,1 exact search,1 HSGT raw open and2 financial field opens; total65.')
    for endpoint, doc_id, cap in [('top_inst',107,10000), ('fund_share',207,2000), ('cashflow_vip',44,None), ('hsgt_top10',48,None)]:
        docs['sources'].append(dict(endpoint=endpoint, url=f'https://tushare.pro/wctapi/documents/{doc_id}.md', documented_or_conservative_cap=cap))
    docs['important_boundaries'].extend([
        'Original HSGT top10 table has amounts/ranks through20260515 but buy/sell/net values end20240816. A complete response cannot recreate discontinued fields.',
        'Fund-share global last date described only six codes. Current per-code horizons differ; original broad static peer identity and source-date semantics remain required.',
        'Original I10 income/balance/cashflow tables end at2026Q1. Added exact original columns and2025Q4/2026Q1/Q2 reads; accounting source adapters must reject conflicting duplicate versions.'])
    docs_path = out.with_name('recent-source-docs-v6.json')
    require(not docs_path.exists(), 'documentation record already exists')
    write_json(docs_path, docs)
    profile_ref = ref(PREP / 'remaining-native-source-profiles-v2/profile.json')
    profile = read_json(verify_ref(profile_ref, ROOT))
    share_profile_ref = ref(PREP / 'fund-share-code-horizons-v1/profile.json')
    share_profile = read_json(verify_ref(share_profile_ref, ROOT))
    body.update(code_ref=ref(__file__), prior_plan_ref=prior_ref, docs_ref=ref(docs_path),
        max_provider_calls=5000, max_seconds=18000, already_incurred_preparation_data_calls=96,
        preparation_charges=dict(documentation_operations=65, read_only_accounting_profiles=8,
            read_only_financial_snapshot_and_curve_profile=8, read_only_supplemental_metadata=6,
            remaining_variable_source_profiles_including_failed_serialization=8, fund_share_code_profile=1),
        request_counts=dict(Counter(r['endpoint'] for r in requests)),
        resource_rationale='The2103 initial requests missed variable-table financial/seat/channel sources and per-code fund-share gaps. Add actual daily queries and required financial fields before acquisition.5000 calls and18000 seconds include paged fund-share completion, prior request continuations, mapped contract holdings, splits and bounded retries; unfinished requests remain unresolved.',
        supplemental_preparation_seconds=body.get('supplemental_preparation_seconds', 0.) + profile['seconds'] + share_profile['seconds'] +
            sum(r['seconds'] for r in profile['receipts'][:5]),
        preparation_source_refs=[*body['preparation_source_refs'], prior_ref, prior['code_ref'], profile_ref,
            profile['prior_receipts_ref'], profile['prior_failure_ref'], share_profile_ref, share_profile['result_ref']])
    body['boundaries'].extend(docs['important_boundaries'][-3:])
    for reference in body['preparation_source_refs']:
        verify_ref(reference, ROOT)
    write_json(out, body)
    print(json.dumps(dict(initial_requests=len(requests), request_counts=body['request_counts'],
        provider_call_bound=5000, preparation_calls=96, plan_ref=ref(out))), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    main(Path(args.out))

"""Freeze bounded requests for the selected original formulas' recent gaps."""
from pathlib import Path
import argparse
import json

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-final'
NATIVE = Path('D:/git/backtesting/.worktrees/trend-capital-100k')
ROOTS = ['IF.CFX', 'IH.CFX', 'IC.CFX', 'AL.SHF', 'CU.SHF', 'HC.SHF',
         'I.DCE', 'J.DCE', 'JM.DCE', 'NI.SHF', 'RB.SHF', 'ZN.SHF']
EXCHANGES = {'CFX': 'CFFEX', 'SHF': 'SHFE', 'DCE': 'DCE'}
BASE = 'ts_code,ann_date,f_ann_date,end_date,report_type,update_flag'
FIELDS = {
    'balancesheet_vip': BASE + ',money_cap,st_borr,non_cur_liab_due_1y,lt_borr,bond_payable,total_assets',
    'income_vip': BASE + ',comp_type,total_profit,fin_exp,fin_exp_int_exp,total_revenue,revenue,operate_profit,n_income_attr_p,invest_income,oth_income,fv_value_chg_gain,asset_disp_income,assets_impair_loss,credit_impa_loss',
    'forecast_vip': 'ts_code,ann_date,end_date,type,p_change_min,p_change_max,net_profit_min,net_profit_max,last_parent_net,first_ann_date,summary,change_reason',
    'express_vip': 'ts_code,ann_date,end_date,revenue,operate_profit,total_profit,n_income',
    'fund_portfolio': 'ts_code,ann_date,end_date,symbol,mkv,amount,stk_mkv_ratio,stk_float_ratio',
    'fut_basic': 'ts_code,symbol,exchange,name,fut_code,multiplier,trade_unit,per_unit,quote_unit,quote_unit_desc,d_mode_desc,list_date,delist_date,d_month,last_ddate,trade_time_desc',
    'fut_mapping': 'ts_code,trade_date,mapping_ts_code',
    'fut_daily': 'ts_code,trade_date,pre_close,pre_settle,open,high,low,close,settle,vol,amount,oi,oi_chg',
    'fut_holding': 'trade_date,symbol,broker,vol,vol_chg,long_hld,long_chg,short_hld,short_chg',
    'fut_wsr': 'trade_date,symbol,fut_name,warehouse,wh_id,pre_vol,vol,vol_chg,area,year,grade,brand,place,pd,is_ct,unit,exchange',
    'fx_daily': 'ts_code,trade_date,bid_open,bid_close,bid_high,bid_low,ask_open,ask_close,ask_high,ask_low,tick_qty',
    'repo_daily': 'ts_code,trade_date,repo_maturity,pre_close,open,high,low,close,weight,weight_r,amount,num',
    'yc_cb': 'trade_date,ts_code,curve_type,curve_term,yield',
    'top_list': 'trade_date,ts_code,name,close,pct_change,turnover_rate,amount,l_sell,l_buy,l_amount,net_amount,net_rate,amount_rate,float_values,reason',
    'repurchase': 'ts_code,ann_date,end_date,proc,exp_date,vol,amount,high_limit,low_limit',
    'research_report': 'trade_date,abstr,title,report_type,author,name,ts_code,inst_csname,ind_name,url',
    'opt_basic': 'ts_code,symbol,exchange,name,per_unit,opt_code,opt_type,call_put,exercise_type,exercise_price,opt_multiplier,s_month,maturity_date,list_price,list_date,delist_date,last_edate,last_ddate,quote_unit,min_price_chg',
    'opt_daily': 'ts_code,trade_date,exchange,pre_settle,pre_close,open,high,low,close,settle,vol,amount,oi',
}


def interval_job(endpoint, start, end, cap, **params):
    return dict(endpoint=endpoint, mode='interval', cap=cap,
        params=dict(params, start_date=start, end_date=end),
        date_field='ann_date' if endpoint in ['forecast_vip', 'express_vip', 'repurchase'] else 'trade_date')


def plan(path):
    require(not path.exists(), 'source plan already exists')
    extension_ref = ref(OUT / 'input-preparation/extended-inputs-v2/extension.json')
    extension = read_json(verify_ref(extension_ref, ROOT))
    inputs = pd.read_pickle(verify_ref(extension['new_input_ref'], ROOT))
    calendar = pd.DatetimeIndex(inputs['calendar'])
    require(calendar[-1] == pd.Timestamp('2026-09-08'), 'selected ending session changed')
    end = '20260908'
    requests = []
    # Existing current tables have Q1 but not Q2 debt/interest/quality details.
    # Capture both periods so late revisions cannot be silently lost.
    for endpoint in ['balancesheet_vip', 'income_vip']:
        for period in ['20260331', '20260630']:
            requests.append(dict(endpoint=endpoint, mode='pages', page_limit=2000, max_pages=20,
                params=dict(period=period, report_type='1', limit=2000, offset=0),
                date_field='end_date', expected_period=period))
    requests.append(dict(endpoint='fund_portfolio', mode='pages', page_limit=8000, max_pages=300,
        params=dict(period='20260630', limit=8000, offset=0), date_field='end_date', expected_period='20260630'))
    requests += [interval_job('forecast_vip', '20260430', end, 3500),
                 dict(endpoint='express_vip', mode='pages', page_limit=2000, max_pages=20,
                      params=dict(start_date='20260508', end_date=end, limit=2000, offset=0), date_field='ann_date'),
                 interval_job('repurchase', '20260717', end, 2000),
                 interval_job('research_report', '20260717', end, 1000),
                 interval_job('fx_daily', '20260605', end, 1000, ts_code='USDCNH.FXCM'),
                 interval_job('repo_daily', '20260605', end, 2000)]
    requests += [interval_job('yc_cb', '20260610', end, 2000, ts_code='1001.CB', curve_type='0', curve_term=term)
                 for term in [1, 5, 10]]
    for root in ROOTS:
        requests.append(dict(endpoint='fut_basic', mode='single', cap=10000,
            params=dict(exchange=EXCHANGES[root.split('.')[1]], fut_type='1', fut_code=root.split('.')[0])))
        requests.append(interval_job('fut_mapping', '20260523', end, 2000, ts_code=root))
    for symbol in ['AL', 'CU', 'NI', 'ZN']:
        requests.append(interval_job('fut_wsr', '20260711', end, 1000, symbol=symbol))
    for date in calendar[calendar >= pd.Timestamp('2026-05-23')].strftime('%Y%m%d'):
        requests.append(dict(endpoint='top_list', mode='single', cap=10000,
                             params=dict(trade_date=date), date_field='trade_date'))
    for date in calendar[calendar >= pd.Timestamp('2026-07-17')].strftime('%Y%m%d'):
        for exchange in EXCHANGES.values():
            requests.append(dict(endpoint='fut_daily', mode='single', cap=2000,
                params=dict(trade_date=date, exchange=exchange), date_field='trade_date'))
        for exchange in ['SSE', 'SZSE']:
            requests.append(dict(endpoint='opt_daily', mode='single', cap=15000,
                params=dict(trade_date=date, exchange=exchange), date_field='trade_date'))
    for underlying, exchange in [('OP510050.SH', 'SSE'), ('OP510300.SH', 'SSE'), ('OP159919.SZ', 'SZSE')]:
        requests.append(dict(endpoint='opt_basic', mode='pages', page_limit=2000, max_pages=100,
            params=dict(exchange=exchange, opt_code=underlying, limit=2000, offset=0)))
    for number, request in enumerate(requests, 1):
        request.update(query_id=f'Q{number:04d}', attempt=1, parent=None)
    body = dict(schema='trend_selected_recent_source_plan.v1', status='planned_not_executed',
        requests=requests, fields=FIELDS, max_provider_calls=850, max_seconds=12000,
        max_storage_bytes=3221225472, already_incurred_preparation_data_calls=60,
        preparation_charges=dict(documentation_operations=44, read_only_accounting_profiles=8,
                                 read_only_financial_snapshot_and_curve_profile=8),
        calendar_ref=extension['new_input_ref'], extension_ref=extension_ref,
        prior_horizon_ref=ref(OUT / 'input-preparation/feature-source-horizons-v2/inventory.json'),
        docs_ref=ref(PREP / 'recent-source-docs-v3.json'),
        accounting_profile_ref=ref(PREP / 'accounting-source-profile-v1/profile.json'),
        accounting_snapshot_ref=ref(PREP / 'accounting-source-snapshot-v1/snapshot.json'),
        code_ref=ref(__file__), roots=ROOTS,
        dependent_holding_rule='After each uncapped mapped-root result, group the returned monthly contract dates into intervals and request symbol=monthly contract without exchange suffix, with its original exchange. Split capped intervals; join only the exact root/date/mapped-contract projection later.',
        pagination='Offsets advance by actual rows returned. Even a short nonempty page requires another request. Only an empty continuation after progressing nonrepeated pages establishes pagination termination. Preserve raw duplicates; repeated pages or no new rows remain unresolved.',
        caps='Keep every capped parent response and split ranges into disjoint halves. A capped single date or single nonrange request remains explicitly unresolved.',
        errors='Retain failed receipts and allow one retry. A documented provider permission denial suppresses further requests to that endpoint without claiming coverage. Never count an error as an empty observation.',
        boundaries=['Research copies only; no production database/cache writes.',
            'Current revisions do not establish historical first-release availability.',
            'All original formulas must reproduce their frozen overlap before extension; no candidate return in this acquisition.',
            'The source plan covers known recent gaps. Original northbound semantic breaks, other unverified clocks and dated option terms remain separate failures.',
            'All original definitions and budgets remain on the same lane; no new mechanism or selection.'],
        candidate_returns_computed=0, provider_calls=0)
    write_json(path, body)
    print(json.dumps(dict(initial_requests=len(requests), endpoints=len(FIELDS),
        max_provider_calls=850, preparation_calls=60, requests_ref=ref(path))), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    plan(Path(args.out))

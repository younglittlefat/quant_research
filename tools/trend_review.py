"""Explain completed trend accounts without changing selection or evaluation."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from quant_research.core.evaluation import paired_metrics

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/trend-continuous-v1'


def ref(path):
    return {'path': str(Path(path).resolve()), 'sha256': file_hash(path)}


def attribute(tables):
    nav = tables['daily_account'].set_index('trade_date').reported_nav
    positions, fills, actions = [tables[k] for k in ['positions','fills','corporate_actions']]
    symbols = sorted(set(positions.ts_code) | set(fills.ts_code))
    def matrix(frame, value):
        if not len(frame): return pd.DataFrame(0., index=nav.index, columns=symbols)
        return frame.groupby(['trade_date','ts_code'])[value].sum().unstack().reindex(index=nav.index, columns=symbols).fillna(0.)
    values = matrix(positions, 'market_value')
    pnl = values.diff().fillna(values.iloc[0])-matrix(fills,'fill_notional')-matrix(fills,'cost')
    pnl += matrix(actions[actions.kind.eq('dividend_ex')], 'receivable_delta')
    initial_cash=float(tables['execution_contract'].iloc[0].initial_cash)
    changes = nav.diff(); changes.iloc[0] = nav.iloc[0]-initial_cash
    np.testing.assert_allclose(pnl.sum(axis=1), changes, rtol=0, atol=1e-6)
    return {'pnl_cny': {k: float(v) for k,v in pnl.sum().items()},
        'fees_cny': {k: float(v) for k,v in matrix(fills,'cost').sum().items()},
        'average_nav_weight': {k: float(v) for k,v in values.div(nav,axis=0).mean().items()},
        'max_nav_weight': {k: float(v) for k,v in values.div(nav,axis=0).max().items()},
        'total_pnl_cny': float(pnl.to_numpy().sum()),
        'max_daily_nav_attribution_error': float(abs(pnl.sum(axis=1)-changes).max())}, pnl


def main(trial_id):
    ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
    state = ledger.status()['state']; trial = state['trials'][trial_id]
    assert trial['status'] == 'completed' and trial.get('evaluation_ref'), 'Need a complete fixed evaluation'
    result_path = verify_ref(trial['evaluation_ref'], ROOT)
    root = result_path.parent
    result = read_json(result_path); references = read_json(root/'accounts.json')['accounts']
    store = RunStore(root)
    accounts = {role: store.load_account(r['account_id'],r['identity'],required=True)[0] for role,r in references.items()}
    attribution, pnl = attribute(accounts['candidate:normal'])
    nav = accounts['candidate:normal']['daily_account'].set_index('trade_date').reported_nav
    daily = {role: tables['daily_equity'].set_index('trade_date').daily_return for role,tables in accounts.items()}
    years = sorted(set(pd.to_datetime(nav.index).year))
    regimes = []
    for year in years:
        mask = pd.to_datetime(nav.index).year == year
        row = {'year': int(year), 'sessions': int(mask.sum()),
            'deployed_comparison': paired_metrics(daily['candidate:normal'][mask],daily['deployed:normal'][mask]),
            'no_trend_comparison': paired_metrics(daily['candidate:normal'][mask],daily['control:no_trend:normal'][mask])
                if 'control:no_trend:normal' in daily else None,
            'pnl_by_asset_cny': {k:float(v) for k,v in pnl[mask].sum().items()}}
        regimes.append(row)
    windows = []
    for i in range(0,len(nav)-125,20):
        section = slice(i,i+126)
        metric = paired_metrics(daily['candidate:normal'].iloc[section],daily['deployed:normal'].iloc[section])
        windows.append({'start': str(nav.index[i]), 'end': str(nav.index[i+125]), **metric})
    worst = sorted(windows,key=lambda r:r['candidate']['annual_return'])[:5]
    failed_numeric = {k:v for k,v in result['checks'].items() if not v and not k.startswith('qualification:')}
    review = {'trial_id': trial_id, 'fixed_status': result['status'], 'evaluation_ref': trial['evaluation_ref'],
        'numeric_failures': failed_numeric, 'qualification': result['qualification'],
        'asset_attribution': attribution, 'calendar_year_attribution': regimes,
        'worst_126_session_windows': worst,
        'boundary': 'Descriptive reuse of the same whole-start account; calendar years and rolling slices are not independently restarted cohorts or new OOS.'}
    folder = OUT/'reviews'/trial_id
    folder.mkdir(parents=True,exist_ok=True)
    write_json(folder/'review.json', review)
    pnl.to_csv(folder/'asset-daily-pnl.csv',encoding='utf-8')
    display = {}
    for role in ['deployed','control:no_trend','control:cash']:
        if role in result['comparisons']:
            display[role] = result['comparisons'][role]
    write_json(folder/'comparisons.json',display)
    bundle = CentralStore().freeze_tree(folder)
    print('TRIAL',trial_id,'STATUS',result['status'],flush=True)
    for role, variants in display.items():
        for variant, value in variants.items():
            print(role,variant,value,flush=True)
    print('QUALIFICATION',result['qualification'],flush=True)
    print('ATTRIBUTION',attribution,flush=True)
    print('YEARS',[(r['year'],r['deployed_comparison']['candidate']['annual_return'],
        r['deployed_comparison']['annual_return_gap'],r['no_trend_comparison']['annual_return_gap'] if r['no_trend_comparison'] else None) for r in regimes],flush=True)
    print('REVIEW_BUNDLE',bundle['sha256'],flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('trial_id');args=parser.parse_args();main(args.trial_id)

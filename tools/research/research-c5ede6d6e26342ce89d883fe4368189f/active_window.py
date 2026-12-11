"""Read existing FIRE68 account books for within-cohort active-rule slices."""
from pathlib import Path
import argparse
import pandas as pd
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.core.evaluation import metrics, paired_metrics
from study import OUT

STARTS = {'FIRE68-01': '2022-07-07', 'FIRE68-03': '2022-07-07', 'FIRE68-05': '2022-09-30'}

def main(item):
    start = STARTS[item]
    result = read_json(OUT/'campaign/bank_fire_cashflow/items'/item/'result.json')
    cache = RunStore(OUT/'campaign/_accounts')
    refs = {**result['accounts'], **result['base_accounts']}
    roles = ['candidate', 'control', 'parent', 'extra', 'base:candidate']
    data = {}
    for role in roles:
        ref = refs[role]
        tables, manifest = cache.load_account(ref['account_id'], ref['identity'], required=True)
        d = tables['daily_equity'].set_index('trade_date').sort_index()
        s = d.loc[d.index >= pd.Timestamp(start), 'daily_return']
        assert len(s) > 0 and s.index[0] == pd.Timestamp(start)
        p = tables['positions']
        p = p.loc[p.trade_date >= pd.Timestamp(start)]
        contribution = p.groupby('ts_code').pnl_contribution_cny.sum().sort_values()
        before = d.loc[d.index < pd.Timestamp(start), 'total_wealth_cny'].iloc[-1]
        delta = d.total_wealth_cny.iloc[-1] - before
        assert abs(float(contribution.sum())-float(delta)) < .10
        data[role] = {
            'account_id': ref['account_id'],
            'metrics_from_existing_daily_return': metrics(s),
            'existing_wealth_delta_cny': float(delta),
            'stocks_pnl_cny': float(contribution.drop(index=['511010.SH','511260.SH','518880.SH'],errors='ignore').sum()),
            'government_pnl_cny': float(contribution.reindex(['511010.SH','511260.SH']).fillna(0).sum()),
            'top5': contribution.tail(5).sort_values(ascending=False).to_dict(),
            'bottom5': contribution.head(5).to_dict(),
        }
        data[role]['daily_return_series'] = s
    candidate = data['candidate']['daily_return_series']
    pairs = {ctrl: paired_metrics(candidate, data[ctrl]['daily_return_series']) for ctrl in roles[1:]}
    for role in roles: del data[role]['daily_return_series']
    out = {'item_id':item,'window_start':start,'window_end':'2025-12-31','sessions':len(candidate),
           'method':'Existing original cohort accounts and daily_return slices; annualized slice metrics reset return index for calculation only, no new cash-funded account, independent cohort or OOS claim.',
           'roles':data,'comparisons':pairs}
    path = OUT/'analysis'/item/'active-window.json'
    write_json(path,out)
    print(path)

if __name__ == '__main__':
    parser = argparse.ArgumentParser();parser.add_argument('item',choices=STARTS);args=parser.parse_args();main(args.item)

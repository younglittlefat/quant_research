"""Keep formation states, target activity, and native holdings as separate units."""
from pathlib import Path
import json
import sys
import pandas as pd

from quant_research.adapters.storage import read_json, write_json, RunStore
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-988dee38fadc4c3ea13ef931ea2c4c11'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
definition = read_json(ART / 'active-designs.json')['definitions'][int(sys.argv[1]) - 1]
folder = ART / 'candidates' / definition['item_id']
out = folder / 'evaluation'
review = read_json(out / 'development-review.json')
result = read_json(out / 'result.json')
accounts = read_json(out / 'accounts.json')
probe = read_json(folder / 'target-probe.json')
receipt = pd.read_parquet(folder / 'target-receipt-information.parquet')
receipt = receipt.loc[receipt.risk_ready].copy()
raw = {
    'sessions': int(len(receipt)),
    'selected': {str(k): int(v) for k, v in receipt.selected.value_counts().items()},
    'positive_target_days': probe['roles']['information']['required_targets'],
    'target_events': probe['target_activity'],
}
for column in ('bond_core','risk_sleeve','gold_overlay','sector_gross','shrinkage','alpha','beta','sample_out_error20','futures20','producer_share','red_cash_yield','cn_cash_yield','red_downside','cn_downside','red_share','mid_share','risk_scale','target_gross','risk_utility_proxy','nominal_update_cost','opportunity_proxy','rc_squared_residual','bound_hits','market_negative_days','log_total63','log_max63','log_without_max63'):
    if column in receipt:
        x = receipt[column].astype(float)
        raw[column] = {'min': float(x.min()), 'mean': float(x.mean()), 'max': float(x.max())}
required = read_json(folder / 'registered-plan.json')['required_instruments']
store = RunStore(out / 'run')
native = {}
signal_start = pd.Timestamp(probe['signal_start'])
for scenario in ('normal', 'cost', 'delay'):
    for role in required:
        key = role + ':' + scenario
        tables, _ = store.load_account(accounts[key]['account_id'], required=True)
        pos = tables.get('holding_ledger', tables.get('positions'))
        if pos is None:
            raise AssertionError(key + ' missing positions')
        value_col = next(c for c in ('market_value', 'market_value_cny') if c in pos.columns)
        p = pos.copy()
        p['trade_date'] = pd.to_datetime(p['trade_date'])
        start = pd.Timestamp(review['account_summary']['roles'][key]['periods']['new_rule']['start'])
        p = p.loc[(p.trade_date >= start) & p[value_col].gt(1e-8)]
        orders = tables['order_ledger'].copy()
        orders['signal_date'] = pd.to_datetime(orders['signal_date'])
        buys = orders.loc[(orders.signal_date >= signal_start) & orders.filled_shares.gt(0)]
        baskets = p.groupby('trade_date')['ts_code'].apply(lambda s: '|'.join(sorted(s.tolist())))
        dominant = p.groupby('trade_date')[[value_col, 'ts_code']].apply(
            lambda x: x.loc[x[value_col].idxmax(), 'ts_code'])
        required_rows = {}
        for code in required[role]:
            sub = p.loc[p.ts_code.eq(code)]
            code_buys = buys.loc[buys.ts_code.eq(code)]
            required_rows[code] = {
                'new_signal_buy_orders': int(len(code_buys)),
                'positive_holding_days': int(sub.trade_date.nunique()),
                'first_buy_signal_date': (str(code_buys.signal_date.min().date()) if len(code_buys) else None),
                'first_positive_holding_date': (str(sub.trade_date.min().date()) if len(sub) else None),
            }
        mechanism_dominant = None
        if definition['kind'] in ('sector_diagonal_shrinkage','metals_relative_pricing','realized_distribution_risk','style_estimated_continuation','style_fixed_reference','sector_cost_acceptance','style_error_cost','commodity_rc_balance','sector_stress_loss','trend_single_jump'):
            subset = p.loc[p.ts_code.isin(required[role])]
            if definition['kind'] in ('sector_diagonal_shrinkage','sector_cost_acceptance','sector_stress_loss'):subset=subset.loc[subset.ts_code.ne('511260.SH')]
            rank = subset.groupby('trade_date')[[value_col, 'ts_code']].apply(
                lambda x: x.loc[x[value_col].idxmax(), 'ts_code'])
            mechanism_dominant = {
                'positive_dates': int(len(rank)),
                'switches_between_positive_dates': int(max(0, rank.ne(rank.shift()).sum() - 1)),
                'dominant_days': {str(k): int(v) for k, v in rank.value_counts().items()},
            }
        native[key] = {
            'required': required_rows,
            'positive_holding_dates': int(p.trade_date.nunique()),
            'dominant_holding_changes': int(max(0, dominant.ne(dominant.shift()).sum() - 1)),
            'holding_basket_changes': int(max(0, baskets.ne(baskets.shift()).sum() - 1)),
            'dominant_days': {str(k): int(v) for k, v in dominant.value_counts().items()},
            'mechanism_dominant': mechanism_dominant,
            'participation': result['required_sleeve_participation'].get(key),
        }
import ast,numpy as np
role_states={}
for role in required:
 rr=pd.read_parquet(folder/('target-receipt-'+role+'.parquet'));valid=rr.loc[rr.risk_ready]
 states={'ready_days':len(valid),'fallback_days':int(rr.base_fallback.sum()),'selected':{str(k):int(v) for k,v in valid.selected.value_counts().items()}}
 if 'updated' in valid:
  states['internal_update_days_including_initialization']=int(valid.updated.fillna(False).sum());states['initialization_days']=int(valid.selected.eq('initialize').sum());states['later_acceptance_days']=int((valid.updated.fillna(False) & ~valid.selected.eq('initialize')).sum())
 if 'internal_weights' in valid:
  vv=np.array([list(ast.literal_eval(x).values()) for x in valid.internal_weights]);states['internal_proportion_day_l1_mean']=float(np.abs(np.diff(vv,axis=0)).sum(axis=1).mean());states['internal_proportion_day_l1_max']=float(np.abs(np.diff(vv,axis=0)).sum(axis=1).max())
 if 'rc_squared_residual' in valid:states.update(rc_residual_mean=float(valid.rc_squared_residual.mean()),rc_residual_max=float(valid.rc_squared_residual.max()),boundary_days=int(valid.bound_hits.gt(0).sum()),boundary_day_share=float(valid.bound_hits.gt(0).mean()))
 if definition['kind']=='style_error_cost' and role=='information':
  states['initialization_days']=int(valid.base_gross.gt(1e-12).any());states['updated_flag_true_days']=states.pop('internal_update_days_including_initialization');states['count_note']='首有效日各半初始化不置updated=True，36等后续接受单独计数'
 role_states[role]=states
raw['role_states']=role_states
path = REPORT / 'candidates'  / definition['item_id'] / 'mechanism-audit.json'
write_json(path, {
    'raw_formation': raw,
    'native_scenarios': native,
    'target_probe_ref': session.reference(folder / 'target-probe.json'),
    'account_ref': session.reference(out / 'accounts.json'),
    'note': 'Formation days, target events, fills, holding dates, active return days and power have separate denominators.'
})
print(json.dumps({'item': definition['item_id'], 'selected': raw['selected'],
                  'required_native': {k: v['required'] for k, v in native.items()},
                  'mechanism_dominant': {k: v['mechanism_dominant'] for k, v in native.items()
                                         if v['mechanism_dominant'] is not None}}, ensure_ascii=False))

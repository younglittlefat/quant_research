"""Audit raw decisions, capped target events and native holdings separately."""
from pathlib import Path
import sys
import json
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, RunStore
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-030dcc16d5c24af19113c098cff714ab'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
definition = read_json(ART / 'active-designs.json')['definitions'][int(sys.argv[1]) - 1]
folder = ART / 'candidates' / definition['item_id']
out = folder / 'evaluation'
accounts = read_json(out / 'accounts.json')
result = read_json(out / 'result.json')
review = read_json(out / 'development-review.json')
receipt = pd.read_parquet(out / 'receipt-information.parquet')
receipt = receipt.loc[receipt.risk_ready].copy()
raw = {'sessions': int(len(receipt)),
       'branch_difference_days': int(receipt.information_raw.ne(receipt.matched_raw).sum()),
       'selected': {str(k): int(v) for k, v in receipt.selected.value_counts().items()},
       'parent': {str(k): int(v) for k, v in receipt.parent.value_counts().items()}}
for column in ('dispersed', 'both_downside_rising', 'size_stressed', 'divergent'):
    if column in receipt:
        raw[column + '_days'] = int(receipt[column].astype(bool).sum())
for column in ('positive_sector_count', 'cn_rms20', 'div_rms20',
               'cn_rms_prior43', 'div_rms_prior43', 'parent_ratio',
               'mid_return20', 'cn_return20', 'cn_range20', 'alt_range20',
               'hk_return20', 'information_gross', 'matched_gross'):
    if column in receipt:
        x = receipt[column].astype(float)
        raw[column] = {'min': float(x.min()), 'mean': float(x.mean()), 'max': float(x.max())}
native = {}
store = RunStore(out / 'run')
formation_start = receipt['formation_date'].min()
sector_codes = {'512480.SH', '512880.SH', '512800.SH', '512660.SH', '159928.SZ', '512170.SH'}
for scenario in ('normal', 'cost', 'delay'):
    for role in ('information', 'matched'):
        key = role + ':' + scenario
        account = accounts[key]
        tables, _ = store.load_account(account['account_id'], required=True)
        start = review['account_summary']['roles'][key]['periods']['new_rule']['start']
        pos = tables.get('holding_ledger', tables.get('positions'))
        if pos is None:
            raise AssertionError(f'{key} has no native positions')
        value = next(c for c in ('market_value', 'market_value_cny') if c in pos.columns)
        x = pos.copy()
        x['trade_date'] = pd.to_datetime(x['trade_date'])
        x = x.loc[(x.trade_date >= pd.Timestamp(start)) & x[value].gt(1e-8)]
        groups = x.groupby('trade_date')
        dominant = groups[['ts_code', value]].apply(lambda frame: frame.loc[frame[value].idxmax(), 'ts_code'])
        baskets = groups['ts_code'].apply(lambda codes: '|'.join(sorted(codes.tolist())))
        sector_pos = x.loc[x.ts_code.isin(sector_codes)]
        sector_baskets = sector_pos.groupby('trade_date')['ts_code'].apply(
            lambda codes: '|'.join(sorted(codes.tolist())))
        orders = tables['order_ledger'].copy()
        orders['signal_date'] = pd.to_datetime(orders['signal_date'])
        sector_buys = orders.loc[(orders.signal_date >= formation_start) &
                                 orders.ts_code.isin(sector_codes) &
                                 orders.filled_shares.gt(0)]
        native[key] = {
            'native_table': 'holding_ledger' if 'holding_ledger' in tables else 'positions',
            'new_rule_start': start, 'positive_holding_dates': len(dominant),
            'dominant_holding_changes': int(max(0, dominant.ne(dominant.shift()).sum() - 1)),
            'holding_basket_changes': int(max(0, baskets.ne(baskets.shift()).sum() - 1)),
            'dominant_days': {str(k): int(v) for k, v in dominant.value_counts().items()},
            'sector_group': {
                'signal_start': str(formation_start.date()),
                'new_buy_orders': int(len(sector_buys)),
                'new_buy_codes': {str(k): int(v) for k, v in sector_buys.ts_code.value_counts().items()},
                'positive_holding_days': int(sector_pos.trade_date.nunique()),
                'holding_codes': {str(k): int(v) for k, v in sector_pos.ts_code.value_counts().items()},
                'sector_basket_changes': int(max(0, sector_baskets.ne(sector_baskets.shift()).sum() - 1)),
            },
            'participation': result['required_sleeve_participation'][key],
        }
rows = {role: native[role + ':normal'] for role in ('information', 'matched')}
probe = read_json(folder / 'target-probe.json')
path = REPORT / 'candidates' / definition['item_id'] / 'mechanism-audit.json'
write_json(path, {
    'raw_formation': raw, 'native_normal': rows, 'native_scenarios': native,
    'final_target': {'maximum_candidate_control_weight_gap': probe['maximum_candidate_control_gap'],
                     'target_activity': probe['target_activity'],
                     'mean_target_gross': {role: probe['roles'][role]['mean_target_gross']
                                           for role in ('information', 'matched')}},
    'source_refs': [session.reference(out / 'receipt-information.parquet'),
                    session.reference(out / 'accounts.json'), session.reference(folder / 'target-probe.json')],
    'note': 'Raw state days, covariance-capped target events and native fills are different units; neither state frequency nor basket switches are independent power.'})
print(json.dumps({'item': definition['item_id'], 'raw': raw,
                  'native': {k: {n: v for n, v in row.items() if n != 'participation'} for k, row in native.items()},
                  'target_events': probe['target_activity']}, ensure_ascii=False))
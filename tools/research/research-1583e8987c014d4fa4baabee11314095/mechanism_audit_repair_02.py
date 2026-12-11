"""Audit raw decisions, capped target events and native holdings separately."""
from pathlib import Path
import sys
import json
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, RunStore
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-1583e8987c014d4fa4baabee11314095'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
definition = read_json(ART / 'active-designs.json')['definitions'][1]
definition['item_id'] = 'AER235-02-R2'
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
for column in ('range_shock', 'switch', 'concentration', 'low_open',
               'intraday_recovery', 'full_day_positive'):
    if column in receipt:
        raw[column + '_days'] = int(receipt[column].astype(bool).sum())
for column in ('today_range', 'prior_range_median', 'cn_median_range20',
               'twin_median_range20', 'sector_mean_corr20', 'sector_mean_corr63',
               'raw_gap', 'raw_intraday', 'bond5_drawdown63', 'bond10_drawdown63', 'cost_hurdle'):
    if column in receipt:
        x = receipt[column].astype(float)
        raw[column] = {'min': float(x.min()), 'mean': float(x.mean()), 'max': float(x.max())}
rows = {}
store = RunStore(out / 'run')
for role in ('information', 'matched'):
    account = accounts[role + ':normal']
    tables, _ = store.load_account(account['account_id'], required=True)
    start = review['account_summary']['roles'][role + ':normal']['periods']['new_rule']['start']
    pos = tables.get('holding_ledger', tables.get('positions'))
    if pos is None:
        rows[role] = {'table_schemas': {k: list(v.columns) for k, v in tables.items()}}
        continue
    value = next(c for c in ('market_value', 'market_value_cny') if c in pos.columns)
    x = pos.copy()
    x['trade_date'] = pd.to_datetime(x['trade_date'])
    x = x.loc[(x.trade_date >= pd.Timestamp(start)) & x[value].gt(1e-8)]
    groups = x.groupby('trade_date')
    dominant = groups[['ts_code', value]].apply(lambda frame: frame.loc[frame[value].idxmax(), 'ts_code'])
    baskets = groups['ts_code'].apply(lambda codes: '|'.join(sorted(codes.tolist())))
    rows[role] = {'native_table': 'holding_ledger' if 'holding_ledger' in tables else 'positions',
                  'new_rule_start': start, 'positive_holding_dates': len(dominant),
                  'dominant_holding_changes': int(max(0, dominant.ne(dominant.shift()).sum() - 1)),
                  'holding_basket_changes': int(max(0, baskets.ne(baskets.shift()).sum() - 1)),
                  'dominant_days': {str(k): int(v) for k, v in dominant.value_counts().items()},
                  'participation': result['required_sleeve_participation'][role + ':normal']}
probe = read_json(ART / 'candidates/AER235-02/target-probe.json')
path = REPORT / 'candidates' / definition['item_id'] / 'mechanism-audit.json'
write_json(path, {
    'raw_formation': raw, 'native_normal': rows,
    'final_target': {'maximum_candidate_control_weight_gap': probe['maximum_candidate_control_gap'],
                     'target_activity': probe['target_activity'],
                     'mean_target_gross': {role: probe['roles'][role]['mean_target_gross']
                                           for role in ('information', 'matched')}},
    'source_refs': [session.reference(out / 'receipt-information.parquet'),
                    session.reference(out / 'accounts.json'), session.reference(ART / 'candidates/AER235-02/target-probe.json')],
    'note': 'Raw state days, covariance-capped target events and native fills are different units; neither state frequency nor basket switches are independent power.'})
print(json.dumps({'item': definition['item_id'], 'raw': raw,
                  'native': {k: {n: v for n, v in row.items() if n != 'participation'} for k, row in rows.items()},
                  'target_events': probe['target_activity']}, ensure_ascii=False))
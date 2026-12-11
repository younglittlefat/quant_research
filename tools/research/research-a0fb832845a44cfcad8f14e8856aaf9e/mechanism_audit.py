"""Keep formation states, target activity, and native holdings as separate units."""
from pathlib import Path
import json
import sys
import pandas as pd

from quant_research.adapters.storage import read_json, write_json, RunStore
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-a0fb832845a44cfcad8f14e8856aaf9e'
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
for column in ('cn_expansion', 'alt_expansion', 'cn_range', 'alt_range', 'cn_weight',
               'cn_downside_rms', 'gold_downside_rms', 'cn_share', 'sleeve',
               'cn20', 'mid20', 'core', 'gold_from_duration', 'sector_gross',
               'risk_scale', 'target_gross'):
    if column in receipt:
        x = receipt[column]
        if x.dtype == bool:
            raw[column + '_days'] = int(x.sum())
        else:
            x = x.astype(float)
            raw[column] = {'min': float(x.min()), 'mean': float(x.mean()), 'max': float(x.max())}
required = read_json(folder / 'registered-plan.json')['required_instruments']
store = RunStore(out / 'run')
native = {}
signal_start = pd.Timestamp(probe['signal_start'])
sector_codes = {'512480.SH', '512880.SH', '512800.SH',
                '512660.SH', '159928.SZ', '512170.SH'}
for scenario in ('normal', 'cost', 'delay'):
    for role in ('information', 'matched'):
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
        sector_pos = p.loc[p.ts_code.isin(sector_codes)]
        sector_baskets = sector_pos.groupby('trade_date')['ts_code'].apply(
            lambda s: '|'.join(sorted(s.tolist())))
        sector_buys = buys.loc[buys.ts_code.isin(sector_codes)]
        native[key] = {
            'required': required_rows,
            'positive_holding_dates': int(p.trade_date.nunique()),
            'dominant_holding_changes': int(max(0, dominant.ne(dominant.shift()).sum() - 1)),
            'holding_basket_changes': int(max(0, baskets.ne(baskets.shift()).sum() - 1)),
            'dominant_days': {str(k): int(v) for k, v in dominant.value_counts().items()},
            'sector_group': {
                'new_buy_orders': int(len(sector_buys)),
                'positive_holding_days': int(sector_pos.trade_date.nunique()),
                'basket_changes': int(max(0, sector_baskets.ne(sector_baskets.shift()).sum() - 1)),
                'codes_held': {str(k): int(v) for k, v in sector_pos.ts_code.value_counts().items()},
            },
            'participation': result['required_sleeve_participation'].get(key),
        }
path = REPORT / 'candidates' / definition['item_id'] / 'mechanism-audit.json'
write_json(path, {
    'raw_formation': raw,
    'native_scenarios': native,
    'target_probe_ref': session.reference(folder / 'target-probe.json'),
    'account_ref': session.reference(out / 'accounts.json'),
    'note': 'Formation days, target events, fills, holding dates, active return days and power have separate denominators.'
})
print(json.dumps({'item': definition['item_id'], 'raw': raw,
                  'required_native': {k: v['required'] for k, v in native.items()}}, ensure_ascii=False))
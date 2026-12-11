"""Source-only FIRE51 availability probe; never inspects account returns."""
from pathlib import Path
import json
import pandas as pd
import numpy as np
from quant_research.adapters.storage import write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes.stocks import annual_source
from quant_research.lanes import stocks

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-7144178bc9e640c881c0cd5beac48f7d'
OUT = ROOT / 'artifacts/research-sessions' / RUN
a = FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'), initial_cash=1e6))
f = a.feature_frame()
days = sorted(f.loc[f.formation_date.between(a.start, a.end), 'formation_date'].unique())[::12]
ff = f[f.formation_date.isin(days)]
age = (ff.formation_date - ff.end_date).dt.days
valid = age.between(0, 550) & ff.available_at.le(ff.formation_date)
events = a.market.actions
cash = a.context.snapshot('stocks').table('cashflow')
income = a.context.snapshot('stocks').table('income_detail')
balance = a.context.snapshot('stocks').table('balance_detail')
snapshot = a.context.snapshot('stocks')
prior_cash = annual_source(snapshot, 'cashflow', ['n_cashflow_act', 'c_pay_acq_const_fiolta'])
prior_indicator = annual_source(snapshot, 'indicator', ['debt_to_assets'])
for t in (prior_cash, prior_indicator):
    t['end_date'] = pd.to_datetime(t.end_date) + pd.DateOffset(years=1)
pc = ff[['formation_date', 'ts_code', 'end_date', 'available_at']].merge(
    prior_cash, on=['ts_code', 'end_date'], how='left', validate='many_to_one')
pi = ff[['formation_date', 'ts_code', 'end_date', 'available_at']].merge(
    prior_indicator, on=['ts_code', 'end_date'], how='left', validate='many_to_one')
pay_rows = []
for day in days:
    start = pd.Timestamp(day) - pd.DateOffset(years=3)
    aa = [e for e in events if e.get('cash_per_share', 0) > 0 and start <= pd.Timestamp(e['pay_date']) < pd.Timestamp(day)]
    distinct = {}
    for e in aa:
        key = (e['ts_code'], pd.Timestamp(e['pay_date']).quarter)
        distinct[key] = 1
    pay_rows.append({'formation_date': str(pd.Timestamp(day).date()), 'past_paid_events': len(aa),
                     'codes_with_paid_events': len(set(e['ts_code'] for e in aa)),
                     'codes_with_multiple_quarters': len(set(k[0] for k in distinct if sum(c == k[0] for c, q in distinct) > 1))})
f['recurring_margin_probe'] = (pd.concat([f.operate_profit, f.profit_dedt], axis=1).min(axis=1, skipna=False) /
                               f.revenue.combine_first(f.total_revenue).where(lambda x: x.gt(0))).where(
                                   (f.formation_date-f.end_date).dt.days.between(0,550) & f.available_at.le(f.formation_date))
t, _ = stocks.targets(f, a.lane, 'recurring_margin_probe', direction=1, end=a.end)
grid = snapshot.table('formation_features')
grid['formation_date'] = pd.to_datetime(grid.formation_date)
prices = grid.pivot(index='formation_date', columns='ts_code', values='adjusted_close').sort_index()
history_probe = []
for day, g in t[~t.ts_code.isin(['511010.SH','511260.SH'])].groupby('formation_date'):
    h = prices.loc[:day, list(g.ts_code)].tail(25)
    returns = h.pct_change(fill_method=None).iloc[1:]
    history_probe.append({'formation_date': str(day.date()), 'grid_closes': len(h),
                          'stock_count': len(g), 'complete_stock_histories': int(returns.notna().all(axis=0).sum()),
                          'all_observations_valid': bool(len(h)==25 and h.notna().all().all() and np.isfinite(returns.to_numpy()).all())})
result = {
    'formation_dates': [str(pd.Timestamp(x).date()) for x in days],
    'formation_rows': len(ff), 'valid_annual': int(valid.sum()),
    'invalid_annual': int((~valid).sum()),
    'future_validity_errors': int(ff.available_at.gt(ff.formation_date).sum()),
    'fields': {c: {'valid_nonmissing': int((ff[c].notna() & valid).sum()),
                   'min': float(ff[c].min()), 'max': float(ff[c].max())}
               for c in ['industry', 'payout', 'vol120', 'beta120', 'adv20',
                         'n_cashflow_act', 'c_pay_acq_const_fiolta',
                         'operate_profit', 'profit_dedt', 'total_assets',
                         'debt_to_assets', 'circ_mv'] if c != 'industry'},
    'industry_nonmissing': int(ff.industry.notna().sum()),
    'actions_count': len(events), 'actions_sample': events[:3],
    'positive_cash_payment_date_range': [str(min(pd.Timestamp(e['pay_date']) for e in events if e['cash_per_share']>0).date()),
                                         str(max(pd.Timestamp(e['pay_date']) for e in events if e['cash_per_share']>0).date())],
    'cashflow_columns': list(cash.columns), 'cashflow_years': cash.end_date.astype(str).str[:4].value_counts().sort_index().to_dict(),
    'income_columns': list(income.columns), 'balance_columns': list(balance.columns),
    'native_sources': a.sources, 'returns_observed': False,
    'prior_cash_valid_rows': int((pc.cashflow_visible.le(pc.formation_date) & pc.n_cashflow_act.notna() & valid.to_numpy()).sum()),
    'prior_indicator_valid_rows': int((pi.indicator_visible.le(pi.formation_date) & pi.debt_to_assets.notna() & valid.to_numpy()).sum()),
    'past_paid_probe': pay_rows,
    'adjusted_close_24_five_session_probe': history_probe,
}
write_json(OUT / 'source-probe.json', result)
print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


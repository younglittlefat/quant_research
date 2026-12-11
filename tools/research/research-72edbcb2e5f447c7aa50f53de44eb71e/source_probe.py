"""FIRE54 input inventory before defining candidate returns."""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'artifacts/research-sessions/research-72edbcb2e5f447c7aa50f53de44eb71e'
SNAP = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
a = FIRERound6(Context(SNAP, initial_cash=1e6))
f = a.feature_frame()
days = sorted(f.loc[f.formation_date.between(a.start, a.end), 'formation_date'].unique())[::12]
ff = f[f.formation_date.isin(days)]
snap = a.context.snapshot('stocks')
actions = pd.DataFrame(a.market.actions)
actions.pay_date = pd.to_datetime(actions.pay_date)
payment_coverage = []
for day in days:
    names = set(ff.loc[ff.formation_date.eq(day), 'ts_code'])
    recent = set(actions.loc[actions.cash_per_share.gt(0)&actions.pay_date.ge(day-pd.Timedelta(days=365))&actions.pay_date.lt(day),'ts_code']) & names
    earlier = set(actions.loc[actions.cash_per_share.gt(0)&actions.pay_date.ge(day-pd.Timedelta(days=730))&actions.pay_date.lt(day-pd.Timedelta(days=365)),'ts_code']) & names
    three_year = set(actions.loc[actions.cash_per_share.gt(0)&actions.pay_date.ge(day-pd.DateOffset(years=3))&actions.pay_date.lt(day),'ts_code']) & names
    payment_coverage.append({'date':str(pd.Timestamp(day).date()),'recent_365':len(recent),'prior_365':len(earlier),'both_365':len(recent&earlier),'three_year':len(three_year)})
inventory = {
    'returns_observed': False,
    'sources': a.sources,
    'cohort': {'start': str(a.start), 'end': str(a.end), 'formation_dates': [str(pd.Timestamp(d).date()) for d in days], 'formation_rows': len(ff)},
    'feature_columns': list(f.columns),
    'tables': {n: list(snap.table(n).columns) for n in ['cashflow','income_detail','balance_detail','indicator','formation_features']},
    'actions': {'count': len(actions), 'columns': list(actions.columns), 'types': actions.dtypes.astype(str).to_dict(),
                'positive_cash': int(actions.cash_per_share.gt(0).sum()),
                'share_ratio_nonzero': int(actions.share_ratio.fillna(0).ne(0).sum()) if 'share_ratio' in actions else None,
                'zero_cash_share_nonzero': int((actions.cash_per_share.fillna(0).eq(0)&actions.share_ratio.fillna(0).ne(0)).sum()) if 'share_ratio' in actions else None,
                'payment_min': str(pd.to_datetime(actions.pay_date).min().date()),
                'payment_max': str(pd.to_datetime(actions.pay_date).max().date()),
                'examples': actions.head(3).to_dict('records')},
    'payment_coverage': payment_coverage,
    'market': {'array_fields': list(a.market.arrays), 'calendar_start': str(a.market.calendar[0].date()),
               'calendar_end': str(a.market.calendar[-1].date()), 'bond_codes_present': {c: c in a.market.codes for c in ['511010.SH','511260.SH']},
               'bond_actions': actions[actions.ts_code.isin(['511010.SH','511260.SH'])][['ts_code','ex_date','cash_per_share','share_ratio']].to_dict('records')},
    'fields': {c: {'nonmissing': int(ff[c].notna().sum()), 'min': float(ff[c].min()), 'max':float(ff[c].max())}
               for c in ['n_cashflow_act','c_pay_acq_const_fiolta','profit_dedt','total_assets','revenue','circ_mv','vol120','beta120','adv20'] if c in ff},
}
OUT.mkdir(parents=True, exist_ok=True)
write_json(OUT/'source-probe.json', inventory)
print(json.dumps({k:v for k,v in inventory.items() if k not in ('feature_columns','tables','actions')},ensure_ascii=False,default=str,indent=2))
print(json.dumps({'actions':inventory['actions'],'tables':inventory['tables'],'market':inventory['market']},ensure_ascii=False,default=str,indent=2))


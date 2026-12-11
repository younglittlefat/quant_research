"""Source-only FIRE49 feasibility: no price returns or candidate accounts."""
from pathlib import Path
import json
import pandas as pd
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes.adapters import Context
from quant_research.adapters.storage import write_json

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-0d4f356739444377a9715bd929d3f4c9'
OUT = ROOT/'artifacts/research-sessions'/RUN
a = FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'), initial_cash=1e6))
f = a.feature_frame()
days = sorted(f.loc[f.formation_date.between(a.start,a.end),'formation_date'].unique())[::12]
f = f[f.formation_date.isin(days)].copy()
age = (f.formation_date-f.end_date).dt.days
valid = age.between(0,550) & f.available_at.le(f.formation_date)
fields = ['total_assets','accounts_receiv','inventories','acct_payable','accounts_pay','notes_payable','operate_profit','revenue','total_revenue','n_cashflow_act','n_income_attr_p','profit_dedt','c_pay_acq_const_fiolta','fix_assets','cip','debt_to_assets','payout','circ_mv','adv20','beta120','vol120']
result = {'rows':len(f),'dates':[str(pd.Timestamp(d).date()) for d in days], 'native_source':a.sources, 'annual_valid_rows':int(valid.sum()), 'annual_invalid_rows':int((~valid).sum()),'future':int(f.available_at.gt(f.formation_date).sum()),'fields':{c:{'nonmissing':int(f[c].notna().sum()),'valid_annual_nonmissing':int((f[c].notna()&valid).sum()),'min':float(f[c].min()),'max':float(f[c].max())} for c in fields},'returns_observed':False}
write_json(OUT/'source-probe.json',result)
print(json.dumps(result,ensure_ascii=False,indent=2))

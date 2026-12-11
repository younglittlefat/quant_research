from pathlib import Path
import json
import pandas as pd
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes.adapters import Context
from quant_research.adapters.storage import write_json,read_json
ROOT=Path(__file__).resolve().parents[3]; RUN='research-b57aa1af112048ba8b0798143f370c4f'; OUT=ROOT/'artifacts/research-sessions'/RUN
x=FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),initial_cash=1e6))
f=x.feature_frame(); days=sorted(f.loc[f.formation_date.between(x.start,x.end),'formation_date'].unique())[::12]; f=f[f.formation_date.isin(days)].copy()
fields=['total_assets','accounts_receiv','inventories','acct_payable','accounts_pay','operate_profit','revenue','total_revenue','n_cashflow_act','n_income_attr_p','vol120','beta120','turnover_rate','circ_mv','payout','adv20']
age=(f.formation_date-f.end_date).dt.days; valid=age.between(0,550)&f.available_at.le(f.formation_date)
p={'rows':len(f),'dates':[str(pd.Timestamp(d).date()) for d in days],'native_source':x.sources,'annual_valid_rows':int(valid.sum()),'annual_invalid_rows':int((~valid).sum()),'future':int(f.available_at.gt(f.formation_date).sum()),'fields':{c:{'nonmissing':int(f[c].notna().sum()),'valid_annual_nonmissing':int((f[c].notna()&valid).sum()),'min':float(f[c].min()),'max':float(f[c].max())} for c in fields},'returns_observed':False}
write_json(OUT/'source-probe.json',p)
print(json.dumps(p,ensure_ascii=False,indent=2))
for path in sorted(OUT.glob('history-*.json')):
    h=read_json(path); print('SEARCH',path.name,'docs',[(r['path'],r['sha256']) for r in h.get('documents',{}).get('matches',[])][:12]);print('continuous',str(h.get('continuous',{}).get('matches',[]))[:1800]);print('legacy',str(h.get('legacy',{}).get('matches',[]))[:1800])

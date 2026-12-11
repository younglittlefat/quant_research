"""Read-only compact human interpretation input from native review metrics."""
from pathlib import Path
import json,sys
from quant_research.adapters.storage import read_json
from study import REPORT,OUT
item=sys.argv[1]
m=read_json(REPORT/'candidates'/item/'metrics.json')
r=read_json(OUT/'campaign/bank_fire_cashflow/items'/item/'result.json')
roles={x['role']:{k:x[k] for k in ['annual_return','annual_volatility','max_drawdown','terminal_nav_cny','total_wealth_cny','cost_cny','trade_fee_cny','dividend_tax_cny','filled_orders','reserve_breaches','forced_sales']} for x in m['roles'] if x['role'] in ['candidate','control','parent','reverse','base:candidate','candidate_withdrawal']}
gaps={c:{s:round(v['annual_return_gap']*100,3) for s,v in vals.items()} for c,vals in m['comparisons'].items()}
print(json.dumps({'roles':roles,'gaps_pp':gaps,'exposures':m['exposures'],'cash':m['cash_bridges'][0],
 'attribution':m['attribution']['candidate'],'delta_control':m['contribution_differences']['control'],
 'delta_parent':m['contribution_differences']['parent'],'inference':r['inference'],'interventions':r['interventions'],
 'qualification':m['qualification'],'yearly_parent':[{k:x[k] for k in ['year','annual_return_gap']} for x in m['yearly']['parent']]},ensure_ascii=False,indent=2))
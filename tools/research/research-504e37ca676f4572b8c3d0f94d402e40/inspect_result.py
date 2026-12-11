"""Compact, read-only view of already saved review evidence."""
import argparse,json
from study import REPORT,OUT
from quant_research.adapters.storage import read_json
p=argparse.ArgumentParser();p.add_argument('item');args=p.parse_args()
m=read_json(REPORT/'candidates'/args.item/'metrics.json')
r=read_json(OUT/'campaign/bank_fire_cashflow/items'/args.item/'result.json')
print(json.dumps({
 'roles':[{k:x[k] for k in ['role','annual_return','annual_volatility','max_drawdown','cost_cny','terminal_nav_cny','forced_sales']} for x in m['roles'] if x['role'] in ['candidate','control','parent','reverse','candidate_withdrawal','candidate_cost','candidate_delay']],
 'gaps':{k:{s:{f:v[f] for f in ['annual_return_gap','volatility_increment','drawdown_increment']} for s,v in vv.items()} for k,vv in m['comparisons'].items()},
 'exposures':m['exposures'],'cash':m['cash_bridges'][0],
 'contribution':m['attribution']['candidate'],'difference':m['contribution_differences']['parent'],
 'yearly_parent':[{k:x[k] for k in ['year','annual_return_gap']} for x in m['yearly']['parent']],
 'inference':r['inference'],'interventions':r['interventions'],'qualification':m['qualification']
},ensure_ascii=False,indent=2))

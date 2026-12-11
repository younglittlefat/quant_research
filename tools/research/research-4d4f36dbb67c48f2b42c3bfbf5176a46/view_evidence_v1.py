from common import *
from quant_research.adapters.storage import read_json
import argparse,json
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args().item
m=read_json(OUT/'analysis'/x/'metrics.json');by={r['role']:r for r in m['roles']}
print(json.dumps({'normal_roles':{r:{k:by[r][k] for k in ('annual_return','annual_volatility','max_drawdown','cost_cny','trade_fee_cny','dividend_tax_cny','total_wealth_cny','filled_orders')} for r in ('candidate','control','parent','extra','risk','reverse','base:candidate')},'candidate_scenes':{r:{k:by[r][k] for k in ('annual_return','total_wealth_cny','forced_sales','reserve_breaches','unmet_withdrawal_cny')} for r in by if r.startswith('candidate_')},'comparisons':m['comparisons'],'exposures':m['exposures'],'attribution':m['attribution'],'differences':m['contribution_differences'],'yearly':m['yearly'],'cash_bridges':m['cash_bridges'],'cash_concentration':m['cash_concentration'],'qualification':m['qualification']},ensure_ascii=False),flush=True)
z=read_json(OUT/'analysis'/x/'source-diagnostic.json');print('zero_marks',json.dumps({r:v['zero_mark_code_net_contributions'] for r,v in z['roles'].items() if v['zero_mark_codes']},ensure_ascii=False),flush=True)

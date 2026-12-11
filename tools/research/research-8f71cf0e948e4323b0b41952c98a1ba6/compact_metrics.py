from common import *
from quant_research.adapters.storage import read_json
import argparse,json
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args();d=OUT/'analysis'/x.item;m=read_json(d/'metrics.json')
fields=('role','annual_return','annual_volatility','max_drawdown','cost_cny','filled_orders','terminal_nav_cny','total_wealth_cny','reserve_breaches','forced_sales','unmet_withdrawal_cny')
diag=read_json(d/'source-diagnostic.json');act=read_json(d/'active-window.json');sel=read_json(d/'selected-source-counts.json')
small={'roles':[{k:r[k]for k in fields}for r in m['roles']],'comparisons':m['comparisons'],
 'cash':[{k:r[k]for k in ('role','cash_paid_cny','tax_paid_cny','net_paid_coverage','minimum_cash_cny','bridge_residual_cny')}for r in m['cash_bridges']],
 'exposures':m['exposures'],'attribution':m['attribution'],'contribution_differences':m['contribution_differences'],
 'yearly':m['yearly'],'drawdown_window':m['drawdown_window'],'selection_summary':sel['summary'],
 'slots_zero':{r:{k:z[k]for k in ('max_positive_quantity_slots','zero_mark_positive_quantity_days','zero_mark_codes')}for r,z in diag['roles'].items()},
 'active':{r:{k:z[k]for k in ('first_execution','new_rule_sessions','new_rule_metrics','new_rule_net_pnl_cny','new_rule_filled_orders')}for r,z in act['roles'].items()if r in ('candidate','control','parent','extra','gross','reverse','base:candidate')}}
write_json(d/'compact-metrics.json',small)
print(json.dumps(small,ensure_ascii=False),flush=True)

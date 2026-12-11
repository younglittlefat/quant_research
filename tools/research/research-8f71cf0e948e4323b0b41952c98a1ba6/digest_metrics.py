from common import *
from quant_research.adapters.storage import read_json
import argparse,json
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args();d=OUT/'analysis'/x.item;m=read_json(d/'metrics.json');by={r['role']:r for r in m['roles']}
normal=list(m['exposures'])+['reverse']
out={'ordinary':{r:{k:by[r][k]for k in ('annual_return','annual_volatility','max_drawdown','cost_cny','filled_orders','total_wealth_cny')}for r in normal},
 'five_case_return_gaps':{r:{s:z['annual_return_gap']for s,z in v.items()}for r,v in m['comparisons'].items()},
 'candidate_cases':{r:{k:z[k]for k in ('annual_return','annual_volatility','max_drawdown','terminal_nav_cny','total_wealth_cny','forced_sales','reserve_breaches')}for r,z in by.items()if r.startswith('candidate')},
 'cash':[{k:r[k]for k in ('role','cash_paid_cny','tax_paid_cny','net_paid_coverage','minimum_cash_cny')}for r in m['cash_bridges']],
 'exposures':m['exposures'],'attribution':m['attribution'],
 'contribution_diffs':{r:{k:v[k]for k in ('net_pnl_difference_cny','cost_saving_cny','fixed_book_gross_addback_difference_cny')}for r,v in m['contribution_differences'].items()},
 'years_base':[{'year':r['year'],'candidate_return':r['candidate']['annual_return'],'base_return':r['control']['annual_return'],'gap':r['annual_return_gap']}for r in m['yearly']['base:candidate']],
 'drawdown':m['drawdown_window'],'selected':read_json(d/'selected-source-counts.json')['summary']}
diag=read_json(d/'source-diagnostic.json')['roles'];out['slots']={r:z['max_positive_quantity_slots']for r,z in diag.items()};out['zero']={r:{k:z[k]for k in ('zero_mark_positive_quantity_days','zero_mark_codes')}for r,z in diag.items()if z['zero_mark_positive_quantity_days']}
print(json.dumps(out,ensure_ascii=False),flush=True)

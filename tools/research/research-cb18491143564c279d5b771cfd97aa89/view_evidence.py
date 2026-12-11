from study import OUT,REPORT
from quant_research.adapters.storage import read_json
import argparse,json
p=argparse.ArgumentParser();p.add_argument('item');item=p.parse_args().item;m=read_json(OUT/'analysis'/item/'metrics.json');by={r['role']:r for r in m['roles']}
body={'item':item,'normal':{r:{k:by[r][k] for k in ('annual_return','annual_volatility','max_drawdown','total_wealth_cny','cost_cny','forced_sales','reserve_breaches')} for r in ('candidate','control','parent','extra','reverse','base:candidate')},'cash':m['cash_bridges'],'diffs':m['contribution_differences'],'candidate_attribution':m['attribution']['candidate'],'yearly':m['yearly'],'exposure':m['exposures'],'qualification':m['qualification'],'comparisons':m['comparisons'],'concentrations':{'cash':m['cash_concentration']['candidate_withdrawal'],'capital':m['capital_concentration']['candidate']}}
if (OUT/'analysis'/item/'source-diagnostic.json').exists():
    z=read_json(OUT/'analysis'/item/'source-diagnostic.json')['roles'];body['zero_marks']={r:{k:v for k,v in z[r].items() if k in ('zero_mark_positive_quantity_days','zero_mark_codes','zero_mark_code_net_contributions','max_positive_quantity_slots')} for r in ('candidate','control','parent','extra','reverse')}
if (OUT/'analysis'/item/'active-window.json').exists():body['active_window']=read_json(OUT/'analysis'/item/'active-window.json')['comparisons']
print(json.dumps(body,ensure_ascii=False),flush=True)

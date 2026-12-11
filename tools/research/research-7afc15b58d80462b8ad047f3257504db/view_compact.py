from common import *
from quant_research.adapters.storage import read_json
import argparse,json
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args();folder=OUT/'analysis'/x.item;m=read_json(folder/'metrics.json')
def emit(k,v):print(k,json.dumps(v,ensure_ascii=False),flush=True)
emit('roles',[{k:r[k] for k in ('role','annual_return','annual_volatility','max_drawdown','cost_cny','total_wealth_cny','terminal_nav_cny','withdrawal_cny','unmet_withdrawal_cny','forced_sales','reserve_breaches')} for r in m['roles'] if r['role'] in m['exposures'] or r['role'].startswith('candidate') or r['role']=='reverse'])
emit('gaps',{r:{s:{k:v[k] for k in ('annual_return_gap','volatility_increment','drawdown_increment')} for s,v in z.items()} for r,z in m['comparisons'].items()})
for k in ('cash_bridges','attribution','contribution_differences','exposures','drawdown_window','cash_concentration','capital_concentration'):emit(k,m[k])
emit('yeargaps',{r:[{'year':v['year'],'gap':v['annual_return_gap']} for v in z] for r,z in m['yearly'].items()})
if (folder/'source-diagnostic.json').exists():emit('zeros',{r:{k:z[k] for k in ('max_positive_quantity_slots','zero_mark_positive_quantity_days','zero_mark_codes','zero_mark_code_net_contributions')} for r,z in read_json(folder/'source-diagnostic.json')['roles'].items() if z['zero_mark_codes'] or r=='candidate'})
if (folder/'active-window.json').exists():emit('active',{r:{k:z[k] for k in ('first_execution','new_rule_sessions','warmup_sessions','new_rule_metrics')} for r,z in read_json(folder/'active-window.json')['roles'].items() if r in m['exposures'] or r=='candidate_delay'})

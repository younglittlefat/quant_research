from common import *
from quant_research.adapters.storage import read_json
import argparse,json
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args();d=OUT/'analysis'/x.item;m=read_json(d/'metrics.json');by={r['role']:r for r in m['roles']};c={r['role']:r for r in m['cash_bridges']}
roles=[r for r in by if not any(r.endswith(s)for s in('_cost','_delay','_withdrawal'))]+[r for r in by if r.endswith('_withdrawal')or r.endswith('_withdrawal_cost')]
for r in dict.fromkeys(roles):
    v=by[r];print(r,{k:round(v[k],6)for k in('annual_return','annual_volatility','max_drawdown','terminal_nav_cny','total_wealth_cny','withdrawal_cny','forced_sales','reserve_breaches','trade_fee_cny','dividend_tax_cny')},'coverage',c.get(r,{}).get('net_paid_coverage'),flush=True)
for name in('comparisons','contribution_differences','attribution','yearly','qualification'):
    print(name,json.dumps(m[name],ensure_ascii=False),flush=True)
w=read_json(d/'active-window.json');print('active comparisons',json.dumps(w['comparisons'],ensure_ascii=False),flush=True)
z=read_json(d/'source-diagnostic.json');print('zero and slots',{r:(v['max_positive_quantity_slots'],v['zero_mark_codes'],v['zero_mark_positive_quantity_days'])for r,v in z['roles'].items()},flush=True)
if (d/'issuer-holder-eligibility.json').exists():print('issuer eligibility',json.dumps(read_json(d/'issuer-holder-eligibility.json')['affected_accounts'],ensure_ascii=False),flush=True)

"""Compact real-book view for human economic interpretation; no replay."""
from common import *
from quant_research.adapters.storage import read_json
import argparse,json
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args();d=OUT/'analysis'/x.item;m=read_json(d/'metrics.json');by={r['role']:r for r in m['roles']};cash={r['role']:r for r in m['cash_bridges']}
for r,v in by.items():
    print(r,[round(v[k],6)for k in('annual_return','annual_volatility','max_drawdown','total_wealth_cny','trade_fee_cny','dividend_tax_cny')],('withdrawal',(v['terminal_nav_cny'],v['withdrawal_cny'],v['forced_sales'],v['reserve_breaches'],cash[r]['cash_paid_cny'],cash[r]['net_paid_coverage']))if r in cash else '',flush=True)
for r,z in m['comparisons'].items():print('comparison',r,{s:[round(v[k],6)for k in('annual_return_gap','volatility_increment','drawdown_increment')]for s,v in z.items()},flush=True)
print('candidate attribution',m['attribution']['candidate'],'exposure',m['exposures']['candidate'],flush=True)
for r,z in m['contribution_differences'].items():print('contribution delta',r,z,flush=True)
for r,z in m['yearly'].items():print('annual',r,[(v['year'],round(v['candidate']['annual_return'],6),round(v['control']['annual_return'],6),round(v['annual_return_gap'],6))for v in z],flush=True)
w=read_json(d/'active-window.json');print('active normal',{r:[v[k]for k in('annual_return_gap','volatility_increment','drawdown_increment')]for r,v in w['comparisons']['normal'].items()},'first',w['roles']['candidate']['first_execution'],'sessions',w['roles']['candidate']['new_rule_sessions'],flush=True)
z=read_json(d/'source-diagnostic.json');print('zero and positive slots',{r:(v['max_positive_quantity_slots'],v['zero_mark_codes'],v['zero_mark_positive_quantity_days'])for r,v in z['roles'].items()},flush=True)
s=read_json(d/'selected-source-counts.json');print('selected pair means',{r:[round(v['source_numeric']['entropy_pair_count']['mean'],2)for v in s['rows']if v['role']==r and 'entropy_pair_count'in v['source_numeric']]for r in sorted({v['role']for v in s['rows']})},flush=True)
if (d/'issuer-holder-eligibility.json').exists():print('issuer eligibility',json.dumps(read_json(d/'issuer-holder-eligibility.json')['affected_accounts'],ensure_ascii=False),flush=True)

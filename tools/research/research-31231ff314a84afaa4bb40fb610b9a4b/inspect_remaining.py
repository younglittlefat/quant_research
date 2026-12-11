from common import *
from quant_research.adapters.storage import read_json
import argparse,json
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args();d=OUT/'analysis'/x.item;m=read_json(d/'metrics.json')
keys=('role','annual_return','annual_volatility','max_drawdown','trade_fee_cny','dividend_tax_cny','terminal_nav_cny','total_wealth_cny','forced_sales','reserve_breaches')
print('ROLES',json.dumps([{k:r[k]for k in keys}for r in m['roles']],ensure_ascii=False),flush=True)
print('CASH',json.dumps(m['cash_bridges'],ensure_ascii=False),flush=True)
print('CONTRIBUTION',json.dumps({'candidate':m['attribution']['candidate'],'differences':{k:{t:z[t]for t in ('net_pnl_difference_cny','cost_saving_cny','fixed_book_gross_addback_difference_cny')}for k,z in m['contribution_differences'].items()}},ensure_ascii=False),flush=True)
print('FULL PAIRED', {c:{s:{k:v[k]for k in ('annual_return_gap','volatility_increment','drawdown_increment')}for s,v in pairs.items()}for c,pairs in m['comparisons'].items()},flush=True)
print('YEARLY PAIRED',{c:[{'year':z['year'],'gap':z['annual_return_gap']}for z in a]for c,a in m['yearly'].items()},flush=True)
print('SLOTS ZERO',{r:{k:z[k]for k in ('max_positive_quantity_slots','zero_mark_positive_quantity_days','zero_mark_codes')}for r,z in read_json(d/'source-diagnostic.json')['roles'].items()},flush=True)
print('SELECTED CANDIDATE COMPONENTS',[r for r in read_json(d/'selected-source-counts.json')['rows']if r['role']=='candidate'],flush=True)

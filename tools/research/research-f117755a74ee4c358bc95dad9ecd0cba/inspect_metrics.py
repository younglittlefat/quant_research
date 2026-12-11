"""Compact original-book evidence for personal economic judgments."""
import argparse,json
from study import *
def main(item):
    m=read_json(OUT/'analysis'/item/'metrics.json');by={r['role']:r for r in m['roles']}
    compact={'item':item,'roles':[{k:r[k] for k in ('role','annual_return','annual_volatility','max_drawdown','cost_cny','terminal_nav_cny','total_wealth_cny','reserve_breaches','forced_sales')} for r in m['roles']],'cash':m['cash_bridges'],'comparisons':m['comparisons'],'contributions':m['contribution_differences'],'attribution':m['attribution']['candidate'],'yearly_vs_base':m['yearly']['base:candidate'],'concentration':m['capital_concentration']['candidate'],'cash_concentration':m['cash_concentration']['candidate_withdrawal'],'exposures':m['exposures'],'qualification':m['qualification']}
    if (OUT/'analysis'/item/'active-window.json').exists():
        active=read_json(OUT/'analysis'/item/'active-window.json');compact['active']={'roles':{r:active['roles'][r] for r in ('candidate','control','parent','extra','base:candidate')},'comparisons':active['comparisons']}
    compact['comparisons']={r:{s:{z:pair[z] for z in ('annual_return_gap','volatility_increment','drawdown_increment')} for s,pair in cases.items()} for r,cases in m['comparisons'].items()}
    compact['yearly_vs_base']=[{'year':r['year'],'annual_return_gap':r['annual_return_gap']} for r in m['yearly']['base:candidate']]
    if 'active' in compact:compact['active']['comparisons']={s:{r:pair['annual_return_gap'] for r,pair in cases.items()} for s,cases in active['comparisons'].items()}
    print(json.dumps(compact,ensure_ascii=False,default=str),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)

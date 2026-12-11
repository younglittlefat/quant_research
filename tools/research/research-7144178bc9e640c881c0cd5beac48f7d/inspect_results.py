"""Compact actual-book facts for human judgment; never changes accounts."""
from quant_research.adapters.storage import read_json
from study import OUT

for i in range(1,6):
    item=f'FIRE51-{i:02}'
    m=read_json(OUT/'analysis'/item/'metrics.json')
    by={r['role']:r for r in m['roles']}
    print('\n',item,m['name'])
    for k in ['candidate','control','parent','reverse','base:candidate','candidate_withdrawal','candidate_withdrawal_cost','control_withdrawal','parent_withdrawal','base:candidate_withdrawal']:
        r=by[k]
        print(k, 'ann',round(100*r['annual_return'],3),'vol',round(100*r['annual_volatility'],3),
              'dd',round(-100*r['max_drawdown'],3),'wealth',round(r['total_wealth_cny'],2),
              'nav',round(r['terminal_nav_cny'],2),'forced',r['forced_sales'],'breach',r['reserve_breaches'])
    for k in ['control','parent','base:candidate']:
        z=m['comparisons'][k]
        print('gap',k,{j:round(100*z[j]['annual_return_gap'],3) for j in ['normal','_cost','_delay','_withdrawal','_withdrawal_cost']})
    for z in m['cash_bridges']:
        print('paid',z['role'],round(z['cash_paid_cny'],2),round(z['tax_paid_cny'],2),round(100*z['net_paid_coverage'],2))
    print('exposure',m['exposures']['candidate'])
    print('pnl',m['attribution']['candidate'])
    print('worst_base_year',min(m['yearly']['base:candidate'],key=lambda r:r['annual_return_gap'])['year'])
    print('qualification_failed',[k for k,v in m['qualification']['checks'].items() if not v])

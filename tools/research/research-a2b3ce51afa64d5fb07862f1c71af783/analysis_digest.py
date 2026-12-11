"""Compact read-only digest of actual FIRE55 account analysis for human review."""
from quant_research.adapters.storage import read_json
from study import OUT

for n in range(2,6):
    item=f'FIRE55-{n:02}'
    m=read_json(OUT/'analysis'/item/'metrics.json')
    by={x['role']:x for x in m['roles']}
    cash={x['role']:x for x in m['cash_bridges']}
    print('\n',item,m['name'])
    for role in ('candidate','control','parent','base:candidate'):
        x=by[role];a=m['attribution'][role];e=m['exposures'][role]
        print(role,'ret/vol/dd',*[round(100*x[k],3) for k in ('annual_return','annual_volatility','max_drawdown')],
              'cost',round(x['cost_cny'],2),'trade/tax',round(x['trade_fee_cny'],2),round(x['dividend_tax_cny'],2),
              'stocks/bonds pnl',round(a['stocks_pnl_cny'],2),round(a['government_pnl_cny'],2),
              'stock/bond/cash mean',*[round(e.get(k,0),4) for k in ('stocks','government','cash')])
    for role in ('candidate_withdrawal','control_withdrawal','parent_withdrawal',
                 'candidate_withdrawal_cost','control_withdrawal_cost','parent_withdrawal_cost'):
        x=by[role];c=cash.get(role)
        print(role,'nav/wealth',round(x['terminal_nav_cny'],2),round(x['total_wealth_cny'],2),
              'paid/netcov',round(c['cash_paid_cny'],2) if c else None,round(100*c['net_paid_coverage'],3) if c else None,
              'breach/forced',x['reserve_breaches'],x['forced_sales'])
    for role in ('control','parent','base:candidate'):
        d=m['contribution_differences'][role];q=m['comparisons'][role]
        print('vs',role,'annual gaps pp',*[round(100*q[k]['annual_return_gap'],3) for k in
             ('normal','_cost','_delay','_withdrawal','_withdrawal_cost')],
             'net/cost-saving/grossadd',*[round(d[k],2) for k in
             ('net_pnl_difference_cny','cost_saving_cny','fixed_book_gross_addback_difference_cny')])
    print('cash HHI / positive months',[(r,m['cash_concentration'][r]['issuer_hhi'],
          m['cash_concentration'][r]['positive_payment_months']) for r in ('candidate_withdrawal','control_withdrawal','parent_withdrawal')])
    print('worst year vs Base',min(m['yearly']['base:candidate'],key=lambda x:x['annual_return_gap'])['year'])
    print('qualification failed',[k for k,v in m['qualification']['checks'].items() if not v])

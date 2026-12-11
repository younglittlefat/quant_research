"""Compact display of native books already reconciled by review.py."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
REPORT=ROOT/'reports/research-0d4f356739444377a9715bd929d3f4c9'
for n in range(1,6):
    item=f'FIRE49-{n:02}'
    m=json.loads((REPORT/'candidates'/item/'metrics.json').read_text(encoding='utf-8'))
    by={x['role']:x for x in m['roles']}
    c=by['candidate'];co=by['control'];pa=by['parent'];base=by['base:candidate']
    cw=by['candidate_withdrawal'];pw=by['parent_withdrawal'];cw2=by['candidate_withdrawal_cost'];pw2=by['parent_withdrawal_cost']
    cash=m['cash_bridges'][0];a=m['attribution']['candidate']
    print(item,m['name'])
    print('ordinary return / vol / drawdown',*[f"{r['annual_return']:.3%}/{r['annual_volatility']:.3%}/{-r['max_drawdown']:.3%}" for r in (c,co,pa,base)])
    print('ordinary gaps control,parent,Base',*[f"{m['comparisons'][k]['normal']['annual_return_gap']:+.3%}" for k in ('control','parent','base:candidate')])
    print('stress control,parent',*[f"{m['comparisons'][k][s]['annual_return_gap']:+.3%}" for k in ('control','parent') for s in ('_cost','_delay','_withdrawal','_withdrawal_cost')])
    print('withdraw wealth/short/forced candidate,parent,costcandidate,costparent',*[(round(r['total_wealth_cny']),r['reserve_breaches'],r['forced_sales']) for r in (cw,pw,cw2,pw2)])
    print('net dividend cover,paid,tax,fee',f"{cash['net_paid_coverage']:.2%}",round(cash['cash_paid_cny']),round(cash['tax_paid_cny']),round(cash['trade_fee_cny']))
    print('exposure candidate/parent/control',*[m['exposures'][k] for k in ('candidate','parent','control')])
    print('attribution stocks/government,top5',round(a['stocks_pnl_cny']),round(a['government_pnl_cny']),a['top5'])
    print('worst parent/base year',min(m['yearly']['parent'],key=lambda r:r['annual_return_gap'])['year'],min(m['yearly']['base:candidate'],key=lambda r:r['annual_return_gap'])['year'])
    print('qualification failed',*[k for k,v in m['qualification']['checks'].items() if not v])

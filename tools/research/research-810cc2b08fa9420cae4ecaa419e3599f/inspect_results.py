"""Concise read-only inspection of real FIRE50 account summaries."""
import json
from study_v2 import REPORT

for n in range(1,6):
    item=f'FIRE50-{n:02}'
    p=REPORT/'candidates'/item/'metrics.json'
    if not p.exists():continue
    m=json.loads(p.read_text(encoding='utf8'))
    by={r['role']:r for r in m['roles']}
    out={'item':item,'name':m['name']}
    out['ordinary']={role:{'ret':round(by[role]['annual_return']*100,3),
                           'vol':round(by[role]['annual_volatility']*100,3),
                           'dd':round(-by[role]['max_drawdown']*100,3),
                           'cost':round(by[role]['cost_cny']),
                           'wealth':round(by[role]['total_wealth_cny'])}
                     for role in ('candidate','control','parent','base:candidate')}
    out['gap_pp']={role:{suffix or 'normal':round(pair['annual_return_gap']*100,3)
                         for suffix,pair in m['comparisons'][role].items()}
                   for role in ('control','parent','base:candidate')}
    out['withdrawal']={role:{'nav':round(by[role]['terminal_nav_cny']),
                              'wealth':round(by[role]['total_wealth_cny']),
                              'short_days':by[role]['reserve_breaches'],
                              'forced':by[role]['forced_sales']}
                       for role in ('candidate_withdrawal','control_withdrawal','parent_withdrawal',
                                    'base:candidate_withdrawal','candidate_withdrawal_cost','control_withdrawal_cost',
                                    'parent_withdrawal_cost','base:candidate_withdrawal_cost')}
    out['cash']={c['role']:{'paid':round(c['cash_paid_cny']), 'tax':round(c['tax_paid_cny']),
                            'coverage_pct':round(c['net_paid_coverage']*100,2)} for c in m['cash_bridges']}
    out['exposure']={role:{k:round(v*100,2) for k,v in m['exposures'][role].items()}
                     for role in ('candidate','control','parent')}
    out['top']=m['attribution']['candidate']['top5']
    out['parent_net_delta']=m['contribution_differences']['parent']
    out['yearly_gaps_pp']={role:{r['year']:round(r['annual_return_gap']*100,2) for r in m['yearly'][role]}
                             for role in ('control','parent')}
    out['failed_gates']=[k for k,v in m['qualification']['checks'].items() if not v]
    print(json.dumps(out,ensure_ascii=False))

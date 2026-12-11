"""Explain FIRE54-02 native reserve-breach paths from original books."""
from quant_research.adapters.storage import RunStore, read_json, write_json
from study_v2 import OUT

item='FIRE54-02'
result=read_json(OUT/'campaign/bank_fire_cashflow/items'/item/'result.json')
pre=read_json(OUT/'target-preflight-v2.json')[item]['formation_states']
cache=RunStore(OUT/'campaign/_accounts')
paths={}
for role in ('candidate_withdrawal','control_withdrawal','parent_withdrawal',
             'candidate_withdrawal_cost','control_withdrawal_cost','parent_withdrawal_cost'):
    ref=result['accounts'][role]
    books,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
    d=books['daily_equity']
    bad=d[d.reserve_breach.astype(bool)]
    july=d[d.trade_date.between('2024-06-28','2024-08-02')][['trade_date','cash_cny','nav_cny','withdrawal_cny','reserve_breach','forced_sale_count']]
    actions=books['corporate_actions']
    acts=actions[actions.trade_date.between('2024-06-28','2024-08-02')]
    orders=books['orders']
    orders=orders[orders.trade_date.between('2024-06-28','2024-07-02') & orders.fill_quantity.ne(0)]
    positions=books['positions']
    positions=positions[positions.trade_date.between('2024-06-28','2024-07-02') & positions.ts_code.eq('511260.SH')]
    paths[role]={'breach_days':len(bad),'dates':[str(x.date()) for x in bad.trade_date],
                 'minimum_cash_cny':float(d.cash_cny.min()),
                 'minimum_nav_cny':float(d.nav_cny.min()),
                 'forced_sales':int(d.forced_sale_count.sum()),
                 'terminal_wealth_cny':float(d.total_wealth_cny.iloc[-1]),
                 'june_august_daily':[{**{k:(str(v.date()) if k=='trade_date' else v) for k,v in row.items()}}
                                      for row in july.to_dict(orient='records')],
                 'june_august_actions':[{**{k:(str(v.date()) if k=='trade_date' else v) for k,v in row.items()}}
                                       for row in acts.to_dict(orient='records')],
                 'june_july_orders':[{**{k:(str(v.date()) if k=='trade_date' else v) for k,v in row.items()}}
                                      for row in orders.to_dict(orient='records')],
                 'june_july_511260_positions':[{**{k:(str(v.date()) if k=='trade_date' else v) for k,v in row.items()}}
                                             for row in positions.to_dict(orient='records')]}
write_json(OUT/'analysis'/item/'runway-path-v2.json',{'formation_states':pre,'paths':paths,
    'interpretation_scope':'Original cash books and frozen forecast targets; no policy repair or replay'})
print({k:{'breaches':v['breach_days'],'dates':v['dates']} for k,v in paths.items()},flush=True)

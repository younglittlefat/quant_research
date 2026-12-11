"""Inspect realized withdrawal-account sell orders for FIRE67-04."""
from quant_research.adapters.storage import RunStore, read_json, write_json
from study import OUT

result = read_json(OUT / 'campaign/bank_fire_cashflow/items/FIRE67-04/result.json')
cache = RunStore(OUT / 'campaign/_accounts')
summary = {'scope': 'Realized withdrawal-account orders only; no counterfactual fill inference', 'roles': {}}
for role in ['candidate_withdrawal', 'control_withdrawal', 'parent_withdrawal', 'extra_withdrawal']:
    ref = result['accounts'][role]
    tables, _ = cache.load_account(ref['account_id'], ref['identity'], required=True)
    orders = tables['orders']
    print(role, 'columns', list(orders.columns), flush=True)
    print(role, 'reasons', orders['reason'].value_counts().to_dict() if 'reason' in orders else {}, flush=True)
    print(role, 'statuses', orders['status'].value_counts().to_dict() if 'status' in orders else {}, flush=True)
    print(role, 'sell rows', len(orders[orders['requested_quantity'] < 0]) if 'requested_quantity' in orders else 'no requested_quantity', flush=True)
    relevant = orders[(orders['reason'] == 'reserve_refill') | ((orders['requested_quantity'] < 0) & (orders['status'] != 'filled'))]
    print(role, 'relevant_sell_rows', relevant[['trade_date','ts_code','requested_quantity','fill_quantity','status','reason','adv20_cny']].to_dict('records'), flush=True)
    sells = orders[orders['requested_quantity'] < 0]
    reserve = orders[orders['reason'] == 'reserve_refill']
    summary['roles'][role] = {
        'account_id': ref['account_id'],
        'sell_requests': int(len(sells)),
        'sell_statuses': {k:int(v) for k,v in sells.status.value_counts().items()},
        'reserve_refill_requests': int(len(reserve)),
        'reserve_refill_rows': [
            {'trade_date':str(x.trade_date.date()),'ts_code':x.ts_code,'requested_quantity':int(x.requested_quantity),
             'fill_quantity':int(x.fill_quantity),'status':x.status}
            for x in reserve.itertuples(index=False)
        ]
    }
write_json(OUT / 'analysis/FIRE67-04/sell-execution-audit.json', summary)

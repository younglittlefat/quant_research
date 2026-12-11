"""Read original reserve-refill sell orders and reconcile count to daily books."""
import argparse
from quant_research.adapters.storage import RunStore, read_json, write_json
from study import OUT

def main(item):
    result=read_json(OUT/'campaign/bank_fire_cashflow/items'/item/'result.json')
    cache=RunStore(OUT/'campaign/_accounts')
    refs={**result['accounts'],**result['base_accounts']}
    roles=['candidate_withdrawal','candidate_withdrawal_cost','control_withdrawal','control_withdrawal_cost',
           'parent_withdrawal','parent_withdrawal_cost','extra_withdrawal','extra_withdrawal_cost',
           'base:candidate_withdrawal','base:candidate_withdrawal_cost']
    rows={}
    for role in roles:
        ref=refs[role];tables,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
        o=tables['orders'];d=tables['daily_equity']
        f=o[o.reason.eq('reserve_refill')]
        assert f.fill_quantity.lt(0).all() and f.fill_quantity.ne(0).all()
        assert int(d.forced_sale_count.sum())==len(f),(item,role)
        rows[role]={'account_id':ref['account_id'],'forced_sales':len(f),
            'orders':[{'trade_date':str(z.trade_date)[:10],'ts_code':str(z.ts_code),
                       'requested_quantity':int(z.requested_quantity),'filled_quantity':int(z.fill_quantity),
                       'execution_price':float(z.execution_price),'fee_cny':float(z.fee_cny),
                       'status':str(z.status),'adv20_cny':float(z.adv20_cny)} for z in f.itertuples()],
            'reserve_breaches':int(d.reserve_breach.sum()),
            'unmet_withdrawal_cny':float(d.unmet_withdrawal_cny.sum())}
    path=OUT/'analysis'/item/'sell-execution-audit.json'
    write_json(path,{'item_id':item,'method':'Unchanged original orders reason=reserve_refill, reconciled to daily forced_sale_count; no counterfactual fill asserted.','roles':rows})
    print(item,{r:rows[r]['forced_sales'] for r in roles},flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item',choices=['FIRE68-03','FIRE68-05']);a=p.parse_args();main(a.item)

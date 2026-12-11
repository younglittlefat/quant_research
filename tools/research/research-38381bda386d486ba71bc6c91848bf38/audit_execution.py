"""FIRE65 target-to-held-weight and order audit from native account books."""
import sys
import json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
import study_v3 as study


def main(item):
    result=read_json(study.OUT/'campaign/bank_fire_cashflow/items'/item/'result.json')
    store=RunStore(study.OUT/'campaign/_accounts')
    roles={role:ref for role,ref in result['accounts'].items() if role in ('candidate','control','parent','extra','reverse')}
    rows=[]
    for role,ref in roles.items():
        book,_=store.load_account(ref['account_id'],ref['identity'],required=True)
        targets=book['frozen_targets'].copy();orders=book['orders'].copy()
        pos=book['positions'].copy();daily=book['daily_equity'].copy()
        for fdate,g in targets.groupby('formation_date',sort=True):
            f=pd.Timestamp(fdate)
            stock=g[~g.ts_code.isin(study.policy.BONDS)]
            assert len(stock)==10 and abs(stock.target_weight.sum()-.5)<1e-10
            relevant=orders[pd.to_datetime(orders.formation).eq(f)]
            assert len(relevant)
            execution=pd.Timestamp(pd.to_datetime(relevant.trade_date).min())
            d=daily[pd.to_datetime(daily.trade_date).eq(execution)]
            assert len(d)==1
            nav=float(d.nav_cny.iloc[0])
            p=pos[pd.to_datetime(pos.trade_date).eq(execution)]
            held=p.set_index('ts_code').market_value.div(nav)
            target=stock.set_index('ts_code').target_weight
            held=held.reindex(target.index).fillna(0)
            o=relevant[~relevant.ts_code.isin(study.policy.BONDS)]
            partial=int((o.fill_quantity.abs()+1e-9<o.requested_quantity.abs()).sum())
            rows.append({'formation':str(f.date()),'role':role,'trade_date':str(execution.date()),
                         'target_stock_weight_sum':float(target.sum()),
                         'actual_selected_stock_weight_sum':float(held.sum()),
                         'target_largest_stock_weight':float(target.max()),
                         'actual_largest_selected_stock_weight':float(held.max()),
                         'mean_abs_stock_weight_gap':float((held-target).abs().mean()),
                         'stock_order_count':len(o),'stock_partial_orders':partial})
    by={role:[r for r in rows if r['role']==role] for role in roles}
    summary={role:{'formations':len(values),
                   'max_target_stock_weight':max(x['target_largest_stock_weight'] for x in values),
                   'max_actual_selected_stock_weight':max(x['actual_largest_selected_stock_weight'] for x in values),
                   'mean_actual_selected_stock_weight_sum':float(np.mean([x['actual_selected_stock_weight_sum'] for x in values])),
                   'mean_abs_stock_weight_gap':float(np.mean([x['mean_abs_stock_weight_gap'] for x in values])),
                   'stock_partial_orders':sum(x['stock_partial_orders'] for x in values)}
             for role,values in by.items()}
    out={'item_id':item,'native_books_readback':True,'no_account_rerun':True,
         'method':'At each formation first actual execution session, position market value / same-session NAV versus frozen target; price drift, lots, cash, fees and capacity can contribute.',
         'summary':summary,'formations':rows}
    folder=study.OUT/'analysis'/item;folder.mkdir(parents=True,exist_ok=True)
    write_json(folder/'target-execution-audit.json',out)
    print(json.dumps(summary,ensure_ascii=False),flush=True)


if __name__=='__main__':main(sys.argv[1])

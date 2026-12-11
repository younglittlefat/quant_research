"""Read FIRE68 target weights and corresponding native order fills."""
import argparse
from quant_research.adapters.storage import RunStore, read_json, write_json
from study import OUT

BONDS={'511010.SH','511260.SH'}

def main(item):
    result=read_json(OUT/'campaign/bank_fire_cashflow/items'/item/'result.json')
    cache=RunStore(OUT/'campaign/_accounts')
    roles=['candidate','control','parent','extra']
    all_rows={}
    for role in roles:
        ref=result['accounts'][role]
        tables,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
        targets=tables['frozen_targets'];orders=tables['orders'];positions=tables['positions']
        rows=[]
        for date,g in targets.groupby('formation_date',sort=True):
            f=orders[orders.formation.eq(date)]
            exec_dates=sorted(f.trade_date.unique())
            assert len(exec_dates)==1,(item,role,date,exec_dates)
            day=exec_dates[0]
            p=positions[positions.trade_date.eq(day)]
            stocks=g[~g.ts_code.isin(BONDS)]
            bond_t={c:float(g.loc[g.ts_code.eq(c),'target_weight'].sum()) for c in sorted(BONDS)}
            filled=f[f.fill_quantity.ne(0)]
            bond_f=filled[filled.ts_code.isin(BONDS)]
            stock_f=filled[~filled.ts_code.isin(BONDS)]
            rows.append({'formation_date':str(date)[:10],'execution_date':str(day)[:10],
              'target_stock_weight':float(stocks.target_weight.sum()),'target_bond_weights':bond_t,
              'target_stock_names':sorted(stocks.ts_code.tolist()),
              'filled_stock_order_count':len(stock_f),
              'filled_stock_quantity_abs':int(stock_f.fill_quantity.abs().sum()),
              'filled_bond_orders':[{'ts_code':str(z.ts_code),'quantity':int(z.fill_quantity),
                                     'price':float(z.execution_price),'status':str(z.status)} for z in bond_f.itertuples()],
              'bond_positions_after':{c:int(p.loc[p.ts_code.eq(c),'position_after'].sum()) for c in sorted(BONDS)},
              'stock_market_value_after_cny':float(p.loc[~p.ts_code.isin(BONDS),'market_value'].sum()),
              'bond_market_value_after_cny':float(p.loc[p.ts_code.isin(BONDS),'market_value'].sum())})
        assert len(rows)==17
        all_rows[role]=rows
    by={role:{r['formation_date']:r for r in rows} for role,rows in all_rows.items()}
    dates=sorted(by['candidate'])
    diffs={role:[d for d in dates if by['candidate'][d]['target_stock_weight']!=by[role][d]['target_stock_weight']
                 or by['candidate'][d]['target_bond_weights']!=by[role][d]['target_bond_weights']
                 or by['candidate'][d]['target_stock_names']!=by[role][d]['target_stock_names']]
           for role in roles[1:]}
    out={'item_id':item,'method':'Original frozen targets, native filled orders and after-session positions; target differences are not power or causal attribution.',
         'roles':all_rows,'candidate_target_difference_dates':diffs}
    path=OUT/'analysis'/item/'target-execution-audit.json';write_json(path,out)
    print(item,{role:len(d) for role,d in diffs.items()},'saved',path,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item',choices=['FIRE68-03','FIRE68-05']);a=p.parse_args();main(a.item)

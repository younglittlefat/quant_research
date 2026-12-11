"""Actual reserve and liquidation events, no fresh account or reserve inference."""
import argparse,pandas as pd
from quant_research.adapters.storage import read_json,write_json
from paths import account_cache,result_path
from study import OUT
def main(item):
    r=read_json(result_path(item));window=read_json(OUT/'analysis'/item/'active-window.json')['roles'];rows={}
    for role in (p+s for p in ('candidate','control','parent','extra','base:candidate') for s in ('_withdrawal','_withdrawal_cost')):
        ref={**r['accounts'],**r['base_accounts']}[role];t,_=account_cache(item).load_account(ref['account_id'],ref['identity'],required=True);d=t['daily_equity'];first=window[role]['first_execution'];events=d[d.forced_sale_count.gt(0)|d.reserve_breach|d.unmet_withdrawal_cny.gt(0)]
        out=[{'date':str(z.trade_date.date()),'phase':'new_rule' if str(z.trade_date.date())>=first else 'warmup','withdrawal_cny':float(z.withdrawal_cny),'closing_cash_cny':float(z.cash_cny),'forced_sales':int(z.forced_sale_count),'reserve_breach':bool(z.reserve_breach),'unmet_withdrawal_cny':float(z.unmet_withdrawal_cny)} for z in events.itertuples()]
        rows[role]={'account_id':ref['account_id'],'first_new_rule_execution':first,'events':out,'pressure_day_order_reasons':t['orders'].loc[t['orders'].trade_date.isin(events.trade_date),'reason'].value_counts().to_dict()}
    write_json(OUT/'analysis'/item/'cash-pressure-diagnostic.json',{'scope':'Actual end-of-day cash after original sales, fees and withdrawals; zero breach does not erase forced liquidation; reserve independent balance not persisted','roles':rows})
    print(item,{role:{'events':len(z['events']),'first':z['events'][:2],'last':z['events'][-2:]} for role,z in rows.items()},flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)

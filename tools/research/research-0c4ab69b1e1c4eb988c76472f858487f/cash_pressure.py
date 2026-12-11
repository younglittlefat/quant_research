"""Locate actual candidate forced-sales in warmup/new-rule phases; no replay."""
from quant_research.adapters.storage import read_json,write_json
from paths import account_cache,result_path
from study import OUT

for i in range(1,6):
    item=f'FIRE70-{i:02}';r=read_json(result_path(item));window=read_json(OUT/'analysis'/item/'active-window.json')['roles'];rows={}
    for role in ('candidate_withdrawal','candidate_withdrawal_cost'):
        ref=r['accounts'][role];t,_=account_cache(item).load_account(ref['account_id'],ref['identity'],required=True);d=t['daily_equity']
        first=window[role]['first_execution'];events=d[d.forced_sale_count.gt(0)|d.reserve_breach|d.unmet_withdrawal_cny.gt(0)]
        rows[role]={'account_id':ref['account_id'],'first_new_rule_execution':first,'events':[
          {'date':str(z.trade_date.date()),'phase':'new_rule' if str(z.trade_date.date())>=first else 'warmup',
           'withdrawal_cny':float(z.withdrawal_cny),'closing_cash_cny':float(z.cash_cny),'forced_sales':int(z.forced_sale_count),
           'reserve_breach':bool(z.reserve_breach),'unmet_withdrawal_cny':float(z.unmet_withdrawal_cny)} for z in events.itertuples()]}
    write_json(OUT/'analysis'/item/'cash-pressure-diagnostic.json',{'scope':'Actual end-of-day cash after original forced-sale sequence; zero breach does not erase liquidation pressure','roles':rows})
    print(item,{role:value['events'] for role,value in rows.items()},flush=True)

"""Separate native withdrawal-adjusted reserve flags from literal 80k cash, original books only."""
import argparse
from quant_research.adapters.storage import read_json,write_json
from paths import account_cache,result_path
from study import OUT,normal_roles,policy
KEY_BY_ITEM={f'FIRE78-{i:02}':k for i,k in enumerate(policy.KEYS,1)}

def main(item):
    r=read_json(result_path(item));rows={}
    for role in (p+s for p in normal_roles(KEY_BY_ITEM[item])+['base:candidate'] for s in ('_withdrawal','_withdrawal_cost')):
        ref={**r['accounts'],**r['base_accounts']}[role]
        t,_=account_cache(item).load_account(ref['account_id'],ref['identity'],required=True)
        d=t['daily_equity'];flag=d[d.reserve_breach];literal=d[d.cash_cny.lt(80000-1e-6)]
        def records(df):
            return [{'date':str(z.trade_date.date()),'cash_cny':float(z.cash_cny),'native_flag':bool(z.reserve_breach),'withdrawal_cny':float(z.withdrawal_cny),'unmet_cny':float(z.unmet_withdrawal_cny)} for z in df.itertuples()]
        rows[role]={'account_id':ref['account_id'],'native_flag_days':len(flag),'literal_80000_cash_days':len(literal),
                    'native_flag_cash_range':[] if flag.empty else [float(flag.cash_cny.min()),float(flag.cash_cny.max())],
                    'native_flag_first_last':[] if flag.empty else [str(flag.trade_date.min().date()),str(flag.trade_date.max().date())],
                    'literal_without_flag':records(literal[~literal.reserve_breach]),
                    'all_native_flag_cash_rows':records(flag),'minimum_cash_cny':float(d.cash_cny.min())}
    write_json(OUT/'analysis'/item/'reserve-semantics.json',{'scope':'Original daily_equity; native reserve_breach uses cash < max(0, initial_reserve-monthly_due)-1e-6; initial_reserve=80000. Literal 80000 observation is supplementary, not a replacement qualification metric. Full cash paths retained.', 'roles':rows})
    print(item,{role:{k:z[k] for k in ('native_flag_days','literal_80000_cash_days','minimum_cash_cny')} for role,z in rows.items()},flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)

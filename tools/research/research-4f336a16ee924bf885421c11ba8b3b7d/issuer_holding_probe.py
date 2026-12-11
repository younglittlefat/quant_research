from common import *
from paths import result_path,account_cache
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
import pandas as pd,argparse
def main(item):
    r=read_json(result_path(item));rows={}
    for role,ref in {**r['accounts'],**r['base_accounts']}.items():
        t,_=account_cache(item).load_account(ref['account_id'],ref['identity'],required=True);p=t['positions'];o=t['orders'];z=p[p.position_after.gt(0)&p.market_value.eq(0)]
        if not len(z):continue
        details={}
        for code in sorted(z.ts_code.unique()):
            q=p[p.ts_code.eq(code)&p.position_after.gt(0)];b=o[o.ts_code.eq(code)&o.fill_quantity.gt(0)];zero=z[z.ts_code.eq(code)]
            details[code]={'first_native_buy':None if b.empty else str(b.trade_date.min().date()),'first_native_positive_holding':str(q.trade_date.min().date()),'quantity_at_2022_10_26_vote':float(q.loc[q.trade_date.eq(pd.Timestamp('2022-10-26')),'position_after'].sum()),'quantity_at_2023_02_07_record':float(q.loc[q.trade_date.eq(pd.Timestamp('2023-02-07')),'position_after'].sum()),'quantity_at_2025_04_16_record':float(q.loc[q.trade_date.eq(pd.Timestamp('2025-04-16')),'position_after'].sum()),'zero_code_session_rows':len(zero),'first_zero_date':str(zero.trade_date.min().date()),'last_zero_date':str(zero.trade_date.max().date()),'native_buy_count':len(b),'actual_dissent_vote_application_successor_or_cash_settlement_evidence':False}
        rows[role]={'account_id':ref['account_id'],'zero_code_session_rows':len(z),'distinct_sessions_with_any_zero_mark':int(z.trade_date.nunique()),'codes':details}
    write_json(OUT/'analysis'/item/'issuer-holder-eligibility.json',{'item':item,'original_note_ref':reference(OUT/'analysis'/item/'company-action-note.json'),'affected_accounts':rows,'scope':'Actualbook firstpurchase andnamedrecord/vote dates only; held ondate not proof of dissent/application. No automaticexercise or wealthaddback. Earlier source rights facts retained and bound to these current accounts.'})
    print(item,rows,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)

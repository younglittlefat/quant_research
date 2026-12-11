"""Original-account diagnostics only: quantity slots, source zero marks and cash reserve."""
from study import OUT
from paths import account_cache,result_path
from quant_research.adapters.storage import read_json,write_json
import pandas as pd
import argparse
def main(item):
    r=read_json(result_path(item));cache=account_cache(item);rows={};ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
    for role,ref in {**r['accounts'],**r['base_accounts']}.items():
        t,_=cache.load_account(ref['account_id'],ref['identity'],required=True);po=t['positions'];held=po[po.position_after.gt(0)]
        zero=held[held.market_value.eq(0)];codes=sorted(zero.ts_code.unique());con=po.groupby('ts_code').pnl_contribution_cny.sum();ca=t['corporate_actions']
        actions=ev[ev.ts_code.isin(codes)] if 'ts_code' in ev else ev.iloc[:0]
        rows[role]={'account_id':ref['account_id'],'max_positive_quantity_slots':int(held.groupby('trade_date').ts_code.nunique().max()),'zero_mark_positive_quantity_days':len(zero),'zero_mark_codes':codes,'zero_mark_quantity_rows':zero.head(12).to_dict('records'),'zero_mark_code_net_contributions':con.reindex(codes).to_dict(),'native_corporate_action_evidence':ca[ca.ts_code.isin(codes)].to_dict('records') if len(ca) and 'ts_code' in ca else [],'immutable_source_cash_actions':actions.to_dict('records'),'top5_actual_net_contribution':con.sort_values(ascending=False).head(5).to_dict(),'bottom5_actual_net_contribution':con.sort_values().head(5).to_dict()}
    write_json(OUT/'analysis'/item/'source-diagnostic.json',{'item':item,'roles':rows,'scope':'Existing frozen account entries and immutable admitted cash actions only; positive quantity consumes slots even when mark=0. Missing close/zero native valuation does not establish final legal corporate settlement zero; unknown mapping remains. No deletion/addback/counterfactual accounts.'})
    print(item,'original positive quantity/zero mark source diagnostics saved',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)

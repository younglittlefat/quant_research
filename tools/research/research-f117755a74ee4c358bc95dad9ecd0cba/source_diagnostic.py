"""Read frozen selected source values; no targets or alternate accounts."""
import argparse
from study import *
import numpy as np
def main(item):
    key=policy.KEYS[int(item[-2:])-1];a=adapter();f,ev,cash,same=policy.load(a);q=pd.read_parquet(OUT/'quarter-source.parquet');states=read_json(OUT/'target-preflight.json')[item]['formation_states']['candidate'];rows=[]
    for s in states:
        if s['warmup']:continue
        day=pd.Timestamp(s['formation']);p,_=policy.pool(key,f,day,ev,a,cash,same,q);p=p.set_index('ts_code').loc[s['selected']]
        fields=['end_date','available_at','prior64_balance_fiscal_end','prior64_balance_total_assets','prior64_balance_visible','fin_available','prior_fin_available']+[r+'_raw' for r in ('candidate','control','parent','extra')]
        if key==policy.KEYS[1]:fields+=['fin_c_fr_sale_sg','prior_fin_c_fr_sale_sg','accounts_receiv','prior64_balance_accounts_receiv','credit71_notes_receiv','prior_credit71_notes_receiv','credit71_receiv_financing','prior_credit71_receiv_financing']
        if key==policy.KEYS[2]:fields+=['quarter_end','quarter_current','quarter_prior','quarter_current_available','quarter_prior_available','fin_n_cashflow_act','prior_fin_n_cashflow_act']
        if key==policy.KEYS[3]:fields+=['float_current','float_prior','float_total_share_growth','float_lag_date','total_mv','float_lag_total_mv','close_price','float_lag_close_price']
        for code,z in p.iterrows():rows.append({'formation':s['formation'],'ts_code':code,**z[fields].to_dict()})
    write_json(OUT/'analysis'/item/'source-diagnostic.json',{'item_id':item,'records':rows,'scope':'Frozen selected source values and denominators; repeated issuer/formations, not independent events; no alternate ranking/targets/account or removal-return replay.'})
    print(item,'selected frozen source rows',len(rows),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)

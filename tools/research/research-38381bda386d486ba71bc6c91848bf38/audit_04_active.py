"""FIRE65-04 continuing-account active-window readback; no replay."""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.core.evaluation import metrics
import study_v3 as study

ITEM='FIRE65-04'; OUT=study.OUT; START=pd.Timestamp('2022-07-07')
def main():
    r=read_json(OUT/'campaign/bank_fire_cashflow/items'/ITEM/'result.json')
    store=RunStore(OUT/'campaign/_accounts');refs={**r['accounts'],**r['base_accounts']}
    rows={}
    for role in ('candidate','control','parent','extra','reverse','base:candidate',
                 'candidate_withdrawal','candidate_withdrawal_cost',
                 'control_withdrawal','control_withdrawal_cost'):
        ref=refs[role];book,_=store.load_account(ref['account_id'],ref['identity'],required=True)
        d=book['daily_equity'].copy();d.trade_date=pd.to_datetime(d.trade_date)
        nav=d.nav_cny;dd=nav/nav.cummax()-1;trough=dd.idxmin();peak=nav.loc[:trough].idxmax()
        active=d[d.trade_date.ge(START)]
        rows[role]={'full_peak':str(d.loc[peak,'trade_date'].date()),
                    'full_trough':str(d.loc[trough,'trade_date'].date()),
                    'full_max_drawdown':float(dd.loc[trough]),
                    'full_trough_pre_signal':bool(d.loc[trough,'trade_date']<START),
                    'active_start':str(START.date()),'active_sessions':len(active),
                    'pre_active_nav_cny':float(d[d.trade_date.lt(START)].nav_cny.iloc[-1]),
                    'active_metrics':metrics(active.daily_return)}
    out={'schema':'fire65_04_active_existing_account_v1','run_id':study.RUN,'item_id':ITEM,
         'no_replay':True,'account_scope':'2022-07-07 first execution after 2022-07-06 first non-warmup formation; conditional continuation, not independent or empty-start cohort',
         'rows':rows}
    dest=OUT/'analysis'/ITEM/'active-window.json';assert not dest.exists();write_json(dest,out)
    print(json.dumps({k:{'full':(v['full_peak'],v['full_trough'],v['full_max_drawdown']),
        'active':v['active_metrics']} for k,v in rows.items()},ensure_ascii=False),flush=True)
if __name__=='__main__':main()

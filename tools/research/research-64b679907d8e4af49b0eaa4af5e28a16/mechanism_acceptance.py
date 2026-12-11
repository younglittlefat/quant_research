"""Small receipt of actual post-warmup books, separate from scientific promotion."""
from pathlib import Path
import json,itertools
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,RunStore
from quant_research.continuity import session
ROOT=Path.cwd();RUN='research-64b679907d8e4af49b0eaa4af5e28a16';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
rows=[]
for d in read_json(ART/'expanded-designs.json')['definitions']:
    out=ART/'candidates'/d['item_id']/'evaluation';receipt=pd.read_parquet(out/'receipt-information.parquet');start=pd.Timestamp(receipt.loc[receipt.risk_ready,'formation_date'].iloc[0]);store=RunStore(out/'run');accounts=read_json(out/'accounts.json');role_rows={}
    for key,a in accounts.items():
        if key.startswith('deployed:'):continue
        tables,manifest=store.load_account(a['account_id'],required=True);calendar=pd.DatetimeIndex(tables['daily_equity'].trade_date);delay=2 if key.endswith(':delay') else 1
        execution_start=calendar[calendar.get_loc(start)+delay];hold=tables['holding_ledger'];hold=hold[pd.to_datetime(hold.trade_date)>=execution_start];orders=tables['order_ledger'];orders=orders[pd.to_datetime(orders.signal_date)>=start]
        carriers={}
        for c in ['159915.SZ','159919.SZ','511260.SH','518880.SH']:
            h=hold[hold.ts_code.eq(c)&hold.shares.gt(0)];buy=orders[orders.ts_code.eq(c)&orders.filled_shares.gt(0)]
            carriers[c]={'holding_days_after_new_rule_execution':int(h.trade_date.nunique()),'buy_fills_with_new_rule_signal':len(buy),'mean_weight_after_new_rule_execution':float(h.weight.sum()/len(calendar[calendar>=execution_start]))}
        role_rows[key]={'first_new_rule_signal':str(start.date()),'first_new_rule_execution':str(execution_start.date()),'carriers':carriers,'new_rule_filled_orders':int(orders.filled_shares.ne(0).sum()),'manifest_ref':session.reference(out/'run/accounts'/a['account_id']/'manifest.json')}
    implemented=d['item_id']!='AER220-05'
    if d['item_id'] in ['AER220-01','AER220-03','AER220-04']:
        assert all(all(v['carriers'][c]['buy_fills_with_new_rule_signal']>0 and v['carriers'][c]['holding_days_after_new_rule_execution']>0 for c in ['159915.SZ','159919.SZ','511260.SH','518880.SH']) for k,v in role_rows.items() if k.startswith('information:'))
    if d['item_id']=='AER220-06':assert all(v['carriers']['511260.SH']['buy_fills_with_new_rule_signal']>0 and v['carriers']['511260.SH']['holding_days_after_new_rule_execution']>0 for v in role_rows.values())
    if d['item_id']=='AER220-05':assert all(v['carriers']['511260.SH']['holding_days_after_new_rule_execution']==0 and v['carriers']['511260.SH']['buy_fills_with_new_rule_signal']==0 for k,v in role_rows.items() if k.startswith('information:'))
    if d['item_id']=='AER220-02':assert all(v['new_rule_filled_orders']>0 for v in role_rows.values())
    rows.append({'item_id':d['item_id'],'mechanism_implemented':implemented,'roles':role_rows,'result_ref':session.reference(out/'result.json'),'proof_scope':'Actual post-new-rule holdings and signal-dated fills; excludes all Base warmup. For ensemble/selection compare saved targets and native effectiveness receipt; not a return/power promotion.'})
out=ART/'candidates/AER220-06/evaluation';rec=pd.read_parquet(out/'receipt-information.parquet');source=read_json(ART/'source-check.json')['returns'];r=pd.read_parquet(source['path']).set_index('trade_date');r.index=pd.to_datetime(r.index);condition=[];codes=['159915.SZ','159919.SZ','511260.SH','518880.SH']
for date in rec.loc[rec.rebalance,'formation_date']:
    cov=r.loc[:date,codes].tail(63).cov().to_numpy()
    for size in range(2,5):
        for support in itertools.combinations(range(4),size):condition.append(float(np.linalg.cond(cov[np.ix_(support,support)])))
numerical={'formation_count':int(rec.rebalance.sum()),'support_condition_checks':len(condition),'maximum_condition_number':max(condition),'skipped_condition_gt_1e12':sum(x>1e12 for x in condition),'solver_policy':'Frozen15-support enumeration, singular/cond>1e12 skip; this receipt recomputes conditions from original return input only, not accounts. No skipped condition in observed sample means no covariance support lost for this reason.','input_ref':source,'provider_ref':session.reference(ROOT/'tools/research'/RUN/'provider_minvar.py')}
write_json(REPORT/'candidates/AER220-06/numerical-receipt.json',numerical)
write_json(REPORT/'receipts/economic-mechanism-acceptance.json',{'run_id':RUN,'central_descriptive_candidates':6,'economic_mechanism_candidates':5,'economic_accepted':['AER220-01','AER220-02','AER220-03','AER220-04','AER220-06'],'economic_excluded':{'AER220-05':'Mandatory economic duration concept not implemented after warmup despite legal optional-target accounts; preserved and reviewed, not counted toward five mechanisms.'},'rows':rows,'numerical_receipt_ref':session.reference(REPORT/'candidates/AER220-06/numerical-receipt.json')})
print(json.dumps({'numerical':numerical,'post_warmup_511260':{d['item_id']:{k:v['carriers']['511260.SH'] for k,v in d['roles'].items()} for d in rows if d['item_id'] in ['AER220-05','AER220-06']}},ensure_ascii=False))

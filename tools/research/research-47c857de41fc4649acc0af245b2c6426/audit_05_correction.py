"""Correct 05 trigger accounting from frozen receipt and native targets/books."""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-47c857de41fc4649acc0af245b2c6426'
p=ROOT/'artifacts/research-sessions'/RUN/'candidates/AER222-05/evaluation'
out=ROOT/'reports'/RUN/'candidates/AER222-05/mechanism-audit-correction.json'
accounts=read_json(p/'accounts.json');store=RunStore(p/'run')
receipt=pd.read_parquet(p/'receipt-information.parquet')
trigger=receipt['breakout'].map(lambda x:bool(x) if pd.notna(x) else False)
dates=pd.DatetimeIndex(receipt.loc[trigger,'formation_date'])
assert len(dates)==42
summary={'trigger_signal_days':len(dates),'trigger_by_year':{str(y):int(v) for y,v in trigger.groupby(receipt.formation_date.dt.year).sum().items()},
 'first_trigger_signal':str(dates.min().date()),'rows':{},'prior_audit_ref':session.reference(ROOT/'reports'/RUN/'candidates/AER222-05/mechanism-audit.json')}
for variant,delay in [('normal',1),('cost',1),('delay',2)]:
 tables={}
 for role in ['information','matched']:
  key=role+':'+variant;tables[role],_=store.load_account(accounts[key]['account_id'],required=True)
 targets={role:tables[role]['frozen_targets'].set_index('formation_date') for role in tables}
 t1=targets['information'];t0=targets['matched']
 l1=(t1-t0).abs().sum(axis=1)
 eq=(t1['159915.SZ']-t0['159915.SZ'])
 bond=(t1['511260.SH']-t0['511260.SH'])
 assert int(l1.gt(1e-10).sum())==42
 assert set(l1[l1.gt(1e-10)].index)==set(dates)
 def shares(role,code):
  h=tables[role]['holding_ledger'];v=h[h.ts_code.eq(code)].set_index('trade_date').shares
  return v.reindex(t1.index).fillna(0)
 equity_diff=shares('information','159915.SZ')-shares('matched','159915.SZ')
 bond_diff=shares('information','511260.SH')-shares('matched','511260.SH')
 hdiff=equity_diff.abs()+bond_diff.abs()
 day=tables['information']['daily_equity'].set_index('trade_date')
 other=tables['matched']['daily_equity'].set_index('trade_date')
 nav=(day.nav_cny-other.nav_cny)
 cash=(day.cash_weight-other.cash_weight)
 first=pd.Timestamp(dates.min());cal=pd.DatetimeIndex(day.index);execution=cal[cal.get_loc(first)+delay]
 records=[]
 for date in eq[eq.gt(.01)].index:
  trade=cal[cal.get_loc(pd.Timestamp(date))+delay]
  item={'signal_date':str(pd.Timestamp(date).date()),'aligned_execution_date':str(trade.date()),
   'candidate_equity_target':float(t1.loc[date,'159915.SZ']),
   'control_equity_target':float(t0.loc[date,'159915.SZ'])}
  for role in ['information','matched']:
   orders=tables[role]['order_ledger']
   buys=orders[(pd.to_datetime(orders.signal_date)==date)&orders.ts_code.eq('159915.SZ')&orders.filled_shares.gt(0)]
   item[role+'_buy_shares']=int(buys.filled_shares.sum())
   item[role+'_aligned_holding_shares']=int(shares(role,'159915.SZ').loc[trade])
  records.append(item)
 row={'trigger_days':len(dates),'all_vector_different_days':int(l1.gt(1e-10).sum()),
  'equity_target_increment_over_1pp_days':int(eq.gt(.01).sum()),
  'bond_target_decrement_over_1pp_days':int(bond.lt(-.01).sum()),
  'first_target_vector_difference':str(l1[l1.gt(1e-10)].index.min().date()),
  'first_aligned_execution':str(execution.date()),
  'first_native_holding_difference':str(hdiff[hdiff.gt(0)].index.min().date()),
  'first_nav_difference_over_1cent':str(nav[nav.abs().gt(.01)].index.min().date()),
  'normal_or_stress_first_nav_difference_cny':float(nav[nav.abs().gt(.01)].iloc[0]),
  'holding_gap_days':int(hdiff.gt(0).sum()),
  'equity_share_gap_days':int(equity_diff.ne(0).sum()),
  'bond_share_gap_days':int(bond_diff.ne(0).sum()),
  'mean_cash_gap_pp':float(cash.mean()*100),
  'bonus_equity_signal_records':records,
  'candidate_manifest_ref':session.reference(p/'run/accounts'/accounts['information:'+variant]['account_id']/'manifest.json'),
  'control_manifest_ref':session.reference(p/'run/accounts'/accounts['matched:'+variant]['account_id']/'manifest.json')}
 summary['rows'][variant]=row
summary['corrected_interpretation']='42 actual raw breakout signals (17 in 2022,25 in 2023) changed the frozen target vector. The independent Base covariance cap usually converted the nominal equity bonus into lower bond target and higher cash; only two signals retained >1pp equity target increment. Native holdings and NAV first diverged in 2022, so the previous two-date wording was incomplete. No account, target or registered trial was changed.'
write_json(out,summary)
print(json.dumps({k:{x:v[x] for x in ['trigger_days','all_vector_different_days','equity_target_increment_over_1pp_days','bond_target_decrement_over_1pp_days','first_target_vector_difference','first_native_holding_difference','first_nav_difference_over_1cent','holding_gap_days','equity_share_gap_days','bond_share_gap_days']} for k,v in summary['rows'].items()},ensure_ascii=False))

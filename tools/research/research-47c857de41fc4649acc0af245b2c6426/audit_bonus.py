"""Native bonus execution audit for the two frozen breakout signal dates."""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-47c857de41fc4649acc0af245b2c6426'
p=ROOT/'artifacts/research-sessions'/RUN/'candidates/AER222-05/evaluation'
out=ROOT/'reports'/RUN/'candidates/AER222-05/mechanism-audit.json'
accounts=read_json(p/'accounts.json');store=RunStore(p/'run');rows={}
for variant,delay in [('normal',1),('cost',1),('delay',2)]:
 tables={}
 for role in ['information','matched']:
  key=role+':'+variant;tables[role],_=store.load_account(accounts[key]['account_id'],required=True)
 t1=tables['information']['frozen_targets'].set_index('formation_date')
 t0=tables['matched']['frozen_targets'].set_index('formation_date')
 signals=list(t1.index[(t1['159915.SZ']-t0['159915.SZ'])>0.01])
 cal=pd.DatetimeIndex(tables['information']['daily_equity'].trade_date)
 records=[]
 for signal in signals:
  trade=cal[cal.get_loc(pd.Timestamp(signal))+delay]
  item={'signal_date':str(pd.Timestamp(signal).date()),'aligned_execution_date':str(trade.date()),
   'candidate_target':float(t1.loc[signal,'159915.SZ']),'control_target':float(t0.loc[signal,'159915.SZ'])}
  for role in ['information','matched']:
   o=tables[role]['order_ledger']
   buys=o[(pd.to_datetime(o.signal_date)==signal)&o.ts_code.eq('159915.SZ')&o.filled_shares.gt(0)]
   h=tables[role]['holding_ledger']
   held=h[(pd.to_datetime(h.trade_date)==trade)&h.ts_code.eq('159915.SZ')]
   item[role+'_new_signal_buy_shares']=int(buys.filled_shares.sum())
   item[role+'_aligned_holding_shares']=int(held.shares.sum())
  records.append(item)
 assert len(signals)==2 and any(x['information_aligned_holding_shares']>x['matched_aligned_holding_shares'] for x in records)
 rows[variant]={'bonus_signal_days':len(signals),'records':records,
  'candidate_account_ref':session.reference(p/'run/accounts'/accounts['information:'+variant]['account_id']/'manifest.json'),
  'control_account_ref':session.reference(p/'run/accounts'/accounts['matched:'+variant]['account_id']/'manifest.json')}
write_json(out,{'question':'Did the incremental breakout sleeve actually enter the native account?','rows':rows,
 'conclusion':'Yes, but only two frozen equity target bonus dates; the observed increment is sparse and cannot turn daily risk-cap event counts into independent signal evidence.'})
print(json.dumps({k:[(x['signal_date'],x['information_new_signal_buy_shares'],x['matched_new_signal_buy_shares'],x['information_aligned_holding_shares']-x['matched_aligned_holding_shares']) for x in v['records']] for k,v in rows.items()},ensure_ascii=False))

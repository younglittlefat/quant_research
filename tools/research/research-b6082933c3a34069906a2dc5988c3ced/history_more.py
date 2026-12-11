from operations import *
import numpy as np,pandas as pd
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('history_and_source_validation'):
 for i,q in enumerate(['dual momentum','bond momentum','signed amount','turn of month','calendar effect'],10):
  p=ART/'history'/('query-'+str(i)+'.json');r=dispatch(SimpleNamespace(action='search',query=q,lane=LANE,run=None,limit=8,out=None));write_json(p,r);print(json.dumps({'query':q,'legacy':[(v['run_id'],v['evidence']) for v in r['legacy']['matches']],'continuous':[(v['trial_id'],v['mechanism']) for v in r['continuous']['matches']]},ensure_ascii=False),flush=True)
 m=read_json(ART/'contract.json');s=read_json(ART/'source-check.json');codes=['159915.SZ','159919.SZ','511010.SH','511260.SH','518880.SH']
 r=pd.read_parquet(s['returns']['path']).set_index('trade_date').loc['2021-07-01':'2023-12-29'];o=pd.read_parquet(s['observed']['path']).set_index('trade_date').reindex(r.index)
 q=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']).table('etf_quotes');q=q[q.ts_code.isin(codes)&q.trade_date.between('2021-07-01','2023-12-29')]
 a=q.pivot(index='trade_date',columns='ts_code',values='raw_amount').reindex(r.index)
 ready=o[codes].fillna(False).rolling(63,min_periods=63).sum().eq(63).all(axis=1)
 receipt={'units':{'returns':'decimal total-return/session','raw_amount':'thousand CNY','prices':'CNY/share; lot100shares'},'formation':'only information through T close; raw open T+1/T+2','cohort':['2021-07-01','2023-12-29'],'sessions':len(r),'codes':codes,'first_complete_63':str(ready[ready].index[0]),'missing_returns':r[codes].isna().sum().to_dict(),'unobserved':(~o[codes].fillna(False)).sum().to_dict(),'amount_missing':a.isna().sum().to_dict(),'amount_nonpositive':a.le(0).sum().to_dict(),'return_window_min':str(r.index.min()),'candidate_targets_computed':False,'candidate_returns_computed':False,'calendar':'official calendar already in Base; last/first sessions selected from actual cohort calendar month groups, never from price outcomes'}
 write_json(ART/'input-window-audit.json',receipt);print(json.dumps(receipt,ensure_ascii=False))

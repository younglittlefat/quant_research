from pathlib import Path
import json, shutil
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, Snapshot, file_hash
from quant_research.adapters.central import CentralStore
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT=Path.cwd(); RUN='research-64b679907d8e4af49b0eaa4af5e28a16'
ART=ROOT/'artifacts/research-sessions'/RUN
CARRIERS=['159915.SZ','159919.SZ','511260.SH','518880.SH']
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('input_window_and_history_validation'):
    m=read_json(ART/'contract.json');s=read_json(ART/'source-check.json')
    r=pd.read_parquet(s['returns']['path']).set_index('trade_date');r.index=pd.to_datetime(r.index)
    o=pd.read_parquet(s['observed']['path']).set_index('trade_date');o.index=pd.to_datetime(o.index)
    q=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']).table('etf_quotes')
    q.trade_date=pd.to_datetime(q.trade_date)
    window=r.loc['2021-07-01':'2023-12-29'];obs=o.reindex(window.index)
    ready=obs[CARRIERS].fillna(False).rolling(63,min_periods=63).sum().eq(63).all(axis=1)
    valid=q[q.ts_code.isin(CARRIERS)&q.trade_date.between('2021-07-01','2023-12-29')]
    assert set(CARRIERS)<=set(m['constraints']['assets']) and len(window)==609
    audit={'run_id':RUN,'return_units':'decimal total return per trading session','raw_amount_units':'thousand CNY; adapter multiplies by1000 for ADV','formation':'T close by23:59; T+1/T+2 first print execution; no future rows in signals',
      'window':['2021-07-01','2023-12-29'],'sessions':len(window),'first_complete_63_observation_date':str(ready[ready].index[0].date()),'ready_sessions':int(ready.sum()),
      'missing_returns':{c:int(window[c].isna().sum()) for c in CARRIERS},'unobserved_components':{c:int((~obs[c].fillna(False)).sum()) for c in CARRIERS},
      'nonpositive_raw_amount':int((valid.raw_amount<=0).sum()),'raw_quotes_rows':len(valid),'candidate_returns_computed':False,
      'prewindow_history':'Input begins with cohort. Until63 complete observations both roles fallback to actual Base; no backfilled warmup.',
      'effective_events_unit':'formation-close source observations;609 source dates are not independent target/fill interventions. Original evaluation determines actual activity and power.'}
    write_json(ART/'input-window-audit.json',audit)
    old=read_json(ROOT/'reports/research-7ec7c15ba1d446e998a0b04316d757be/receipts/support-archive.json')
    source=l.store.resolve(old['bundle']['sha256']);manifest=read_json(source)
    names=[name for name in manifest['files'] if '/history/original' in name]
    originals=[]
    for i,name in enumerate(names):
        v=manifest['files'][name];dest=ART/'history'/('original-219-'+str(i)+'.json');dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(l.store.resolve(v['sha256']),dest);assert file_hash(dest)==v['sha256']
        originals.append({'original_member':name,'ref':session.reference(dest)})
    write_json(ART/'history/originals-index.json',originals)
    print(json.dumps(audit,ensure_ascii=False));print(json.dumps(originals,ensure_ascii=False))

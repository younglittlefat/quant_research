from common import *
import json,shutil,pandas as pd,numpy as np
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot
from quant_research.continuity.execution import prepare
from quant_research.core.admission import DecisionClock
l=MySQLResearchLedger(LANE,workspace=ROOT);clock=DecisionClock();store=CentralStore();m=read_json(ART/'contract.json');snap=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root'])
with session.session_scope(l) as timer,timer.stage('precise_source_units_common_dates_and_pmi_readiness'):
 q=pd.read_parquet(ART/'restored-originals/snapshot-etf-quotes.parquet');q.trade_date=pd.to_datetime(q.trade_date);b=pd.read_parquet(ART/'actual-base-targets.parquet');idx=b.index;units=[]
 for code in ['159919.SZ','510300.SH']:
  v=next(x for x in snap.manifest['entries']['etf_quotes']['source_reference']['source_bindings'] if x['path'].replace('\\','/').endswith('/canonical_after/'+code+'.json'));dest=ART/'restored-originals'/('canonical-'+code+'.json');shutil.copyfile(store.resolve(v['sha256']),dest);assert file_hash(dest)==v['sha256'];raw=read_json(dest);print('CANONICAL',code,list(raw) if isinstance(raw,dict) else 'list',str(raw)[:850]);units.append({'code':code,'original_ref':v,'restored_ref':ref(dest)})
 print('SHARE_CONTRACT',json.dumps(snap.manifest['entries']['shares']['source_reference']['contract'],ensure_ascii=False))
 request={'lane':LANE,'mandate':m,'window':{'start':'2021-07-01','end':'2023-12-29'},'constraints':m['constraints'],'execution':m['execution'],'require_dependency_modules':True}
 with Snapshot.reuse_scope():p=prepare(m['benchmarks']['deployed'],request,ROOT,role='deployed')
 merged={c:{'rows':int(np.isfinite(p['adapter'].quotes['close'][c]).sum()),'positive_volume_days':int(p['adapter'].quotes['volume'][c].gt(0).sum()),'lot_close_min':float(p['adapter'].quotes['close'][c].min()*100),'lot_close_max':float(p['adapter'].quotes['close'][c].max()*100)} for c in ['510300.SH','510500.SH','512100.SH','510880.SH','515000.SH']}
 shares=pd.read_parquet(ART/'restored-originals/shares.parquet');shares.trade_date=pd.to_datetime(shares.trade_date);shares.available_at=clock.publications(shares.available_at);rows=[]
 for d in idx:
  zs={c:shares.loc[shares.ts_code.eq(c)&shares.trade_date.le(d)&shares.available_at.le(clock.at(pd.DatetimeIndex([d]))[0])].sort_values(['trade_date','available_at']).drop_duplicates('trade_date',keep='last').set_index('trade_date') for c in ['159919.SZ','510300.SH']}
  ds=zs['159919.SZ'].index.intersection(zs['510300.SH'].index)
  for c in zs:ds=ds.intersection(q.loc[q.ts_code.eq(c)&q.raw_volume.gt(0)&np.isfinite(q.raw_volume),'trade_date'])
  ds=ds.sort_values()[-20:];valid=len(ds)==20;parts={}
  for c,z in zs.items():
   if len(ds):
    last=z.loc[ds[-1]];age=(d-ds[-1]).days;pubage=(clock.at(pd.DatetimeIndex([d]))[0]-last.available_at).total_seconds()/86400;valid=valid and 0<=age<=10 and 0<=pubage<=10 and np.isfinite(z.loc[ds,'total_share']).all() and z.loc[ds,'total_share'].gt(0).all();parts[c]={'underlying':str(ds[-1].date()),'publication':str(last.available_at),'underlying_age_days':age,'publication_age_days':pubage}
  rows.append({'date':str(d.date()),'valid':bool(valid),'common_days':len(ds),'first_underlying':str(ds[0].date()) if len(ds) else None,'parts':parts})
 write_json(ART/'common-share20-source-clock-v2.json',rows)
 pmi=pd.read_parquet(ART/'restored-originals/pmi_initial.parquet');pmi.available_at=clock.publications(pmi.available_at);pmi.release_at=clock.publications(pmi.release_at);pr=[]
 for d in idx:
  z=pmi.loc[pmi.available_at.le(clock.at(pd.DatetimeIndex([d]))[0])].sort_values('month').drop_duplicates('month',keep='first').tail(2);months=[pd.Period(str(x),freq='M') for x in z.month];valid=len(z)==2 and months[-1].ordinal-months[-2].ordinal==1 and np.isfinite(z.pmi).all() and 0<=(clock.at(pd.DatetimeIndex([d]))[0]-z.available_at.iloc[-1]).total_seconds()<=100*86400
  pr.append({'date':str(d.date()),'valid':bool(valid),'months':z.month.astype(str).tolist(),'latest_release_at':str(z.release_at.iloc[-1]) if len(z) else None,'latest_available_at':str(z.available_at.iloc[-1]) if len(z) else None})
 write_json(ART/'pmi-two-month-source-clock-v2.json',pr)
 a=read_json(snap.root/snap.manifest['entries']['actions_share_actions']['file']);a=a.get('events',[]) if isinstance(a,dict) else a
 result={'previous_ref':ref(ART/'draft-source-audit.json'),'unit_originals':units,'share_source_contract':snap.manifest['entries']['shares']['source_reference']['contract'],'base_quote_merged':merged,'shared20_valid_days':sum(x['valid'] for x in rows),'shared20_first':next((x['date'] for x in rows if x['valid']),None),'shared20_ref':ref(ART/'common-share20-source-clock-v2.json'),'pmi_two_consecutive_months_valid_days':sum(x['valid'] for x in pr),'pmi_first':next((x['date'] for x in pr if x['valid']),None),'pmi_ref':ref(ART/'pmi-two-month-source-clock-v2.json'),'pair_share_actions_in_cohort':[e for e in a if e['ts_code'] in ['159919.SZ','510300.SH'] and pd.Timestamp(e['effective_date'])<=idx[-1]],'official_unit_documentation':{'fund_daily':'https://tushare.pro/document/2?doc_id=127','index_dailybasic':'https://tushare.pro/document/2?doc_id=128'},'candidate_targets_or_returns_computed':False}
 write_json(ART/'precise-source-audit-v2.json',result);print(json.dumps({'ref':ref(ART/'precise-source-audit-v2.json'),'merged':merged,'common20days':result['shared20_valid_days'],'pmi2months':result['pmi_two_consecutive_months_valid_days']},ensure_ascii=False))

from common import *
import pandas as pd,numpy as np,json
from quant_research.adapters.storage import Snapshot
from quant_research.core.admission import DecisionClock
l=MySQLResearchLedger(LANE,workspace=ROOT);clock=DecisionClock();m=read_json(ART/'contract.json');snap=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root'])
with session.session_scope(l) as timer,timer.stage('source_capability_before_candidate_design'):
 current=read_json(ART/'current-nonprice-sources.json');rows={};dates=pd.date_range('2021-07-01','2023-12-29',freq='B')
 for name,codes,fields in [('valuation',['000300.SH','000905.SH'],['pe_ttm']),('shares',['510300.SH','159919.SZ'],['nav']),('treasury',[None],['y10_real']),('fx',['USDCNH.FXCM'],['mid_close'])]:
  x=snap.table(name).copy();x.available_at=clock.publications(x.available_at)
  for code in codes:
   z=x if code is None else x.loc[x.ts_code.eq(code)];z=z.sort_values('available_at');hist=z.loc[z.available_at<=clock.at(pd.DatetimeIndex(['2021-07-01']))[0]]
   rows[name+':'+str(code)]={'rows':len(z),'historical_publications_at_first_cohort_close':len(hist),'distinct_underlying_dates':int(z.trade_date.nunique()),'available_at_causal':True,'min_publication':str(z.available_at.min()),'max_publication':str(z.available_at.max()),'fields':{f:{'min':float(z[f].min()),'max':float(z[f].max()),'missing':int(z[f].isna().sum()),'positive':int(z[f].gt(0).sum())} for f in fields},'latest_at_cohort_start':hist.tail(1).astype(str).to_dict('records')}
 actions=snap.table('actions_share_actions') if False else read_json(snap.root/'actions_share_actions.json');actions=[x for x in actions if x['ts_code'] in ['510300.SH','159919.SZ','159922.SZ']]
 write_json(ART/'selected-source-capability.json',{'source_refs':{k:current['entries'][k]['ref'] for k in ('valuation','shares','treasury','fx')},'rows':rows,'selected_share_actions':actions,'snapshot_ref':ref(ART/'current-snapshot-manifest.json'),'formation_cutoff':'23:59 Asia/Shanghai; available_at aware and <= cutoff;10calendar-day max age, same-day local T-close quote','units':{'pe_ttm':'dimensionless current-provider trailingPE','nav':'CNY/share for underlying trade_date, available later; no newNAV file','y10_real':'annual percent yield; differences in percentage points','mid_close':'CNH per USD; positive logchange means CNH depreciation'},'pit_first_vintage_certified':False,'price_depth_certified':False,'candidate_targets_or_returns_computed':False})
 print(json.dumps({'ref':ref(ART/'selected-source-capability.json'),'rows':rows,'actions':actions},ensure_ascii=False))

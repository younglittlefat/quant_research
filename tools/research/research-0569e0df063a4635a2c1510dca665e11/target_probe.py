from study import *
l=ledger()
with session.session_scope(l) as timer,timer.stage('frozen_candidate_source_probe'):
 a=adapter(checks=False);out={}
 for r in CANDIDATES:
  t,d=a.targets(r['key'],1);trace=d['trace'];qualified=trace.loc[trace.score.notna()]
  out[r['item_id']]={'formula':r['formula'],'score_count':int(trace.score.notna().sum()),'missing_neutral':int(trace.score.isna().sum()),'formation_count':len(d['receipt']),'qualified_formations':int(d['receipt'].source_qualified.gt(0).sum()),'minimum_observed_names_per_formation':int(d['receipt'].source_qualified.min()),'native_preflight':a.preflight(t,d),'signal_first':str(trace.signal_date.min()),'signal_last':str(trace.signal_date.max()),'positive_targets':int(t.target_weight.gt(0).sum()),'no_named_required_instrument_reason':a.research_policy['required_instruments_reason'],'returns_computed':False}
  if r['key']=='annual_profitability_level':
   out[r['item_id']]['vintage_limitation']='Current provider annual report versions; first-publication correction chain unavailable. Announcement lag/550-day age respected, not independently certified initial-release data.'
 write_json(ART/'candidate-input-probe.json',out);print(json.dumps(out,ensure_ascii=False))

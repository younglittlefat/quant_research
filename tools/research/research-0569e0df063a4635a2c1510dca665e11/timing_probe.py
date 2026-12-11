from study_v2 import *
from quant_research.adapters.storage import Snapshot
s=Snapshot(SNAP/'fsta');f=s.table('financial_indicator').copy();raw=s.table('raw_daily');cal=pd.DatetimeIndex(sorted(pd.to_datetime(raw.trade_date).unique()))
for c in ['ann_date','end_date']:f[c]=pd.to_datetime(f[c],format='%Y%m%d',errors='coerce')
f=f[f.end_date.dt.month.eq(12)&f.end_date.dt.day.eq(31)&f.ann_date.notna()].copy()
f['available_at']=f.ann_date.map(lambda d:cal[cal.searchsorted(d,side='right')] if cal.searchsorted(d,side='right')<len(cal) else pd.NaT)
groups={c:g for c,g in f.groupby('ts_code')};base=s.table('base_targets').copy();base.formation_date=pd.to_datetime(base.formation_date);base=base[base.formation_date<pd.Timestamp('2026-06-08')]
used=[]
for day,code in zip(base.formation_date,base.ts_code):
 g=groups.get(code)
 if g is None:continue
 visible=g[g.available_at.le(day)].sort_values(['end_date','ann_date']).drop_duplicates('end_date',keep='last')
 if visible.empty:continue
 r=visible.iloc[-1];age=(day-r.end_date).days
 if age>550:continue
 value=pd.to_numeric(r.roe,errors='coerce')
 used.append({'formation_date':day,'ts_code':code,'age':age,'available':r.available_at,'value':value})
u=pd.DataFrame(used);finite=np.isfinite(u.value)
out={'observed_selected_records':len(u),'finite_used_scores':int(finite.sum()),'missing_scores_neutral':int(u.value.isna().sum()),'negative_age_records':int(u.age.lt(0).sum()),'available_after_formation':int(u.available.gt(u.formation_date).sum()),'nonfinite_nonmissing':int((~finite&u.value.notna()).sum()),'minimum_age':int(u.age.min()),'maximum_age':int(u.age.max()),'peer_definition':'PIT subindustry equal-weight return includes the instrument itself, identical to direct residual_variance parent; not leave-one-out','dividend_filter_weight_semantics':'Zero score for negative126-session price trend, then original rank tilt within subindustry; does not zero target weight or liquidate holdings; missing scores rank-neutral.','returns_computed':False,'source_ref':ref(SNAP/'fsta/manifest.json')}
assert out['negative_age_records']==out['available_after_formation']==out['nonfinite_nonmissing']==0
write_json(ART/'source-timing-check.json',out);print(json.dumps(out,ensure_ascii=False))

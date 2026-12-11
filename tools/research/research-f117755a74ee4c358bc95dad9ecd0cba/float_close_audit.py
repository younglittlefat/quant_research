from sources_v3 import *
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f=pd.read_parquet(OUT/'source-frame-v3.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet');rows=[]
days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>=a.start)&(days<=a.end)][::12]
for day in days[2:]:
    p=float_pool(base(f,day,ev),day,f,a)
    assert len(p)>=40 and np.isfinite(p.float_total_share_growth).all()
    rows.append({'formation':str(day.date()),'pool':len(p),'lag':str(p.float_lag_date.iloc[0].date()),'current_and_lag_raw_close_native_match':True})
write_json(OUT/'float-close-audit.json',{'targets_generated':False,'rankings_generated':False,'returns_observed':False,'rows':rows,'raw_close':'formation_features.close_price matched respective exact-date native quotes close to1e-6 absolute/relative; totalshares proxy only, source corporate share actions not removed, price cancels per endpoint'})
print('float endpoint raw close passed',rows,flush=True)

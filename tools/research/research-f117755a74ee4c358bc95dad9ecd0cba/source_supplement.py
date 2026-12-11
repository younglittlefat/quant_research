"""Additional source-only provenance, duplicate and numerical audit."""
from sources_v2 import *
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.adapters.storage import read_json,file_hash
from quant_research.continuity.session import reference
import shutil
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));s=a.context.snapshot('stocks')
f=pd.read_parquet(OUT/'source-frame-v3.parquet');original=s.table('formation_features').copy()
original.trade_date=pd.to_datetime(original.trade_date);original.formation_date=pd.to_datetime(original.formation_date)
assert original.trade_date.eq(original.formation_date).all()
joined=f[['ts_code','formation_date','circ_mv','total_mv']].merge(original[['ts_code','formation_date','circ_mv','total_mv']],on=['ts_code','formation_date'],suffixes=('_used','_raw'),validate='one_to_one')
for c in ('circ_mv','total_mv'):assert np.allclose(joined[c+'_used'],joined[c+'_raw'],equal_nan=True,rtol=0,atol=0)
refs=read_json(Path('D:/bt_shared_data/research_cache/equity_market_neutral/emn52_data_native_v2/stock_panel_cache_refs.json'))
selected=original[['ts_code','trade_date','circ_mv','total_mv']].copy();proof=[]
for ref in refs:
    path=Path(ref['data_path']);z=pd.read_parquet(path) if path.suffix=='.parquet' else pd.read_pickle(path)
    z.trade_date=pd.to_datetime(z.trade_date);m=selected.merge(z[['ts_code','trade_date','circ_mv','total_mv']],on=['ts_code','trade_date'],suffixes=('_feature','_panel'),validate='one_to_one')
    for c in ('circ_mv','total_mv'):assert np.allclose(m[c+'_feature'],m[c+'_panel'],equal_nan=True,rtol=0,atol=0)
    if len(m):proof.append({'path':str(path),'sha256':file_hash(path),'matched_rows':len(m),'source_kind':ref.get('source_kind'),'manifest_ref':reference(Path(ref['manifest_path']))})
assert sum(x['matched_rows'] for x in proof)==len(selected)
dups=[]
for table,fields in [('cashflow',['n_cashflow_act']),('balance_detail',['total_assets','accounts_receiv','notes_receiv','receiv_financing'])]:
    z=s.table(table).copy();z=z[z.report_type.astype(str).eq('1')].copy()
    for c in ('ann_date','f_ann_date','end_date'):z[c]=pd.to_datetime(z[c],errors='coerce')
    z['visible']=z[['ann_date','f_ann_date']].max(axis=1);keys=['ts_code','end_date','visible','update_flag']
    tied=z[z.duplicated(keys,keep=False)].copy();different=0
    for _,g in tied.groupby(keys,dropna=False):
        if len(g[fields].drop_duplicates())>1:different+=1
    assert different==0,(table,different)
    dups.append({'table':table,'tied_rows':len(tied),'different_numeric_groups':different,'fields':fields,'flags':sorted(z.update_flag.dropna().astype(str).unique())})
dest=OUT/'source-provenance';dest.mkdir(exist_ok=True)
code=[]
for path in [Path('D:/git/backtesting/scripts/research/common/panel_cache.py'),Path('D:/git/backtesting/scripts/research/common/materialized_stock_panel.py'),Path('D:/git/backtesting/scripts/research/equity_market_neutral/emn52_data_native_features.py')]:
    target=dest/path.name;shutil.copy2(path,target);code.append(reference(target))
days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>=a.start)&(days<=a.end)][::12]
ev=pd.read_parquet(OUT/'source-actions-v1.parquet');cash,same=amount(a);rows=[]
for day in days:
    p=base(f,day,ev);idx,js,v,gap,intra,r=old.prior._history(a.market,p,day,120,old.prior._exclusions(ev));A=cash[np.ix_(idx,js)];v&=np.isfinite(A)&(A>0)&same[np.ix_(idx,js)];pairs=v[1:]&v[:-1];la=np.log(np.where(v,A,np.nan));loss=np.maximum(-r,0)
    keep=(v.sum(0)>=90)&(pairs.sum(0)>=60)
    for arr in (la,r,np.where(pairs,la[:-1],np.nan),np.where(pairs,la[1:],np.nan)):keep&=np.nanstd(arr,axis=0)>0
    keep05=keep.copy()
    for arr in (np.where(pairs,loss[:-1],np.nan),np.where(pairs,loss[1:],np.nan)):keep05&=np.nanstd(arr,axis=0)>0
    lag=a.market.calendar[a.market.day_index[day]-120];prev=f[f.formation_date.eq(lag)][['ts_code','circ_mv','total_mv']].rename(columns={'circ_mv':'lag_circ','total_mv':'lag_total'});z=p.merge(prev,on='ts_code',validate='one_to_one')
    z=z[z[['circ_mv','total_mv','lag_circ','lag_total']].gt(0).all(axis=1)].copy();x=z.circ_mv/z.total_mv-z.lag_circ/z.lag_total
    rows.append({'formation':str(day.date()),'01_correlations_common':int(keep.sum()),'05_correlations_common':int(keep05.sum()),'01_extra_downside_filter_would_remove':int((keep&~keep05).sum()),'float_endpoint_rows':len(z),'float_abs_change_le_1e_6':int(x.abs().le(1e-6).sum()),'float_change_quantized_nonzero_1e_5':int(np.rint(x/1e-5).astype(int).ne(0).sum())})
write_json(OUT/'source-supplement.json',{'run_id':RUN,'targets_generated':False,'rankings_generated':False,'returns_observed':False,'same_date_all_rows':True,'source_panel_equality':proof,'joined_rows':len(joined),'original_formation_rows':len(selected),'source_code_refs':code,'duplicate_checks':dups,'different_numeric_values_samekey_groups':0,'rows':rows,'units':{'circ_mv':'10,000 CNY circulating market cap; not free-float','total_mv':'10,000 CNY total market cap','primary_spec':'https://tushare.pro/document/2?doc_id=32'},'float_frozen_precision_proposal':'fraction and fraction-change each rounded to nearest 1e-5 (0.001 percentage points) with numpy.rint; no nonzero eligibility gate; same quantized raw score residualized then code tie-break; zero-change names remain; numerical coarsening is not source-precision certificate','source_sql_provenance':'archived panel_cache.py reads b.total_mv,b.circ_mv from stock_daily_basic b joining instrument_daily by identical ts_code and trade_date; actual materialized cache and feature value/date parity checked, no forward fill invoked here'})
print('source supplement passed',rows,flush=True)

"""Verify actual price lookbacks of frozen selected inputs, without account returns."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import write_json,file_hash
from quant_research.lanes.adapters import Context
from study import OUT,ROOT,SNAPSHOTS

source=Path('D:/bt_shared_data/research_cache/equity_market_neutral/emn52_data_native_v2')
refs=json.loads((source/'stock_panel_cache_refs.json').read_text(encoding='utf-8'))
targets=pd.concat([pd.read_parquet(p).assign(role_file=p.name) for p in OUT.glob('*-targets.parquet')],ignore_index=True)
targets=targets[~targets.ts_code.isin(['511010.SH','511260.SH'])]
codes=set(targets.ts_code);chunks=[];files=[]
for ref in refs:
    if ref['materialized_coverage']['min_trade_date']>'20251231':continue
    p=Path(ref['data_path']);q=pd.read_pickle(p) if p.suffix=='.pkl' else pd.read_parquet(p)
    assert len(q)==ref['row_count'];q=q[q.ts_code.isin(codes)][['ts_code','trade_date','adjusted_close','amount']].copy()
    chunks.append(q);files.append({'path':str(p),'sha256':file_hash(p),'original_rows':ref['row_count'],'selected_rows':len(q)})
panel=pd.concat(chunks,ignore_index=True);panel.trade_date=pd.to_datetime(panel.trade_date)
for col in ['adjusted_close','amount']:panel[col]=pd.to_numeric(panel[col],errors='coerce')
p=panel.pivot(index='trade_date',columns='ts_code',values='adjusted_close').sort_index();amount=panel.pivot(index='trade_date',columns='ts_code',values='amount').sort_index()*1000
r=p.pct_change(fill_method=None)
calc={'momentum':p.shift(20)/p.shift(120)-1,'lottery':-r.rolling(20,min_periods=16).max(),
      'liquidity_premium':(r.abs()/amount.where(amount>0)).rolling(60,min_periods=50).mean()}
counts={'lottery':r.rolling(20,min_periods=1).count(),'liquidity_premium':(r.abs()/amount.where(amount>0)).rolling(60,min_periods=1).count()}
raw=Context(SNAPSHOTS,initial_cash=1e6).snapshot('stocks').table('formation_features').copy();raw.formation_date=pd.to_datetime(raw.formation_date)
unique=targets[['formation_date','ts_code']].drop_duplicates().merge(raw,on=['formation_date','ts_code'],validate='one_to_one')
checks={}
for field in calc:
    expected=[];observed=[];window_counts=[]
    for row in unique.itertuples():
        expected.append(getattr(row,field));observed.append(calc[field].at[row.formation_date,row.ts_code])
        if field in counts:window_counts.append(counts[field].at[row.formation_date,row.ts_code])
    aa=np.asarray(expected,float);bb=np.asarray(observed,float);valid=np.isfinite(aa)
    assert np.isfinite(bb[valid]).all(),field
    assert np.allclose(aa[valid],bb[valid],rtol=1e-8,atol=1e-13),(field,float(np.nanmax(abs(aa-bb))))
    checks[field]={'rows_checked':int(valid.sum()),'source_missing_rows':int((~valid).sum()),'max_absolute_error':float(np.nanmax(abs(aa-bb))),
      'actual_window_observations_min':int(np.min(np.asarray(window_counts)[valid])) if window_counts else 'actual t-20 and t-120 endpoints finite on all admitted rows',
      'window_sessions':20 if field=='lottery' else 60 if field=='liquidity_premium' else 120}
code=ROOT/'reports/research-92f234c3451648efa72bbf0583fe06df/receipts/source-feature-definition.py'
assert file_hash(code)=='acbfa193527ccc4a7f8cc0f87b6cd203a5000b2614f24961725a281f403d1fae'
write_json(OUT/'source-window-proof.json',{'source_code':{'path':str(code),'sha256':file_hash(code)},'source_panel_files':files,'checks':checks,
 'scope':'selected candidate and control raw price input lookbacks, all unique source rows; original min16/20 and min50/60 accepted, no implicit fill; not strategy returns or PIT certification'})
print(json.dumps(checks,ensure_ascii=False),flush=True)

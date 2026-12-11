"""Verify FIRE54-05 formation momentum against raw adjusted close endpoints."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import file_hash, write_json
from study_v2 import OUT, ROOT, SNAPSHOTS, BONDS, adapter

source=Path('D:/bt_shared_data/research_cache/equity_market_neutral/emn52_data_native_v2')
refs=json.loads((source/'stock_panel_cache_refs.json').read_text(encoding='utf-8'))
a=adapter()
targets=pd.concat([a.targets('cash_price_guard',d)[0].assign(role=role)
                   for role,d in [('candidate',1),('control',0),('parent',2)]],ignore_index=True)
targets=targets[~targets.ts_code.isin(BONDS)]
unique=targets[['formation_date','ts_code']].drop_duplicates()
codes=set(unique.ts_code);chunks=[];files=[]
for ref in refs:
    if ref['materialized_coverage']['min_trade_date']>'20251231':continue
    path=Path(ref['data_path']);q=pd.read_pickle(path) if path.suffix=='.pkl' else pd.read_parquet(path)
    assert len(q)==ref['row_count']
    q=q[q.ts_code.isin(codes)][['ts_code','trade_date','adjusted_close']].copy()
    chunks.append(q);files.append({'path':str(path),'sha256':file_hash(path),'original_rows':ref['row_count'],'selected_rows':len(q)})
panel=pd.concat(chunks,ignore_index=True);panel.trade_date=pd.to_datetime(panel.trade_date)
panel.adjusted_close=pd.to_numeric(panel.adjusted_close,errors='coerce')
p=panel.pivot(index='trade_date',columns='ts_code',values='adjusted_close').sort_index()
calc=p.shift(20)/p.shift(120)-1
raw=a.context.snapshot('stocks').table('formation_features')[['ts_code','formation_date','momentum']].copy()
raw.formation_date=pd.to_datetime(raw.formation_date)
rows=unique.merge(raw,on=['formation_date','ts_code'],validate='one_to_one')
observed=np.asarray([calc.at[r.formation_date,r.ts_code] for r in rows.itertuples()],float)
expected=rows.momentum.to_numpy(float)
assert np.isfinite(expected).all() and np.isfinite(observed).all()
assert np.allclose(expected,observed,rtol=1e-8,atol=1e-13)
code=ROOT/'reports/research-92f234c3451648efa72bbf0583fe06df/receipts/source-feature-definition.py'
assert file_hash(code)=='acbfa193527ccc4a7f8cc0f87b6cd203a5000b2614f24961725a281f403d1fae'
write_json(OUT/'source-window-proof-v2.json',{'source_code':{'path':str(code),'sha256':file_hash(code)},
    'source_panel_files':files,'checks':{'momentum':{'rows_checked':len(rows),'source_missing_rows':0,
    'max_absolute_error':float(np.max(abs(expected-observed))),'window_sessions':120,
    'formula':'adjusted_close.shift(20)/adjusted_close.shift(120)-1; formation close endpoints'}},
    'scope':'unique FIRE54-05 candidate/control/parent selected historical source rows; no strategy returns or PIT certification'})
print(json.dumps({'rows_checked':len(rows),'max_absolute_error':float(np.max(abs(expected-observed)))},ensure_ascii=False),flush=True)

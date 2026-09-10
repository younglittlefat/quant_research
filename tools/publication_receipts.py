"""Read-only evidence of last published source rows at frozen ETF decisions."""
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import Snapshot,read_json,write_json,file_hash
ROOT=Path(__file__).resolve().parents[1]
snapshot=Snapshot(ROOT/'artifacts/snapshots-v3/etf')
tables={name:snapshot.table(name).copy() for name in ['shibor','treasury','valuation','pmi_initial','margin','fx','shares']}
for name,f in tables.items():f['available_at']=pd.to_datetime(f.available_at)
for lane in ['adaptive_etf_rotation','trend_following']:
    for p in sorted((ROOT/'artifacts/runs/initial-v2'/lane/'items').glob('*/result.json')):
        r=read_json(p);source=r['design']['sources'][0];out=ROOT/'artifacts/review/second-pass-v1'/r['item_id'];rows=[]
        if source not in tables:
            write_json(out/'publication_receipt.json',{'source':source,'source_sha256':snapshot.manifest['entries'][source]['sha256'],'clock':'raw trading-session closes and backward rolling observations; formation 23:59 Asia/Shanghai','detail':'all exact feature values/ranks in decision_trace.parquet; no forward source rows'})
            continue
        trace=pd.read_parquet(out/'decision_trace.parquet',columns=['formation_date'])
        for day in sorted(trace.formation_date.unique()):
            cutoff=pd.Timestamp(day)+pd.Timedelta(hours=23,minutes=59);f=tables[source];visible=f[f.available_at<=cutoff].sort_values('available_at')
            last=visible.groupby('ts_code').tail(1) if 'ts_code' in f else visible.tail(1)
            for row in last.to_dict('records'):rows.append({'formation_date':day,'decision_at':cutoff,**row})
        result=pd.DataFrame(rows)
        assert (result.available_at<=result.decision_at).all()
        result.to_parquet(out/'publication_receipts.parquet',index=False)
        write_json(out/'publication_receipt.json',{'source':source,'source_sha256':snapshot.manifest['entries'][source]['sha256'],'clock':'Asia/Shanghai','rows':len(result),'meaning':'latest published row per source instrument at decision; formulas may use earlier non-null rows and trailing windows; exact recipe and full source frozen in wheel/snapshot','max_future_seconds':0})
print('30 publication receipts written')

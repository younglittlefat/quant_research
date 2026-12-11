from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import read_json,write_json
R=Path.cwd();A=R/'artifacts/research-sessions/research-82363f2af56c47d2acab6975598d0ac5'
q=pd.read_parquet(A/'restored-originals/snapshot-etf-quotes.parquet')
out={}
for c in ('510880.SH','159919.SZ'):
 z=q[q.ts_code==c]
 out[c]={'split_values':z.split_ratio.unique().tolist(),'cash_events':z[z.cash_per_old_share.ne(0)][['trade_date','cash_per_old_share','split_ratio','raw_close']].astype({'trade_date':str}).to_dict('records'),'missing_cash':int(z.cash_per_old_share.isna().sum()),'missing_splits':int(z.split_ratio.isna().sum()),'warmup':252,'source_rows':len(z),'candidate_targets_computed':False}
write_json(A/'distribution-source-decision.json',out)
print(json.dumps(out,ensure_ascii=False))
for name in ('aer-rebalance-friction-review.json','aer-dividend-history-review.json'):
 v=read_json(R/'reports'/name)
 print(name, list(v.keys()))
 print(json.dumps(v,ensure_ascii=False)[:7000])
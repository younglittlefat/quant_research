from common import *
import json,numpy as np,pandas as pd
from quant_research.adapters.storage import Snapshot
m=read_json(ART/'contract.json');s=Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']);q=pd.read_parquet(ART/'restored-originals/snapshot-etf-quotes.parquet');q.trade_date=pd.to_datetime(q.trade_date);codes=['159919.SZ','518880.SH'];actions={};excluded=set()
for name in ('actions_cash_events','actions_share_actions'):
 x=read_json(s.root/(name+'.json'));x=x.get('events',[]) if isinstance(x,dict) else x
 x=[z for z in x if z['ts_code'] in codes];actions[name]=x
 for z in x:
  f='ex_date' if name=='actions_cash_events' else 'effective_date';excluded.add(pd.Timestamp(z[f]))
by={c:q.loc[q.ts_code.eq(c)].set_index('trade_date') for c in codes};dates=by[codes[0]].index.intersection(by[codes[1]].index);out=[]
for i,d in enumerate(dates):
 if i<62:continue
 ds=dates[i-62:i+1];v={}
 for c in codes:
  z=by[c].loc[ds];valid=np.isfinite(z[['raw_open','raw_close','raw_pre_close']].to_numpy()).all(axis=1)&z[['raw_open','raw_close','raw_pre_close']].gt(0).all(axis=1)&~z.index.isin(excluded);g=np.log(z.raw_open/z.raw_pre_close);v[c]={'valid63':int(valid.sum()),'negative_gap63':int((valid&g.lt(0)).sum())}
 out.append({'date':str(d.date()),'counts':v,'source_ready':all(z['valid63']>=45 and z['negative_gap63']>=8 for z in v.values())})
write_json(ART/'gap-field-capability.json',{'actions':actions,'action_refs':{n:ref(s.root/(n+'.json')) for n in actions},'formation_counts':out,'source_ready_days':sum(z['source_ready'] for z in out),'limits':'only source counts; no score/ranking/candidate targets or returns computed'})
print(json.dumps({'ready':sum(z['source_ready'] for z in out),'min':{c:{f:min(z['counts'][c][f] for z in out) for f in ('valid63','negative_gap63')} for c in codes},'actions':actions},ensure_ascii=False))

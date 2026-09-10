from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import Snapshot,RunStore,read_json,write_json
root=Path(__file__).resolve().parents[1]
cases=[('002307.SZ','2024-08-07','2024-08-08'),('600188.SH','2022-07-13','2022-07-14')]
snap=Snapshot(root/'artifacts/snapshots-v2/stocks')
raw=snap.table('dividend')
for c,r,e in cases:
    print(raw[raw.ts_code.eq(c)&pd.to_datetime(raw.ex_date).eq(e)].to_dict('records'))
run=root/'artifacts/runs/initial-v2';cache=RunStore(run/'_accounts')
seen=set();checks=[];hits=[]
for p in sorted(run.glob('*/items/*/result.json')):
    result=read_json(p)
    for role,ref in result['accounts'].items():
        aid=ref['account_id']
        if aid in seen or 'stocks' not in ref['identity']['sources']:continue
        seen.add(aid)
        tables,_=cache.load_account(aid,ref['identity'],required=True)
        pos=tables['positions'];act=tables['corporate_actions']
        for c,record,ex in cases:
            held=pos[pos.ts_code.eq(c)&pd.to_datetime(pos.trade_date).eq(record)].position_after.sum()
            events=act[act.ts_code.eq(c)&pd.to_datetime(act.trade_date).eq(ex)&act.phase.eq('ex_entitlement')]
            check={'account':aid,'item':result['item_id'],'role':role,'ts_code':c,'record_date':record,'held':int(held),'ex_rows':events.to_dict('records')}
            checks.append(check)
            if held or len(events):hits.append(check)
write_json(root/'artifacts/review/second-pass-v1/new_action_audit.json',{'accounts':len(seen),'checks':checks,'hits':hits})
print('accounts',len(seen),'hits',len(hits))
for h in hits:print(h)

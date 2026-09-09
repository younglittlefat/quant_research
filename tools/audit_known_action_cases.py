from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
root=Path(__file__).resolve().parents[1]
cases=read_json(Path('D:/git/backtesting/scripts/research/bank_fire_cashflow/fire_iter39_action_adjudications.json'))
selected=cases['nonholder_transfers']+cases['duplicate_fiscal_rows']
run=root/'artifacts/runs/initial-v1';cache=RunStore(run/'_accounts')
seen=set();hits=[]
for lane in ['bank_fire_cashflow','equity_market_neutral']:
    for path in sorted((run/lane/'items').glob('*/result.json')):
        r=read_json(path)
        for role,ref in r['accounts'].items():
            key=ref['account_id']
            if key in seen:continue
            seen.add(key)
            folder=cache.root/'accounts'/key
            m=read_json(folder/'manifest.json')
            if not m['tables']['corporate_actions']['rows']:continue
            a=pd.read_parquet(folder/'corporate_actions.parquet')
            for case in selected:
                chosen=a[a.ts_code.eq(case['ts_code'])&pd.to_datetime(a.trade_date).eq(pd.Timestamp(case['ex_date']))&a.phase.eq('ex_entitlement')]
                if len(chosen):hits.append({'item':r['item_id'],'role':role,'account':key,'case':case,'rows':chosen.to_dict('records')})
write_json(root/'artifacts/verification/known_action_cases.json',{'checked_accounts':len(seen),'cases':selected,'hits':hits})
print('checked',len(seen),'affected',len(hits))
for h in hits:print(h['item'],h['role'],h['case']['ts_code'],h['case']['ex_date'])

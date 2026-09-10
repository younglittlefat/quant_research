"""Current native numerics vs historical accounts; not new research admission."""
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.lanes.adapters import Context,REGISTRY
from quant_research.markets import cash_account
from quant_research.markets.book import TargetPolicy
from quant_research.core.audit import audit_cash_account
from quant_research.runner import frame_identity,code_identity

ROOT=Path(__file__).resolve().parents[1]
context=Context(ROOT/'artifacts/snapshots-v3');cache=RunStore(ROOT/'artifacts/runs/initial-v2/_accounts');checks=[]
for lane,item in [('adaptive_etf_rotation','A196-12'),('trend_following','T42-05'),('bank_fire_cashflow','F40-04'),('equity_market_neutral','E53-04'),('equity_market_neutral','E53-08')]:
    adapter=REGISTRY[lane](lane,context);r=read_json(ROOT/'artifacts/runs/initial-v2'/lane/'items'/item/'result.json');ref=r['accounts']['candidate']
    targets,details=adapter.targets(adapter.keys[int(item.split('-')[1])-1],1)
    assert frame_identity(targets)==ref['identity']['targets']
    if adapter.is_fire:
        tables=cash_account.replay(adapter.market,TargetPolicy(targets,slot_limit=14),initial_cash=50000,start='2022-01-04',end='2025-12-31',cost_multiple=1.,withdrawal=False,delay=1)
        audit_cash_account(tables,initial_cash=50000)
        tables['frozen_targets']=targets;tables['formation_receipt']=details['receipt']
        scope='historical numeric audit via pure market engine only; current research adapter correctly rejects original FIRE capital'
    else:
        tables,_=adapter.replay(targets,details,cost=1.,delay=1,withdrawal=False,account_id=ref['account_id']);scope='current admitted adapter replay'
    old,_=cache.load_account(ref['account_id'],ref['identity'],required=True);error=0.
    for name,b in old.items():
        a=tables[name];sort=[c for c in ['trade_date','formation_date','formation','ts_code','event_id','phase','acquired'] if c in a]
        if sort:a=a.sort_values(sort,kind='stable').reset_index(drop=True);b=b.sort_values(sort,kind='stable').reset_index(drop=True)
        pd.testing.assert_frame_equal(a,b,check_exact=False,atol=1e-8,rtol=1e-12)
        for c in a.select_dtypes(include='number'):
            delta=np.abs(a[c].to_numpy(float)-b[c].to_numpy(float));finite=delta[np.isfinite(delta)]
            if len(finite):error=max(error,float(finite.max()))
    checks.append({'item':item,'status':'passed','maximum_numeric_difference':error,'tables':len(old),'scope':scope})
    print(item,'current native compatibility passed',error,flush=True)
write_json(ROOT/'reports/second-pass-v1/native_compatibility.json',{'checks':checks,'code_files':code_identity(),'sources':'v3; new adjudicated events have no record holdings in all original 270 cash accounts'})

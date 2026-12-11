"""Read native books; decompose costs and target-to-position implementation."""
from pathlib import Path
import json,sys
import pandas as pd
import numpy as np
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity import session
ROOT=Path.cwd();RUN='research-64b679907d8e4af49b0eaa4af5e28a16';ART=ROOT/'artifacts/research-sessions'/RUN
d=read_json(ART/('expanded-designs.json' if (ART/'expanded-designs.json').exists() else 'frozen-designs.json'))['definitions'][int(sys.argv[1])-1];out=ART/'candidates'/d['item_id']/'evaluation';store=RunStore(out/'run')
rows={}
for key,a in read_json(out/'accounts.json').items():
    t,m=store.load_account(a['account_id'],required=True);orders=t['order_ledger'];daily=t['daily_equity'];h=t['holding_ledger']
    filled=orders[orders.filled_shares.ne(0)].copy()
    notional=(filled.filled_shares*filled.execution_price).abs()
    proportional=.0003*notional;commission=np.maximum(5,proportional);slip=(.0017 if key.endswith(':cost') else .0002)*notional
    total=float(daily.commission_cny.sum());computed=float((commission+slip).sum())
    assert abs(total-computed)<.02,'cost decomposition does not match native model'
    carriers={}
    for code in ['159915.SZ','159919.SZ','511260.SH','518880.SH']:
        f=h[h.ts_code.eq(code)&h.shares.gt(0)];buys=filled[filled.ts_code.eq(code)&filled.filled_shares.gt(0)]
        carriers[code]={'holding_days':int(f.trade_date.nunique()),'buy_fills':len(buys),'mean_actual_weight':float(f.weight.sum()/len(daily))}
    rows[key]={'proportional_commission_cny':float(proportional.sum()),'minimum_commission_premium_cny':float((commission-proportional).sum()),'adverse_slippage_cny':float(slip.sum()),'native_total_cost_cny':total,'recomputed_cost_cny':computed,'cost_rounding_difference_cny':total-computed,'carriers':carriers,'cash_pnl_note':'Zero-interest cash; asset PnL already includes allocated fees; do not subtract fees again.'}
p=ROOT/'reports'/RUN/'candidates'/d['item_id']/'mechanism-audit.json'
write_json(p,{'trial_id':d['trial_id'],'provider_ref':session.reference(ROOT/'tools/research'/RUN/('provider_minvar.py' if d['kind']=='minimum_variance' else 'provider.py')),'roles':rows,'actual_target_audit_ref':session.reference(ROOT/'reports'/RUN/'receipts/actual-target-audit.json')})
print(json.dumps({k:v for k,v in rows.items() if k.endswith(':normal')},ensure_ascii=False))

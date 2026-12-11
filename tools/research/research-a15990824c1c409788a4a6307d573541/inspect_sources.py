from common import *
import json
l=ledger();state=l.status()['state'];m=l.mandate(state)
freeze(OUT/'mandate.json',m)
freeze(REPORT/'receipts/entry-preflight.json',l.preflight())
print(json.dumps(m,ensure_ascii=False,indent=2))
print('SETUP',SETUP.exists())
p=base();a=p['adapter'];print('prepare keys',p.keys(),'details',p['details'].keys())
print('calendar',len(a.evaluation_sessions),a.evaluation_sessions.min(),a.evaluation_sessions.max())
print('snapshot',a.snapshot.root)
print('manifest',json.dumps(a.snapshot.manifest,ensure_ascii=False)[:5000])
for name in ['formation_features','balance_detail','income_detail','income','cashflow','indicator']:
    t=a.snapshot.table(name);print(name,len(t),list(t.columns));print(t.head(2).to_string(index=False))

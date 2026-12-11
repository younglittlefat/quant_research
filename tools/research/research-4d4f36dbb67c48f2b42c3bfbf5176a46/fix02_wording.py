from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from datetime import datetime,timezone
f=REPORT/'candidates/FIRE73-02';oldp=f/'judgment.json';n=read_json(oldp)
assert '实际股票和双债切换保留' in n['controls']
n['controls']=n['controls'].replace('实际股票和双债切换保留','实际股票选股更替、两债持有及再平衡原账保留；两债目标固定49%/21%、implementation为holding，不是债券轮动')
newp=f/'judgment-holding-v2.json';assert not newp.exists();write_json(newp,n)
write_json(f/'explanation-correction.json',{'at_utc':datetime.now(timezone.utc).isoformat(),'old_ref':reference(oldp),'corrected_ref':reference(newp),'scope':'First human review not yet generated/registered; inaccurate bond-switching phrase corrected with original retained. Fixed two-bond holding/rebalancing, no account, target or frozen policy change/replay.'})
print('02 original judgment retained; holding wording correction saved before central review',flush=True)

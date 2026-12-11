from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from datetime import datetime,timezone
f=REPORT/'candidates/FIRE73-05';oldp=f/'judgment.json';n=read_json(oldp)
n['controls'] += ' 002013的2023-020原文落款2023-02-07（网址目录2023-02-06），异议现金权要求2022-10-26有效反对票和连续持有，不能套给本候选2022-12-29形成后新买持仓；否则按发行人原文换股，但真实后继分配仍缺。2023-03-02的2023-031是终止上市申请获受理，不是最终退市决定；其转换期间市值暂不显示提示只用于界定零估值不等真实清算。'
newp=f/'judgment-rights-v2.json';assert not newp.exists();write_json(newp,n)
write_json(f/'explanation-correction.json',{'at_utc':datetime.now(timezone.utc).isoformat(),'old_ref':reference(oldp),'corrected_ref':reference(newp),'scope':'Additional issuer body-date/qualified dissenters and native new-purchase precision before first review; original retained. No target/account/qualification change.'})
print('05 issuer/date/holder-rights precision appended before first review',flush=True)

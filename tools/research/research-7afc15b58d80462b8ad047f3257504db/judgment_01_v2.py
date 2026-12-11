from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from datetime import datetime,timezone
folder=REPORT/'candidates/FIRE74-01';old=folder/'judgment.json';n=read_json(old)
n['controls']=n['controls'].replace('parent五情景002013/601028正数量零估值共829代码会话','parent的五个场景账户各有002013/601028正数量零估值829代码会话，分别679/150，重叠后各679不同会话')
n['controls']+=' 本轮逐账户核验：002013普通/双费/两提款首次买入2022-12-30，T+2为2023-01-03；2022-10-26均持0股，2023-02-07记录日分别5400/5400/5200/4800/4700股。均不满足此前有效反对票持续持有的条件，不将此现金权给后来买入股份；换股分配仍缺。601028普通/双费/两提款首次买2024-12-25，T+2为12-26；2025-04-16分别4900/4800/4900/3900/3900股，持有在册不证明主动申报或清算。'
new=folder/'judgment-v2.json';assert not new.exists();write_json(new,n)
write_json(folder/'explanation-correction.json',{'at_utc':datetime.now(timezone.utc).isoformat(),'old_ref':reference(old),'corrected_ref':reference(new),'scope':'Current account-specific issuer holder dates/quantity and code-session versus distinct-session precision added after initial review; accounts/metrics/targets unchanged. Original review/judgment retained.','holder_probe_ref':reference(OUT/'analysis/FIRE74-01/issuer-holder-eligibility.json')})
print('FIRE74-01 currentholder/zero-count precision linked; no replay',flush=True)

from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
import re
h=read_json(OUT/'history.json');p=h['previous_completed_task'];print('PREVIOUS KEYS',list(p),flush=True);print('COMPARISONS',p['comparisons'],flush=True)
c=read_json(OUT/'history/previous/closeout.json');print('CLOSEOUT KEYS',list(c),flush=True)
for key in ['frozen_result_ref','result_ref','delivery_ref','session_ref','task_status','revision']:
    if key in c:print(key,c[key],flush=True)
print('FIRE titles',flush=True)
for d in (ROOT/'reports').glob('research-*'):
    ps=list(d.glob('plan*.md'))
    ps=[x for x in ps if 'draft' not in x.name]
    if not ps:continue
    x=ps[-1];t=x.read_text(encoding='utf-8')
    if not re.search('FIRE[4-7][0-9]',t):continue
    if d.name==RUN:continue
    lines=[line for line in t.splitlines() if re.search('^\| *FIRE|^\d\. |^0[1-5] |^##.*FIRE|^\|[ ]?[0-9]',line)]
    print(x.relative_to(ROOT), '\n'.join(lines),flush=True)

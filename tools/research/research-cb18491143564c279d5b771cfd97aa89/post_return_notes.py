"""Post-return explanations: preserve originals, register exact notices, no account edits."""
from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
from urllib.request import urlopen,Request
from datetime import datetime,timezone
import shutil

s=CentralStore();folder=OUT/'company-notices';folder.mkdir(exist_ok=True)
p=folder/'600837-20250225-2025-025.pdf'
url='https://static.cninfo.com.cn/finalpage/2025-02-26/1222637571.PDF'
if not p.exists():
    with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30) as r:data=r.read()
    assert data.startswith(b'%PDF-');p.write_bytes(data)
refs=[]
for p in sorted(folder.glob('*.pdf')):
    obj=s.stage_object(p,expected=file_hash(p));s.register_objects([obj])
    q=s.resolve(obj['sha256']);assert file_hash(q)==obj['sha256']
    refs.append({'path':str(p),'sha256':obj['sha256'],'registered_and_hash_resolved':True})
write_json(folder/'registration-readback.json',{'observed_at_utc':datetime.now(timezone.utc).isoformat(),'documents':refs,
 'previous_capture_limit':'Original capture.json stages objects only; its stdout used archived loosely. Registration and hash resolution were separately completed here after parent reported one unresolved object. Old capture/stdout bytes retained.',
 '600837_notice_url':url,'600837_reading':'Issuer2025-025 states March4delisting and1:0.62 conversion, integer allocation and temporary missing marketvalue. Actual conversion/rounding/settlement not represented in frozen books; no complete actual loss assertion or counterfactual account.'})
parent=Path('D:/git/quant-research-fire-ten-20261002-parent/artifacts/fire-ten-rounds-20261002/round-04-source-value-interpretation.json')
dest=OUT/'parent-audit-readback'/file_hash(parent)/parent.name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(parent,dest)
assert file_hash(dest)==file_hash(parent)
obj=s.stage_object(dest);s.register_objects([obj]);assert file_hash(s.resolve(obj['sha256']))==obj['sha256']
for item,code,net in [('FIRE72-02','601989.SH',-50787.24336),('FIRE72-03','600837.SH',-42592.9755),('FIRE72-05','600837.SH',-39139.491)]:
    write_json(OUT/'analysis'/item/'company-action-note.json',{'purpose':'post-return explanation only','code':code,'normal_book_net_contribution_cny':net,
      'notice_refs':refs,'registration_ref':{'path':str(folder/'registration-readback.json'),'sha256':file_hash(folder/'registration-readback.json')},
      'restriction':'Native no-close delisted mark0 with positive quantity does not establish actual complete loss. Mergerexchange source supports limiting mechanism attribution. No addback, deletion, account change or rerun.'})
for item in ['FIRE72-03','FIRE72-04']:
    write_json(OUT/'analysis'/item/'residual-score-note.json',{'parent_readonly_evidence':{'path':str(dest),'sha256':file_hash(dest)},
      'interpretation':'All candidate and controls raw values residualized on industry/logcap/logADV/beta/vol before ranking. NegativeVariance residual controls are not direct ordinarylowvol sorting. Source repeatseat counts150 are not independent events. Direct rawlowvol control remains future concrete attribution check, no new accounts here.'})
old=Path(__file__).parent/'review.py';backup=OUT/'helper-versions'/(file_hash(old)+'-review.py');backup.parent.mkdir(exist_ok=True)
if not backup.exists():shutil.copyfile(old,backup)
obj=s.stage_object(backup);s.register_objects([obj])
t=old.read_text(encoding='utf8')
needle="    evidence.append(reference(detail/'participation-audit.json'))"
replacement="    for name in ('company-action-note.json','residual-score-note.json'):\n        if (detail/name).exists():evidence.append(reference(detail/name))\n"+needle
assert t.count(needle)==1
old.write_text(t.replace(needle,replacement),encoding='utf8')
with (REPORT/'process-deviations.md').open('a',encoding='utf8') as f:
    f.write('\n收益后公告capture的stage_object不等于登记完成；父曾resolve报object notregistered，父失败stdout保留。原capture与原stdout字节未改，后续registration-readback显式登记三份公告并逐SHA取回。600837公告和残差原值解释仅补经济归因证据，无目标或账户重算。复盘helper旧字节另存helper-versions，增列两份解释证据。\n')
print('Three exact notice hashes registered/resolved; readonly attribution evidence saved; old helper preserved',flush=True)

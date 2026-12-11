"""Correct one warmup wording typo without changing referenced originals."""
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from study import REPORT
folder=REPORT/'candidates/FIRE70-03';n=read_json(folder/'judgment.json')
assert '前三段暖机为原前两形成' in n['controls']
n['controls']=n['controls'].replace('前三段暖机为原前两形成','前两形成全角色统一暖机')
n['mechanism']=n['mechanism'].replace('负CV²，严格等于负nHHI−1','−CV²=−(n×HHI−1)=1−n×HHI')
write_json(folder/'judgment-corrected.json',n)
write_json(folder/'explanation-correction.json',{'kind':'wording_typo_only','original_report':reference(folder/'review.md'),
 'original_judgment':reference(folder/'judgment.json'),'corrected_judgment':reference(folder/'judgment-corrected.json'),
 'changes':['Miswritten three warmup segments corrected to actual first two formations; actual first execution remains 2022-07-07 and848 sessions','Parent clarity: exact sign formula -CV^2=-(n*HHI-1)=1-n*HHI; no policy/formula change'],
 'accounts_replayed':0,'frozen_original_paths_unchanged':True})
print('03 warmup wording correction linked, originals/accounts untouched',flush=True)

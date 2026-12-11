from common import *
from quant_research.adapters.storage import write_json,file_hash,read_json
prior='research-f117755a74ee4c358bc95dad9ecd0cba'
refs=[]
for name in ('representative.py',):
    p=ROOT/'tools/research'/prior/name
    t=p.read_text(encoding='utf8').replace(prior,RUN).replace('FIRE71','FIRE72')
    Path(__file__).with_name(name).write_text(t,encoding='utf8')
    refs.append({'name':name,'source':str(p),'source_sha256':file_hash(p),'current':str(Path(__file__).with_name(name))})
write_json(OUT/'helper-reuse.json',{'references':refs,'scope':'Only native representative workflow reused; formulas and sources own, no historical conclusions copied.'})
write_json(OUT/'task-input.json',{'round_scope':'授权第4/10轮FIRE72，目标争取替代真实每日Base。收益前核来源/历史与父审读后至少5实质不同完整候选，首比较立即经济复盘，全部账户和失败复盘；100万元/原969会话/原费用提款与14槽/1872长期参考继承保持。N>=5、M>0、R=M及参考整体ready、真实结束stage后closeout/NAS异目录回读；可以零替代完整结案，不放宽原PIT/功效/未来确认。'})
print('Own run helpers and original round scope prepared',flush=True)

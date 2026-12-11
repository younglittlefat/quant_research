from common import *
from quant_research.adapters.storage import file_hash,write_json
from quant_research.adapters.central import CentralStore
import ast
p=REPORT/'direction-draft-v3.md';sha=file_hash(p);dest=OUT/'direction-v3-preserved'/sha/p.name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes());CentralStore().stage_object(p,expected=sha)
t=p.read_text(encoding='utf8').replace('相对F59-05现金积累水平和F64-03经营扣投资现金','相对F59-05实际CFO/(CFO+收回投资总现金)的投资回收尺度问题和F64-03经营扣投资现金').replace('三个新方差控制','三个新方差控制')
t+='\n04有效历史至少15个负隔夜gap日是继承的额外保守来源条件；当前四协方差/方差分数不依赖该条件均值，不把它称公式事件或功效。03/05原始融资异常原因未知，45样本当前/前日rzye、rzmre/rzche与原快照及NAS同SHA值、日期、字段映射均相等。这里只核到未改写的供应商快照，不冒充供应商最初上报底稿；05严格限定报告序列相关性，03下降不称强平。\n'
(REPORT/'direction-draft-v4.md').write_text(t,encoding='utf8')
rows=[]
for p in sorted(Path(__file__).parent.glob('*.py')):
    t=p.read_text(encoding='utf8');ast.parse(t);assert not any(ord(c)<32 and c not in '\n\r\t' for c in t);rows.append({'path':str(p),'sha256':file_hash(p),'syntax':True})
write_json(OUT/'static-check-pre-target.json',{'scripts':rows,'relevant_checks':['native representative sevensteps','17 actual source pools/masks','04 cov identity/full return on same rows','02 finance40 originalpages exact values,fiscalyears,availability','03/05 source anomaly45 rows exact hash/parquet field/date mapping'],'core_changes':False,'targets_generated':False})
print('draftv4 source/history interpretation corrected; all private scripts AST passed beforetargets',flush=True)

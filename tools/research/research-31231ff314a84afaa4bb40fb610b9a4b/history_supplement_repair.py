from common import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash,canonical_hash
import ast,re
s=CentralStore();v1=read_json(OUT/'history-supplement-originals.json');seen=set();pairs=[];rows=[];preserved=[]
for x in v1['rows']:
 p=Path(x['readback']);sha=file_hash(p);d=OUT/'history/legacy-supplement-preserved-v1'/sha/p.name;d.parent.mkdir(parents=True,exist_ok=True)
 if not d.exists():d.write_bytes(p.read_bytes())
 assert file_hash(d)==sha;preserved.append({'original_path':str(p),'actual_sha256':sha,'preserved':str(d),'declared_v1_current_projection_sha256':x.get('readback_sha256',x.get('sha256'))})
for f in sorted((OUT/'history').glob('search-*.json')):
 for m in read_json(f)['legacy']['matches']:
  for x in m.get('evidence',[]):
   n=x.get('logical_name','');pair=(m['run_id'],n)
   if not any(t in n for t in ('summary','decision')) or pair in seen:continue
   seen.add(pair);pairs.append((f,pair,x))
assert len(pairs)==len(v1['rows'])-1
for i,(f,pair,x) in enumerate(pairs):
 old=v1['rows'][i];assert old['declared_historical_sha256']==x['sha256']
 doc=s.legacy_document(*pair);pairid=canonical_hash({'run_id':pair[0],'logical_name':pair[1]});tmp=OUT/'history/legacy-supplement-v2'/pairid/'retrieved.json';tmp.parent.mkdir(parents=True,exist_ok=True);write_json(tmp,doc)
 sha=file_hash(tmp);d=tmp.parent/sha/'database-projection.json';d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(tmp.read_bytes());assert file_hash(d)==sha
 expected=old['readback_sha256'];matched=sha==expected;fromstdout=None
 if not matched:
  for log in sorted((OUT/'stdout').glob('*-history_supplement.txt')):
   for line in log.read_text(encoding='utf-8-sig').splitlines():
    prefix='ACTUAL MYSQL CONTENT PROJECTION '+repr(pair)+' '
    if line.startswith(prefix):
     b=ast.literal_eval(line[len(prefix):]);q=tmp.parent/'stdout-recovered.json';write_json(q,b);h=file_hash(q)
     if h==expected:fromstdout={'path':str(q),'sha256':h,'actual_original_stdout':str(log)}
 if matched:recovered={'path':str(d),'sha256':sha,'source':'current MySQL deterministic content projection; exact v1 serialized bytes verified'}
 elif fromstdout:recovered={**fromstdout,'source':'original ended stdout reconstruction; bytehash exact v1 currentprojection'}
 else:recovered={'path':None,'sha256':None,'status':'v1 currentprojection exactbytes remain missing/unknown'}
 row={'run_id':pair[0],'logical_name':pair[1],'query_file':str(f),'declared_historical_sha256':x['sha256'],'readback':str(d),'readback_sha256':sha,'v1_readback':old['readback'],'v1_expected_current_projection_sha256':expected,'v1_recovery':recovered,'historical_identity':'Current MySQL projection only; unavailable historical declaredSHA bytes not recovered'};rows.append(row)
 print('REPAIR',pair,'v1 expected',expected,'v2 actual',sha,'exact v1 serialized bytes',matched or bool(fromstdout),flush=True)
old=v1['rows'][-1];p=Path(old['readback']);sha=file_hash(p);assert sha==old['sha256'];rows.append({'run_id':'parent-tax-current-projection','logical_name':'parent-tax-projection.json','declared_historical_sha256':None,'readback':str(p),'readback_sha256':sha,'v1_recovery':{'path':str(p),'sha256':sha,'source':'parent newly archived bytes, not old ae64 historical original'}})
write_json(OUT/'history-supplement-originals-v2.json',{'rows':rows,'preserved_v1':preserved,'v1_index_ref':{'path':str(OUT/'history-supplement-originals.json'),'sha256':file_hash(OUT/'history-supplement-originals.json')},'all_v2_hashes_verified':all(file_hash(Path(r['readback']))==r['readback_sha256'] for r in rows),'unrecovered_v1_current_projections':sum(r['v1_recovery'].get('path')is None for r in rows),'scope':'Unique run/logical_name hash directory and current-contentSHA; v1 overwritten path retained; exact currentprojection recovery separate from missing historical frozenbytes'})
(REPORT/'history-projection-correction.md').write_text('''# 历史补充投影路径纠正

v1使用旧声明SHA目录承载当前MySQL投影，不同logical_name的包装共用目录，三份索引哈希与最终现存字节不符。这是本轮准备脚本错误，父收益前发现；没有新候选账户。v1索引、最终各原路径字节、已结束stdout均保留。冻结design/plan/targets不修改。

v2按run_id/logical_name及当前内容SHA唯一保存，逐SHA验证；从当前MySQL重取并核对v1的当前投影哈希，若不等再尝试原stdout。回执history-supplement-originals-v2.json逐项记录当前投影与v1恢复结果；没有把数据库投影叫旧历史声明SHA原件。旧历史冻结字节缺证仍未知；恢复失败不得隐去或称通过。
''',encoding='utf-8')
print('V2 index unique',len(rows),'all hashes verified; v1 original index unchanged',flush=True)

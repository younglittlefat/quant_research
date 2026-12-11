from common import *
import json,shutil,subprocess
from quant_research.adapters.central import CentralStore
l=MySQLResearchLedger(LANE,workspace=ROOT);store=CentralStore()
queries=['bond conditional quadratic hedge','commodity residual reversal','treasury nominal slope gold','cross market lead lag','margin gross repayment turnover']
names=['reports/research-2850aedcad2d402aae2c9a8010c9a75d/README.md','reports/research-2850aedcad2d402aae2c9a8010c9a75d/period-and-role-scope-note-v2.md','reports/research-2850aedcad2d402aae2c9a8010c9a75d/receipts/closeout.json','reports/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a/candidates/AER247-04/plan.md','reports/research-e87a2cf51dde4757a8f79d6aca273019/candidates/AER248-02/plan.md','reports/research-41c5baf08bbc46178e128f78a08d5189/candidates/AER249-04/plan.md','reports/second-pass-v1/items/A196-06.md','reports/second-pass-v1/items/A196-11.md','reports/second-pass-v1/items/A196-12.md','reports/research-fa91d164b6894a8398922c288d751f17/candidates/AER252-03/plan.md']
for i in range(1,6):
 for n in ('plan.md','review.md','economic-review-final-scope-v2.json'):
  names.append('reports/research-2850aedcad2d402aae2c9a8010c9a75d/candidates/AER253-%02d/%s'%(i,n))
with session.session_scope(l) as timer,timer.stage('central_history_search_and_full_predecessor_originals'):
 qs=[]
 for i,q in enumerate(queries):
  path=ART/('central-query-%d.json'%i);z=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane',LANE,'--query',q,'--limit','5','--out',str(path)],capture_output=True);(ART/(path.stem+'.stdout.txt')).write_bytes(z.stdout);(ART/(path.stem+'.stderr.txt')).write_bytes(z.stderr);assert z.returncode==0,z.stderr;qs.append({'query':q,'ref':ref(path)})
 rows=[]
 for name in names:
  p=ROOT/name
  if not p.exists():continue
  sha=file_hash(p);dest=ART/'history-originals'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(store.resolve(sha),dest);assert file_hash(dest)==sha
  text=dest.read_text(encoding='utf8');rows.append({'original_ref':ref(p),'restored_ref':ref(dest),'characters_read':len(text)})
 def walk(x):
  if isinstance(x,dict):
   if 'sha256' in x and 'path' in x:yield x
   else:
    for v in x.values():yield from walk(v)
  elif isinstance(x,list):
   for v in x:yield from walk(v)
 refs=list({x['sha256']:x for x in walk(read_json(ART/'predecessor-links.json'))}.values())
 for r in refs:
  dest=ART/'predecessor-objects'/r['sha256']/Path(r['path']).name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(store.resolve(r['sha256']),dest);assert file_hash(dest)==r['sha256'];rows.append({'original_ref':r,'restored_ref':ref(dest),'characters_read':len(dest.read_text(encoding='utf8'))})
 write_json(ART/'history-readback.json',{'queries':qs,'originals':rows,'coverage':'bounded central lexical plus exact prior task complete referenced trial/campaign/review/closeout; nohit not novelty','candidate_targets_or_returns_computed':False})
 print(json.dumps({'queries':len(qs),'originals':len(rows),'ref':ref(ART/'history-readback.json')},ensure_ascii=False))
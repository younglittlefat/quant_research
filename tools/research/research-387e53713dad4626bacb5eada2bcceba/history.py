from common import *
import json,shutil,subprocess
from quant_research.adapters.central import CentralStore
l=MySQLResearchLedger(LANE,workspace=ROOT);s=CentralStore()
with session.session_scope(l) as timer,timer.stage('bounded_exact_history_readback'):
 names=['docs/adaptive-etf-tracking-cost-development.md','reports/aer-rebalance-friction-review.md','docs/adaptive-etf-funding-development.md','docs/adaptive-etf-efficiency-new-round.md','reports/second-pass-v1/items/A196-01.md','reports/second-pass-v1/items/A196-02.md','reports/second-pass-v1/items/A196-06.md','reports/research-64b679907d8e4af49b0eaa4af5e28a16/candidates/AER220-02/plan.md','reports/research-64b679907d8e4af49b0eaa4af5e28a16/candidates/AER220-06/plan.md','reports/research-29693e0b47e345f1996b9d23d489f48f/candidates/AER218-03/plan.md','reports/research-159ec417706143a3af219664fa9a9c41/plan.md','reports/research-41c5baf08bbc46178e128f78a08d5189/README.md']
 names += ['reports/research-41c5baf08bbc46178e128f78a08d5189/candidates/AER249-'+n+'/precision-addendum-v2.md' for n in ('01','04','05')]
 paths=[ROOT/n for n in names];resolved=s.resolve_many(file_hash(p) for p in paths);rows=[]
 for p in paths:
  sha=file_hash(p);dest=ART/'restored-originals/history'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(resolved[sha],dest);assert file_hash(dest)==sha;rows.append({'name':str(p.relative_to(ROOT)),'git_ref':ref(p),'restored_ref':ref(dest)})
 queries=[]
 for q in ('AER233','AER218','SHIBOR','159980 512400'):
  dest=ART/('search-specific-'+str(len(queries)+1)+'.json');x=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane',LANE,'--query',q,'--limit','2','--out',str(dest)],capture_output=True);(ART/(dest.stem+'.stdout.txt')).write_bytes(x.stdout);(ART/(dest.stem+'.stderr.txt')).write_bytes(x.stderr);assert x.returncode==0,x.stderr;queries.append({'query':q,'ref':ref(dest)})
 write_json(ART/'history-readback.json',{'previous_completed':read_json(ART/'session.json')['previous_completed_run_id'],'originals':rows,'queries':queries,'all_nas_verified':True,'coverage':'bounded exact history and adjacent originals, not exhaustive novelty; old I77/I105 contracts incomplete as original report states'})
 print(json.dumps({'history_ref':ref(ART/'history-readback.json'),'originals':rows},ensure_ascii=False))

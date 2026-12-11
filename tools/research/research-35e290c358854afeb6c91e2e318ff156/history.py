from common import *
import json,subprocess,shutil
from quant_research.adapters.central import CentralStore
store=CentralStore();l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('bounded_specific_history_and_exact_nas_originals'):
 qs=('sector compression','maximum diversification','fund shares','relative inflation','PMI innovation')
 rows=[]
 for i,q in enumerate(qs):
  dest=ART/('history-query-'+str(i)+'.json');r=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane',LANE,'--query',q,'--limit','3','--out',str(dest)],capture_output=True);(ART/(dest.stem+'.stdout.txt')).write_bytes(r.stdout);(ART/(dest.stem+'.stderr.txt')).write_bytes(r.stderr);assert r.returncode==0,r.stderr;rows.append({'query':q,'ref':ref(dest)})
 names=['reports/research-387e53713dad4626bacb5eada2bcceba/README.md','reports/research-e87a2cf51dde4757a8f79d6aca273019/candidates/AER248-01/plan.md','reports/research-41c5baf08bbc46178e128f78a08d5189/candidates/AER249-01/plan.md','reports/research-82363f2af56c47d2acab6975598d0ac5/plan.md','reports/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a/candidates/AER247-04/plan.md','reports/second-pass-v1/items/A196-05.md','reports/second-pass-v1/items/A196-06.md','reports/second-pass-v1/items/A196-09.md','reports/second-pass-v1/items/A196-10.md','reports/aer-rebalance-friction-review.md']
 names += ['reports/research-387e53713dad4626bacb5eada2bcceba/candidates/AER250-'+str(i).zfill(2)+'/review.md' for i in range(1,6)]
 names += ['reports/research-387e53713dad4626bacb5eada2bcceba/candidates/AER250-01/precision-addendum-v2.md','reports/research-387e53713dad4626bacb5eada2bcceba/candidates/AER250-01/metadata-window-addendum-v3.md','reports/research-387e53713dad4626bacb5eada2bcceba/candidates/AER250-02/zero-holding-precision-addendum-v2.md']
 names += ['reports/research-387e53713dad4626bacb5eada2bcceba/candidates/AER250-'+str(i).zfill(2)+'/zero-holding-precision-addendum-v3.md' for i in range(3,6)]
 original=[]
 for name in names:
  p=ROOT/name;sha=file_hash(p);dest=ART/'history-originals'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(store.resolve(sha),dest);assert file_hash(dest)==sha;original.append({'original':ref(p),'restored':ref(dest)})
 write_json(ART/'history-readback.json',{'queries':rows,'originals':original,'nas_sha_verified':True,'coverage':'bounded exact original and adjacent family checks; incomplete legacy still unknown','candidate_targets_or_returns_computed':False})
 print(json.dumps({'receipt':ref(ART/'history-readback.json'),'queries':len(rows),'originals':len(original)},ensure_ascii=False))
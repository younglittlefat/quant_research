from common import *
import json, subprocess, shutil
from quant_research.adapters.central import CentralStore
l=MySQLResearchLedger(LANE,workspace=ROOT);store=CentralStore()
queries=['Base periodic rebalance','NAV premium mean reversion','SHIBOR volatility duration','gold bond conditional hedge','commodity cross sectional reversal']
names=['reports/research-fa91d164b6894a8398922c288d751f17/README.md','reports/research-fa91d164b6894a8398922c288d751f17/period-and-role-scope-note.md','reports/research-fa91d164b6894a8398922c288d751f17/candidates/AER252-01/plan.md','reports/research-fa91d164b6894a8398922c288d751f17/candidates/AER252-01/review.md','reports/research-41c5baf08bbc46178e128f78a08d5189/candidates/AER249-03/plan.md','reports/research-41c5baf08bbc46178e128f78a08d5189/candidates/AER249-03/review.md','reports/research-988dee38fadc4c3ea13ef931ea2c4c11/candidates/AER246-04/plan.md','reports/research-988dee38fadc4c3ea13ef931ea2c4c11/candidates/AER246-04/review.md','reports/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a/candidates/AER247-06/plan.md','reports/research-cb04ee0ae48d4e2ea13f89a3bfd4b04a/candidates/AER247-06/review.md','reports/research-1583e8987c014d4fa4baabee11314095/plan.md','docs/adaptive-etf-funding-development.md','docs/adaptive-etf-continuous-information-development.md','reports/second-pass-v1/items/A196-01.md','reports/second-pass-v1/items/A196-04.md','reports/second-pass-v1/items/A196-10.md']
with session.session_scope(l) as timer,timer.stage('central_exact_history_search_and_original_sha_readback'):
 qs=[]
 for i,q in enumerate(queries):
  path=ART/('history-query-'+str(i)+'.json'); z=subprocess.run([sys.executable,'-B','-m','quant_research.cli','storage','search','--lane',LANE,'--query',q,'--limit','3','--out',str(path)],capture_output=True); (ART/(path.stem+'.stdout.txt')).write_bytes(z.stdout);(ART/(path.stem+'.stderr.txt')).write_bytes(z.stderr);assert z.returncode==0,z.stderr;qs.append({'query':q,'ref':ref(path)})
 originals=[]
 for name in names:
  p=ROOT/name;assert p.exists(),name;sha=file_hash(p);dest=ART/'history-originals'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(store.resolve(sha),dest);assert file_hash(dest)==sha;originals.append({'original':ref(p),'restored':ref(dest),'nas_original':True})
 write_json(ART/'history-readback.json',{'queries':qs,'originals':originals,'coverage':'bounded lexical and exact original scope only; nohit is not novelty; unknown old contract gaps remain','candidate_targets_or_returns_computed':False})
 print(json.dumps({'queries':len(qs),'originals':len(originals),'ref':ref(ART/'history-readback.json')},ensure_ascii=False))
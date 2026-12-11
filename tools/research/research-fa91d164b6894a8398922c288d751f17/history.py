from common import *
import json,subprocess,shutil
from quant_research.adapters.central import CentralStore
l=MySQLResearchLedger(LANE,workspace=ROOT);store=CentralStore()
with session.session_scope(l) as timer,timer.stage("exact_history_originals_and_bounded_queries"):
 qs=("Base temporal averaging","index implied profitability","short financing composition","PMI change","ETF turnover shares")
 queries=[]
 for i,q in enumerate(qs):
  p=ART/("history-query-"+str(i)+".json");r=subprocess.run([sys.executable,"-B","-m","quant_research.cli","storage","search","--lane",LANE,"--query",q,"--limit","3","--out",str(p)],capture_output=True);(ART/(p.stem+".stdout.txt")).write_bytes(r.stdout);(ART/(p.stem+".stderr.txt")).write_bytes(r.stderr);assert r.returncode==0;queries.append({"query":q,"ref":ref(p)})
 names=["docs/adaptive-etf-continuous-information-development.md","docs/adaptive-etf-funding-development.md","src/quant_research/lanes/etf.py","src/quant_research/lanes/definitions.py","reports/second-pass-v1/items/A196-03.md","reports/second-pass-v1/items/A196-05.md","reports/second-pass-v1/items/A196-06.md","reports/research-82363f2af56c47d2acab6975598d0ac5/candidates/AER245-04/plan.md","reports/research-82363f2af56c47d2acab6975598d0ac5/candidates/AER245-04/review.md","reports/research-41c5baf08bbc46178e128f78a08d5189/candidates/AER249-02/plan.md","reports/research-41c5baf08bbc46178e128f78a08d5189/candidates/AER249-02/review.md","reports/research-35e290c358854afeb6c91e2e318ff156/README.md","reports/research-35e290c358854afeb6c91e2e318ff156/README-gate-clarification.md","reports/research-35e290c358854afeb6c91e2e318ff156/candidates/AER251-01/plan.md","reports/research-35e290c358854afeb6c91e2e318ff156/candidates/AER251-01/economic-addendum.md"]
 names += ["reports/research-"+run+"/candidates/AER"+roundn+"-"+str(j).zfill(2)+"/review.md" for run,roundn in [("387e53713dad4626bacb5eada2bcceba","250"),("35e290c358854afeb6c91e2e318ff156","251")] for j in range(1,6)]
 originals=[]
 for name in dict.fromkeys(names):
  p=ROOT/name;sha=file_hash(p);dest=ART/"history-originals"/name;dest.parent.mkdir(parents=True,exist_ok=True)
  try:shutil.copyfile(store.resolve(sha),dest);nas=True
  except Exception as e:
   if name.startswith("src/"):shutil.copyfile(p,dest);nas=False
   else:raise
  assert file_hash(dest)==sha;originals.append({"original":ref(p),"restored":ref(dest),"nas_original":nas})
 write_json(ART/"history-readback.json",{"queries":queries,"originals":originals,"coverage":"bounded lexical and exact original scope; nohit is not novelty; prior ledger gaps preserved","candidate_targets_or_returns_computed":False})
 print(json.dumps({"queries":len(queries),"originals":len(originals),"ref":ref(ART/"history-readback.json")},ensure_ascii=False))

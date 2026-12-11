"""Read previous AER225 central closeout and relevant originals by NAS SHA."""
from pathlib import Path
import shutil
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN="research-c2994209c37f41c9a99f1aba3e47c66f"
ART=ROOT/"artifacts/research-sessions"/RUN
OLD="research-33a4760ad59d4a6aae66a38d947b3687"
l=MySQLResearchLedger("adaptive_etf_rotation",workspace=ROOT)
body,revision=l.store.get("research_session","adaptive_etf_rotation/"+OLD)
assert body["status"]=="completed" and body["round_number"]==225
ref=body["closeout_ref"];close=read_json(l.store.resolve(ref["sha256"]))
rows=[]
for name,r in [("closeout.json",ref)]+[(d["path"].replace("/","__"),{"path":d["path"],"sha256":d["sha256"]})
 for d in close["documents"] if d["path"].endswith(("/README.md","/plan.md","/review.md"))]:
 p=ART/"history-originals"/"AER225"/name;p.parent.mkdir(parents=True,exist_ok=True)
 shutil.copyfile(l.store.resolve(r["sha256"]),p)
 assert file_hash(p)==r["sha256"]
 rows.append({"name":name,"original":r,"restored":session.reference(p)})
write_json(ART/"aer225-original-readback.json",{"run_id":OLD,"round_number":225,
 "session_revision":revision,"closeout_ref":ref,"documents":rows,
 "scope":"Central AER225 completed task and relevant original plan, README and candidate reviews by exact NAS SHA; no old outcome reclassified as independent."})
print({"run_id":OLD,"restored":len(rows),"closeout_sha":ref["sha256"]})
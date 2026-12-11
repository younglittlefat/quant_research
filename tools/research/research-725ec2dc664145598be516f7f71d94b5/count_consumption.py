"""Count actual AER232 role-path account events once, excluding NAS readback."""
from pathlib import Path
import json
from collections import Counter
from quant_research.adapters.storage import read_json,write_json
ROOT=Path.cwd().resolve();RUN="research-725ec2dc664145598be516f7f71d94b5"
ART=ROOT/"artifacts/research-sessions"/RUN;REPORT=ROOT/"reports"/RUN
ITEMS=[f"AER232-{i:02d}" for i in range(1,6)]
def events(paths):
 rows=[]
 for path in paths:
  for line in path.read_text(encoding="utf-8").splitlines():
   x=json.loads(line)
   if x.get("phase")=="account_result":
    rows.append({"account_id":x["account_id"],"cache_origin":x.get("cache_origin"),
     "new_accounts":x.get("new_accounts"),"reused_accounts":x.get("reused_accounts"),"source_path":str(path)})
 return rows
allrows=[];items=[]
for item in ITEMS:
 root=ART/"candidates"/item/"evaluation"
 rows=events(sorted((root/"run").glob("events-*.jsonl")));books=read_json(root/"accounts.json")
 assert len(rows)==len(books)==9,(item,len(rows),len(books))
 assert Counter(x["account_id"] for x in rows)==Counter(x["account_id"] for x in books.values())
 items.append({"item_id":item,"role_paths":len(rows),"new_accounts":sum(x["new_accounts"] for x in rows),
  "reused_accounts":sum(x["reused_accounts"] for x in rows),"unique_account_ids":len(set(x["account_id"] for x in rows)),
  "event_files":[str(p) for p in sorted((root/"run").glob("events-*.jsonl"))]})
 allrows.extend(rows)
representative=events(sorted((ART/"representative/delivery/evidence").glob("events-*.jsonl")))
assert len(representative)==1
summary={"run_id":RUN,"research":{"attempts":items,"role_path_events":len(allrows),
 "new_accounts":sum(x["new_accounts"] for x in allrows),"reused_accounts":sum(x["reused_accounts"] for x in allrows),
 "unique_account_ids":len(set(x["account_id"] for x in allrows)),
 "origins":dict(Counter(x["cache_origin"] for x in allrows))},
 "representative":{"events":1,"new_accounts":representative[0]["new_accounts"],
  "reused_accounts":representative[0]["reused_accounts"],"account_id":representative[0]["account_id"]},
 "scope":"Five complete nine-role attempts. Duplicate Base identity is not assumed cache saving; only actual account-result events count. NAS readback is not execution."}
assert summary["research"]["role_path_events"]==45
assert summary["research"]["new_accounts"]+summary["research"]["reused_accounts"]==45
write_json(REPORT/"receipts/account-consumption.json",summary)
print(summary["research"])
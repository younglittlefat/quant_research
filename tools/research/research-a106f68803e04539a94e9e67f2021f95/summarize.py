"""AER229 compact native-account results for five full attempts."""
from pathlib import Path
from quant_research.adapters.storage import read_json,write_json
ROOT=Path.cwd().resolve();RUN="research-a106f68803e04539a94e9e67f2021f95"
ART=ROOT/"artifacts/research-sessions"/RUN;REPORT=ROOT/"reports"/RUN
ITEMS=[f"AER229-{i:02d}" for i in range(1,6)]
rows=[]
for item in ITEMS:
 out=ART/"candidates"/item/"evaluation"
 review=read_json(out/"development-review.json");result=read_json(out/"result.json")
 rows.append({"item_id":item,"trial_id":read_json(ART/"candidates"/item/"registered-plan.json")["trial_id"],
  "status":result["status"],"role_accounts":len(read_json(out/"accounts.json")),
  "metrics":{k:v["metrics"] for k,v in review["roles"].items()},"comparisons":review["comparisons"],
  "gates":{k:{"passed":v["passed"],"interventions":v["evidence"]["interventions"],
   "effective_interventions":v["evidence"]["effective_interventions"],
   "active_days":v["evidence"]["active_days"],
   "power_for_1pp":v["evidence"]["power_planning"]["power_for_1pp"]} for k,v in result["gates"].items()},
  "economic_decision":read_json(REPORT/"candidates"/item/"analysis.json")["decision"]})
assert all(x["role_accounts"]==9 for x in rows)
write_json(REPORT/"summary.json",{"run_id":RUN,"round_number":229,
 "cohort":["2021-07-01","2023-12-29"],"sessions":609,"initial_cash":50000,
 "full_attempts":rows,"candidate_count_semantics":"Five distinct frozen candidates, five complete nine-role comparisons, five economic reviews.",
 "qualification":"Exposed historical comparison only. Original effect, power, risk, stress, PIT, capacity and independent confirmation gates unchanged."})
print({"full_attempts":len(rows),"normal_returns_pct":{x["item_id"]:round(100*x["metrics"]["information:normal"]["annual_return"],3) for x in rows}})
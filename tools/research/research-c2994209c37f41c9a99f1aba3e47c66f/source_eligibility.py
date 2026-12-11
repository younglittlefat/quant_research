"""Record the existing admitted ETF carriers' actual quote and eligibility coverage."""
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import Snapshot,read_json,write_json
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN="research-c2994209c37f41c9a99f1aba3e47c66f";ART=ROOT/"artifacts/research-sessions"/RUN
m=read_json(ART/"contract.json");s=read_json(ART/"source-check.json");units=read_json(ART/"source-units-window.json")
selected=list(units["rows"])
assert len(selected)==11 and set(selected).issubset(set(m["constraints"]["assets"]))
with Snapshot.reuse_scope():
 q=Snapshot(m["benchmarks"]["deployed"]["config"]["snapshot_root"]).table("etf_quotes")
 q=q.loc[(q.trade_date>="2021-07-01")&(q.trade_date<="2023-12-29")&q.ts_code.isin(selected)]
 rows={}
 for code in selected:
  x=q.loc[q.ts_code==code]
  assert len(x)==609 and x.eligible.all() and x.raw_open.notna().all() and x.raw_close.notna().all()
  assert (x.raw_open>0).all() and (x.raw_close>0).all()
  rows[code]={"quote_rows":len(x),"eligible_days":int(x.eligible.sum()),"raw_open_missing":int(x.raw_open.isna().sum()),
   "raw_close_missing":int(x.raw_close.isna().sum()),"minimum_raw_open_cny":float(x.raw_open.min()),
   "first_trade_date":str(x.trade_date.iloc[0]),"last_trade_date":str(x.trade_date.iloc[-1]),
   "source_family":str(x.family.iloc[-1])}
 write_json(ART/"source-eligibility.json",{"contract_ref":session.reference(ART/"contract.json"),
  "source_ref":session.reference(ART/"source-check.json"),"units_ref":session.reference(ART/"source-units-window.json"),
  "rows":rows,"scope":"Only eleven preselected existing admitted carriers. Revised retained quote eligibility and 609-day raw open coverage; exact opening depth and first-vintage PIT are not certified."})
 print(rows)
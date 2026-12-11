from pathlib import Path
import sys
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,Snapshot
from quant_research.continuity import session
from quant_research.lanes import aer_actual
ROOT=Path.cwd().resolve();RUN="research-c2994209c37f41c9a99f1aba3e47c66f"
ART=ROOT/"artifacts/research-sessions"/RUN;REPORT=ROOT/"reports"/RUN
sys.path.insert(0,str(ROOT/"tools/research/research-3ca2a28961a14363ab020bab0fbc892d"))
sys.path.insert(0,str(ROOT/"tools/research"/RUN))
import provider_v4 as old
import provider as new
m=read_json(ART/"contract.json");s=read_json(ART/"source-check.json")
r=pd.read_parquet(s["returns"]["path"]).set_index("trade_date");r.index=pd.to_datetime(r.index)
o=pd.read_parquet(s["observed"]["path"]).set_index("trade_date");o.index=pd.to_datetime(o.index)
with Snapshot.reuse_scope():
 b=aer_actual.prepare({"workspace":ROOT,"config":m["benchmarks"]["deployed"]["config"],
 "window":{"start":"2021-07-01","end":"2023-12-29"},"constraints":m["constraints"],"execution":m["execution"]})["targets"]
 rows=[]
 for item,newkind,oldkind in [("AER227-01","stress_dividend_substitution","bond_pair_stress_veto"),
                             ("AER227-02","commodity_gold_share","gold_bond_relative_momentum")]:
  current,_=new.generate(b,r,o,newkind);parent,_=old.generate(b,r,o,oldkind)
  a=current["matched"].to_numpy();z=parent["information"].to_numpy()
  assert a.shape==z.shape==(609,44)
  assert np.array_equal(a,z),(item,float(np.max(np.abs(a-z))))
  rows.append({"item_id":item,"direct_parent_kind":oldkind,"parent_generator_ref":session.reference(Path(old.__file__)),
   "candidate_generator_ref":session.reference(Path(new.__file__)),"equal_cells":int(a.size),
   "max_absolute_difference":0.,"cohort":"2021-07-01..2023-12-29",
   "scope":"Frozen direct-parent target equality only; no parent native account replay or profit claim."})
write_json(REPORT/"receipts/direct-parent-target-identity.json",{"rows":rows,"source_ref":session.reference(ART/"source-check.json")})
print(rows)
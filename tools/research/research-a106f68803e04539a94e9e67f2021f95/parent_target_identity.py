"""Verify two AER229 necessary controls against original AER228 frozen candidate target generators."""
from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,Snapshot
from quant_research.continuity import session
from quant_research.lanes import aer_actual
ROOT=Path.cwd().resolve();RUN="research-a106f68803e04539a94e9e67f2021f95"
ART=ROOT/"artifacts/research-sessions"/RUN;REPORT=ROOT/"reports"/RUN
old_path=ROOT/"tools/research/research-d0cdf2d5405b44b0bc19731a2ddba6c7/provider.py"
new_path=ROOT/"tools/research"/RUN/"provider.py"
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
old=load("aer228_original_provider",old_path);new=load("aer229_provider",new_path)
m=read_json(ART/"contract.json");s=read_json(ART/"source-check.json")
r=pd.read_parquet(s["returns"]["path"]).set_index("trade_date");r.index=pd.to_datetime(r.index)
o=pd.read_parquet(s["observed"]["path"]).set_index("trade_date");o.index=pd.to_datetime(o.index)
with Snapshot.reuse_scope():
 b=aer_actual.prepare({"workspace":ROOT,"config":m["benchmarks"]["deployed"]["config"],
 "window":{"start":"2021-07-01","end":"2023-12-29"},"constraints":m["constraints"],"execution":m["execution"]})["targets"]
 rows=[]
 for item,newkind,oldkind in [("AER229-01","coal_output_capture","steel_input_margin"),
                              ("AER229-02","dividend_equity_carry","equity_stress_duration")]:
  current,_=new.generate(b,r,o,newkind);parent,_=old.generate(b,r,o,oldkind)
  a=current["matched"].to_numpy();z=parent["information"].to_numpy()
  assert a.shape==z.shape==(609,44)
  assert np.array_equal(a,z),(item,float(np.max(np.abs(a-z))))
  rows.append({"item_id":item,"direct_parent_kind":oldkind,"parent_generator_ref":session.reference(old_path),
   "candidate_generator_ref":session.reference(new_path),"equal_cells":int(a.size),
   "max_absolute_difference":0.,"cohort":"2021-07-01..2023-12-29",
   "scope":"Frozen direct-parent target equality only; no parent native account replay or profit claim."})
write_json(REPORT/"receipts/direct-parent-target-identity.json",{"rows":rows,"source_ref":session.reference(ART/"source-check.json")})
print(rows)
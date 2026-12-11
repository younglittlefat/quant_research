from pathlib import Path
import importlib.util,json
import pandas as pd
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
ROOT=Path.cwd().resolve();RUN='research-aee5a528de5740fd88718f5b67d62df8';ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
parent=ROOT/'tools/research/research-1a74de7e680c4d6797bff8270c237f8c/provider_extension.py'
spec=importlib.util.spec_from_file_location('aer223_frozen_parent',parent);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
s=read_json(ART/'source-check.json');r=pd.read_parquet(s['returns']['path']).set_index('trade_date');seen=pd.read_parquet(s['observed']['path']).set_index('trade_date')
rows=[]
for item,kind,old in [('AER224-06','quiet_switch','AER223-06'),('AER224-02','relative_equity_full','AER223-08')]:
 root=ART/'candidates'/item/'evaluation'
 def panel(name):
  f=pd.read_parquet(root/name);f.trade_date=pd.to_datetime(f.trade_date);return f.set_index('trade_date')
 base=panel('targets-deployed.parquet');current=panel('targets-matched.parquet');targets,_=module.generate(base,r,seen,kind)
 pd.testing.assert_frame_equal(current,targets['information'])
 rows.append({'candidate':item,'exact_direct_parent':old,'matched_targets':session.reference(root/'targets-matched.parquet'),'all_609x44_targets_exactly_equal':True,'original_provider':session.reference(parent),'original_kind':kind,'account_replays':0})
write_json(REPORT/'receipts/direct-parent-target-identity.json',{'rows':rows,'scope':'Execute only the pure historical frozen generate interface from its unchanged source and compare every target; no old setup/refresh, no central economic run or historical account replay.'})
print(json.dumps(rows,ensure_ascii=False))

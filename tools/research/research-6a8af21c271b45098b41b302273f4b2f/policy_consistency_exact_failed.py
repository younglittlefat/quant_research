"""Pretarget comparison of before/after source-column filtering, no ranks."""
from pathlib import Path
import importlib.util,warnings
import numpy as np
import pandas as pd
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.adapters.storage import write_json,file_hash
import policy
spec=importlib.util.spec_from_file_location('fire69_before_valid_mask',Path(__file__).with_name('policy_draft_v2_before_valid_mask.py'))
before=importlib.util.module_from_spec(spec);spec.loader.exec_module(before)
a=FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),initial_cash=1e6))
f,e=policy.sources(a);amount,same=policy.amount_source(a)
days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
rows=[]
for day in days:
    for key in policy.KEYS:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',RuntimeWarning)
            p1,s1=before.pool(key,f,day,e,a.market,amount,same,score=False)
        p2,s2=policy.pool(key,f,day,e,a.market,amount,same,score=False)
        assert p1.ts_code.tolist()==p2.ts_code.tolist() and s1==s2,(day,key)
        cols=[c for c in p2.columns if c.endswith('_raw')]
        np.testing.assert_allclose(p1[cols].to_numpy(),p2[cols].to_numpy(),rtol=0,atol=0,equal_nan=True)
        rows.append({'formation':str(day.date()),'key':key,'stocks':len(p2),'raw_columns':cols,'exact_raw_equal':True})
    print(day.date(),'five pools and raw exact equality',flush=True)
write_json(policy.OUT/'policy-consistency-v1.json',{'run_id':policy.RUN,'rows':rows,'old_policy_sha256':file_hash(Path(before.__file__)),'final_policy_sha256':file_hash(Path(policy.__file__)),'exact_source_pool_raw_equal':True,'targets_generated':False,'rankings_generated':False,'returns_observed':False,'warning_handling':'Original diagnostic warnings preserved in source-check-v1 stdout; old all-invalid columns locally warning-suppressed only for this equality check.'})

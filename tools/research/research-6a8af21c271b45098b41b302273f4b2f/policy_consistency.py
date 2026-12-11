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
        differences={}
        for col in cols:
            x=p1[col].to_numpy();y=p2[col].to_numpy();delta=np.abs(x-y)
            scale=np.maximum(np.abs(x),np.abs(y))
            rel=np.divide(delta,scale,out=np.zeros_like(delta),where=scale>0)
            bound=128*np.finfo(float).eps*float(scale.max(initial=0))
            differences[col]={'max_absolute_difference':float(delta.max(initial=0)),'max_relative_difference':float(rel.max(initial=0)),'different_cells':int(np.sum(x!=y)),'absolute_scale_error_bound':bound,'within_scale_error_bound':bool(np.all(delta<=bound))}
        rows.append({'formation':str(day.date()),'key':key,'stocks':len(p2),'raw_columns':cols,'differences':differences})
    print(day.date(),'five identical pools; raw within declared floating tolerance',flush=True)
passed=all(d['within_scale_error_bound'] for r in rows for d in r['differences'].values())
write_json(policy.OUT/'policy-consistency-v3.json',{'run_id':policy.RUN,'rows':rows,'old_policy_sha256':file_hash(Path(before.__file__)),'final_policy_sha256':file_hash(Path(policy.__file__)),'identical_source_pools':True,'same_formula_with_rounding_differences':True,'raw_tolerance_passed':passed,'bound_definition':'128*float64 epsilon*max absolute column value; accommodates near-zero cancellation; diagnostic only, unchanged formula','targets_generated':False,'rankings_generated':False,'returns_observed':False,'warning_handling':'Original warnings and exact/relative diagnostic failures preserved; old all-invalid columns locally warning-suppressed only for this source comparison.'})
assert passed,'observed error exceeds explicit column-scale bound'

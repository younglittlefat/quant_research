"""FIRE56 source feasibility only; no account or return calculation."""
from pathlib import Path
import importlib.util
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OLD = ROOT/'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
spec = importlib.util.spec_from_file_location('fire55_study', OLD)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
a = prior.FIRERound6(prior.Context(prior.SNAPSHOTS, initial_cash=1e6))
f = prior.features(a)
days = pd.DatetimeIndex(sorted(f.formation_date.unique()))
days = days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
g = f[f.formation_date.isin(days)].copy()
snap = a.context.snapshot('stocks')
tables = ['balance_detail','cashflow','income_detail','indicator','formation_features']
out = {'days':[str(d.date()) for d in days], 'rows':len(g), 'tables':{}, 'coverage':{}, 'returns_observed':False}
for table in tables:
    obj = snap.table(table)
    out['tables'][table] = list(obj.columns)
for c in f.columns:
    if any(s in c.lower() for s in ['cash','pay','liab','asset','debt','capex','paid','momentum','revenue','profit','inven']):
        col=g[c]
        if pd.api.types.is_numeric_dtype(col):
            out['coverage'][c]={'non_null':int(col.notna().sum()),'positive':int(col.gt(0).sum()),
                                'min':float(col.min()) if col.notna().any() else None,
                                'median':float(col.median()) if col.notna().any() else None,
                                'max':float(col.max()) if col.notna().any() else None}
path=ROOT/'artifacts/research-sessions/research-c3171e3edafa4ca8afc1e0bb8ebac48b/source-probe.json'
path.parent.mkdir(parents=True,exist_ok=True)
path.write_text(json.dumps(out,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
print('source probe',path,'days',len(days),'rows',len(g))
for k,v in out['tables'].items(): print(k, v)

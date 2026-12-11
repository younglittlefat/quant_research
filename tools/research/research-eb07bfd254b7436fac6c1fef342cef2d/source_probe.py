"""Read-only FIRE58 source inventory before mechanism design or target generation."""
from pathlib import Path
import importlib.util
import json

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
OLD = ROOT / 'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
spec = importlib.util.spec_from_file_location('fire55_source_dependency', OLD)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
a = FIRERound6(Context(prior.SNAPSHOTS, initial_cash=1e6))
snap = a.context.snapshot('stocks')
names = ['formation_features','income_detail','balance_detail','cashflow_detail','cashflow','indicator']
out = {'snapshot': str(prior.SNAPSHOTS), 'tables': {}}
for name in names:
    try:
        frame = snap.table(name)
        needles = ('sale', 'cash', 'receiv', 'due', 'liab', 'money', 'staff', 'tax', 'pay', 'loan', 'borrow', 'debt', 'oper', 'revenue')
        selected = [c for c in frame.columns if any(n in c.lower() for n in needles)]
        out['tables'][name] = {
            'rows': len(frame), 'all_columns': list(frame.columns),
            'selected_nonnull': {c: int(frame[c].notna().sum()) for c in selected},
            'date_columns': [c for c in frame.columns if any(n in c.lower() for n in ('date','ann','f_ann'))],
        }
    except Exception as exc:
        out['tables'][name] = {'error': repr(exc)}
print(json.dumps(out, ensure_ascii=False, indent=2, default=str))

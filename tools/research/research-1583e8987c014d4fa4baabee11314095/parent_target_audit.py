"""Compare current matched targets to original frozen parent code without inspecting returns."""
from pathlib import Path
import importlib.util
import json
import sys
import numpy as np
import pandas as pd

ROOT = Path.cwd().resolve()
RUN = 'research-1583e8987c014d4fa4baabee11314095'
ART = ROOT / 'artifacts/research-sessions' / RUN
CODE = ROOT / 'tools/research' / RUN
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(CODE))
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session
from quant_research.lanes import aer_actual
from provider import generate


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mandate = read_json(ART / 'contract.json')
source = read_json(ART / 'source-check.json')
base = aer_actual.prepare({
    'workspace': ROOT, 'config': mandate['benchmarks']['deployed']['config'],
    'window': read_json(ART / 'frozen-designs.json')['window'],
    'constraints': mandate['constraints'], 'execution': mandate['execution']})['targets']
r = pd.read_parquet(source['returns']['path']).set_index('trade_date')
r.index = pd.to_datetime(r.index)
seen = pd.read_parquet(source['observed']['path']).set_index('trade_date')
seen.index = pd.to_datetime(seen.index)
q = pd.read_parquet(ART / 'quote-panel.parquet').set_index('trade_date')
q.index = pd.to_datetime(q.index)
checks = []
for item, kind, old_run, old_kind, old_role, old_quotes in (
    ('AER235-01', 'range_dividend_substitution', 'research-83106ab18190477b91e5c172c35b33a3',
     'intraday_range_shock', 'information', q.loc[q.ts_code.eq('159919.SZ')].drop(columns='ts_code')),
    ('AER235-02', 'duration_cost_hurdle', 'research-725ec2dc664145598be516f7f71d94b5',
     'duration_loss_defense', 'information', None),
):
    old_path = ROOT / 'tools/research' / old_run / 'provider.py'
    old = load(old_path, 'original_' + item.replace('-', '_'))
    historical_replay, old_receipt = old.generate(base, r, seen, old_quotes, old_kind)
    current, receipt = generate(base, r, seen, q, kind)
    a = current['matched'].to_numpy(float)
    b = historical_replay[old_role].to_numpy(float)
    absdiff = np.abs(a - b)
    differing = np.any(absdiff > 1e-12, axis=1)
    current_ready = receipt.risk_ready.to_numpy(bool)
    old_ready = old_receipt.risk_ready.to_numpy(bool)
    row = {
        'item_id': item, 'historical_run': old_run, 'original_code_ref': session.reference(old_path),
        'old_kind': old_kind, 'old_role': old_role,
        'comparison': 'current matched target versus original frozen provider code replay on current retained source',
        'sessions': len(base), 'target_cells': int(a.size),
        'max_abs_weight_difference': float(absdiff.max()),
        'differing_sessions': int(differing.sum()),
        'first_differing_session': str(base.index[differing][0].date()) if differing.any() else None,
        'risk_ready_disagree': int(np.count_nonzero(current_ready != old_ready)),
        'identical_at_1e_12': not bool(differing.any()),
        'limit': 'Original historical generated target bytes unavailable locally; this proves code replay identity on current retained source only, not historical artifact byte identity.'
    }
    checks.append(row)
write_json(ART / 'parent-target-replay-audit.json', {'rows': checks, 'returns_inspected': False,
    'source_ref': session.reference(ART / 'source-check.json'),
    'base_ref': session.reference(ART / 'base-gross-readiness.json')})
print(json.dumps(checks, ensure_ascii=False))

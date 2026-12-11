"""Verify AER230 direct-parent controls against original frozen generators."""
from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, Snapshot
from quant_research.continuity import session
from quant_research.lanes import aer_actual

ROOT = Path.cwd().resolve()
RUN = 'research-0df4abb9548a4e4192b90a07c4f0f467'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
CODE = ROOT / 'tools/research' / RUN


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


parent_229_path = ROOT / 'tools/research/research-a106f68803e04539a94e9e67f2021f95/provider.py'
parent_228_path = ROOT / 'tools/research/research-d0cdf2d5405b44b0bc19731a2ddba6c7/provider.py'
current_v2_path = CODE / 'provider_v2.py'
current_v1_path = CODE / 'provider.py'
old229 = load('aer229_original_provider', parent_229_path)
old228 = load('aer228_original_provider', parent_228_path)
new_v2 = load('aer230_v2_provider', current_v2_path)
new_v1 = load('aer230_v1_provider', current_v1_path)
mandate = read_json(ART / 'contract.json')
source = read_json(ART / 'source-check.json')
returns = pd.read_parquet(source['returns']['path']).set_index('trade_date')
returns.index = pd.to_datetime(returns.index)
observed = pd.read_parquet(source['observed']['path']).set_index('trade_date')
observed.index = pd.to_datetime(observed.index)
with Snapshot.reuse_scope():
    base = aer_actual.prepare({'workspace': ROOT,
        'config': mandate['benchmarks']['deployed']['config'],
        'window': {'start': '2021-07-01', 'end': '2023-12-29'},
        'constraints': mandate['constraints'], 'execution': mandate['execution']})['targets']
    rows = []
    specifications = [
        ('AER230-01', new_v2, 'healthcare_sovereign_mix', old229,
         'defensive_sector_pair', current_v2_path, parent_229_path),
        ('AER230-02', new_v1, 'metal_duration_drawdown', old228,
         'gold_bond_covariance', current_v1_path, parent_228_path),
    ]
    for item, new_module, new_kind, old_module, old_kind, new_path, old_path in specifications:
        current, _ = new_module.generate(base, returns, observed, new_kind)
        parent, _ = old_module.generate(base, returns, observed, old_kind)
        actual = current['matched'].to_numpy()
        expected = parent['information'].to_numpy()
        assert actual.shape == expected.shape == (609, 44)
        assert np.array_equal(actual, expected), (item, float(np.max(np.abs(actual - expected))))
        rows.append({'item_id': item, 'direct_parent_kind': old_kind,
                     'parent_generator_ref': session.reference(old_path),
                     'candidate_generator_ref': session.reference(new_path),
                     'equal_cells': int(actual.size), 'max_absolute_difference': 0.0,
                     'cohort': '2021-07-01..2023-12-29',
                     'scope': 'Frozen direct-parent target equality; no historical account rescaling or profit inference.'})
write_json(REPORT / 'receipts/direct-parent-target-identity.json',
           {'rows': rows, 'source_ref': session.reference(ART / 'source-check.json')})
print(rows)

"""Replay exact AER238 direct-parent formulas on the same retained source."""
from pathlib import Path
import importlib.util
import json
import sys
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session
from quant_research.lanes import aer_actual

ROOT = Path.cwd().resolve()
RUN = 'research-d7b0812e5f544f8b8b2f8082bfcf3264'
ART = ROOT / 'artifacts/research-sessions' / RUN
REPORT = ROOT / 'reports' / RUN
CODE = ROOT / 'tools/research' / RUN
sys.path.insert(0, str(CODE))
from provider import generate, quote_panels
from provider_v2 import generate as generate_v2
old_file = ROOT / 'tools/research/research-030dcc16d5c24af19113c098cff714ab/provider.py'
spec = importlib.util.spec_from_file_location('aer238_frozen_parent', old_file)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
mandate = read_json(ART / 'contract.json')
source = read_json(ART / 'source-check.json')
returns = pd.read_parquet(source['returns']['path']).set_index('trade_date')
observed = pd.read_parquet(source['observed']['path']).set_index('trade_date')
for frame in (returns, observed):
    frame.index = pd.to_datetime(frame.index)
quotes = pd.read_parquet(ART / 'quote-panel.parquet')
ranges, amounts = quote_panels(quotes)
old_ranges = old.range_panel(quotes)
prepared = aer_actual.prepare({
    'workspace': ROOT, 'config': mandate['benchmarks']['deployed']['config'],
    'window': {'start': '2021-07-01', 'end': '2023-12-29'},
    'constraints': mandate['constraints'], 'execution': mandate['execution']})
base = prepared['targets']
rows = []
for item, kind, generator, parent_kind in (
        ('AER239-01', 'gold_breadth_defense', generate, 'breadth_exit'),
        ('AER239-02', 'turnover_venue', generate_v2, 'venue_range')):
    candidate, _ = generator(base, returns, observed, kind, ranges, amounts)
    parent, _ = old.generate(base, returns, observed, parent_kind, old_ranges)
    new = candidate['matched'].to_numpy(float)
    previous = parent['information'].to_numpy(float)
    maximum = float(np.max(np.abs(new - previous)))
    assert maximum == 0.0, (item, maximum)
    rows.append({'item_id': item, 'direct_parent_kind': parent_kind,
                 'old_provider_ref': session.reference(old_file),
                 'target_cells': int(new.size), 'maximum_absolute_gap': maximum,
                 'scope': 'Exact frozen AER238 target replay on current retained source; historical target-file byte identity is not claimed.'})
write_json(ART / 'parent-target-replay-audit.json', {'rows': rows})
write_json(REPORT / 'receipts/parent-target-replay-summary.json', {
    'rows': rows, 'full_ref': session.reference(ART / 'parent-target-replay-audit.json')})
print(json.dumps({'direct_parents': len(rows), 'cells_each': rows[0]['target_cells'],
                  'maximum_gap': max(x['maximum_absolute_gap'] for x in rows)}, ensure_ascii=False))
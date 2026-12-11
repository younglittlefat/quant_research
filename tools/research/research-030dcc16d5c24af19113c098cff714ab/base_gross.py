"""Read-only Base gross target and lot-envelope feasibility before candidate freeze."""
from pathlib import Path
import json
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.lanes import aer_actual

ROOT = Path.cwd().resolve()
RUN = 'research-030dcc16d5c24af19113c098cff714ab'
ART = ROOT / 'artifacts/research-sessions' / RUN
mandate = read_json(ART / 'contract.json')
selected = read_json(ART / 'selected-sources.json')
prepared = aer_actual.prepare({
    'workspace': ROOT,
    'config': mandate['benchmarks']['deployed']['config'],
    'window': {'start': '2021-07-01', 'end': '2023-12-29'},
    'constraints': mandate['constraints'],
    'execution': mandate['execution'],
})
base = prepared['targets']
assert base.shape == (609, 44)
gross = base.sum(axis=1)
positive = gross[gross > 0]
report = {
    'base_target_only': True,
    'candidate_target_or_return_computed': False,
    'first_positive_base_date': str(positive.index[0]),
    'first_positive_base_gross': float(positive.iloc[0]),
    'gross_quantiles': {str(q): float(gross.quantile(q)) for q in (0, .1, .25, .5, .75, .9, 1)},
    'gross_positive_days': len(positive),
    'cash_equivalent_median_cny': float(50000 * gross.median()),
    'lot_max_cny': {c: v['one_lot_open_max_cny'] for c, v in selected['rows'].items()},
    'bond_5y_lot_max_cny': selected['rows']['511010.SH']['one_lot_open_max_cny'],
    'bond_10y_lot_max_cny': selected['rows']['511260.SH']['one_lot_open_max_cny'],
    'interpretation': 'Lot maximum is a necessary envelope only. Candidate risk cap and actual price/order execution require later frozen target and native account check.',
}
write_json(ART / 'base-gross-readiness.json', report)
print(json.dumps(report, ensure_ascii=False))
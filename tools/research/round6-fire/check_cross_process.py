"""Compare six separately launched real Base engineering replays exactly."""
import json
from pathlib import Path
import pandas as pd
from quant_research.adapters.storage import RunStore, write_json

root = Path(__file__).resolve().parents[3]/'artifacts/round6-fire'
a = json.loads((root/'base-engineering-v3/results.json').read_text())
b = json.loads((root/'base-engineering-v4/results.json').read_text())
sa = RunStore(root/'base-engineering-v3/actual')
sb = RunStore(root/'base-engineering-v4/actual')
rows = []
for x, y in zip(a, b):
    assert x['scenario'] == y['scenario']
    ax, by = x['account'], y['account']
    assert ax['identity'] == by['identity']
    ta, _ = sa.load_account(ax['account_id'], ax['identity'], required=True)
    tb, _ = sb.load_account(by['account_id'], by['identity'], required=True)
    for name in ta:
        pd.testing.assert_frame_equal(ta[name], tb[name], check_exact=True)
    rows.append({'scenario': x['scenario'], 'tables': len(ta), 'exact': True})
write_json(root/'cross-process-parity.json', {'status': 'passed', 'pairs': rows})
print(rows)

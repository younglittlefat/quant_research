"""Return-blind carrier coverage, identity unit, and 100-share lot feasibility."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

from quant_research.adapters.storage import Snapshot, read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-030dcc16d5c24af19113c098cff714ab'
ART = ROOT / 'artifacts/research-sessions' / RUN
CODES = (
    '159919.SZ', '510300.SH', '510500.SH', '159920.SZ', '510880.SH', '511010.SH', '511260.SH',
    '512480.SH', '512880.SH', '512800.SH', '512660.SH',
    '159928.SZ', '512170.SH', '518880.SH',
)
mandate = read_json(ART / 'contract.json')
source = read_json(ART / 'source-check.json')
inventory = read_json(ART / 'source-inventory.json')
assert set(CODES).issubset(set(mandate['constraints']['assets']))
returns = pd.read_parquet(source['returns']['path']).set_index('trade_date')
observed = pd.read_parquet(source['observed']['path']).set_index('trade_date')
with Snapshot.reuse_scope():
    quotes = Snapshot(mandate['benchmarks']['deployed']['config']['snapshot_root']).table('etf_quotes')
rows = {}
for code in CODES:
    r = returns.loc['2021-07-01':'2023-12-29', code]
    o = observed.loc['2021-07-01':'2023-12-29', code].astype(bool)
    q = quotes[(quotes.ts_code == code) &
               (quotes.trade_date >= '2021-07-01') &
               (quotes.trade_date <= '2023-12-29')]
    assert len(r) == len(o) == len(q) == 609, code
    assert r.notna().all() and r.gt(-1).all() and o.all(), code
    assert q.eligible.all() and q.observed_quote.all(), code
    assert np.isfinite(q.raw_open).all() and q.raw_open.gt(0).all(), code
    assert np.isfinite(q.raw_close).all() and q.raw_close.gt(0).all(), code
    assert inventory['rows'][code]['eligible'] == 609
    rows[code] = {
        'family': str(q.family.iloc[-1]),
        'return_missing': int(r.isna().sum()),
        'observed_false': int((~o).sum()),
        'quote_rows': len(q),
        'eligible_days': int(q.eligible.sum()),
        'raw_open_min_cny_per_share': float(q.raw_open.min()),
        'raw_open_max_cny_per_share': float(q.raw_open.max()),
        'one_lot_open_max_cny': float(q.raw_open.max() * 100.0),
        'return_min_decimal': float(r.min()),
        'return_max_decimal': float(r.max()),
        'first_possible_63_session_risk': str(r.index[62]),
    }
write_json(ART / 'selected-sources.json', {
    'codes': list(CODES), 'rows': rows,
    'source_ref': session.reference(ART / 'source-check.json'),
    'inventory_ref': session.reference(ART / 'source-inventory.json'),
    'return_units': 'corporate-action-aware daily decimal, not percentage',
    'quote_units': 'CNY/share, 100 shares per execution lot',
    'window': '2021-07-01..2023-12-29; 609 official sessions',
    'information_clock': 'formation T close; T+1/T+2 raw open execution; first vintage/open depth uncertified',
    'candidate_targets_computed': False, 'candidate_returns_computed': False,
})
print(json.dumps({'selected': len(CODES),
                  'all_609_eligible': all(v['eligible_days'] == 609 for v in rows.values()),
                  'lot_max_cny': {k: round(v['one_lot_open_max_cny'], 2) for k, v in rows.items()}},
                 ensure_ascii=False))
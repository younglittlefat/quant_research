"""收益前的载体、单位、窗口和现有准入核验。"""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import Snapshot, read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-b6236fd1897e41b797c8c23148980d9f'
ART = ROOT / 'artifacts/research-sessions' / RUN
CODES = ('159919.SZ', '518880.SH', '512660.SH', '511260.SH',
         '159920.SZ', '159922.SZ', '159915.SZ', '510880.SH',
         '512480.SH', '512700.SH')
m = read_json(ART / 'contract.json')
s = read_json(ART / 'source-check.json')
assert set(CODES).issubset(set(m['constraints']['assets']))
r = pd.read_parquet(s['returns']['path']).set_index('trade_date')
o = pd.read_parquet(s['observed']['path']).set_index('trade_date')
with Snapshot.reuse_scope():
    snap = Snapshot(m['benchmarks']['deployed']['config']['snapshot_root'])
    q = snap.table('etf_quotes')
    try:
        basic = snap.table('etf_basic')
    except (KeyError, FileNotFoundError):
        basic = None
rows = {}
for code in CODES:
    x = r.loc['2021-07-01':'2023-12-29', code]
    obs = o.loc['2021-07-01':'2023-12-29', code]
    px = q[(q.ts_code == code) & (q.trade_date >= '2021-07-01') & (q.trade_date <= '2023-12-29')]
    assert len(x) == len(obs) == len(px) == 609
    assert x.notna().all() and x.gt(-1).all() and obs.astype(bool).all()
    assert px.eligible.all() and px.raw_open.notna().all() and px.raw_close.notna().all()
    assert px.raw_open.gt(0).all() and px.raw_close.gt(0).all()
    names = []
    if basic is not None and 'ts_code' in basic:
        b = basic[basic.ts_code == code]
        for column in ('name', 'fund_name'):
            if column in b and len(b):
                names = sorted(set(str(v) for v in b[column].dropna()))
                break
    rows[code] = {'family': str(px.family.iloc[-1]), 'names': names,
                  'return_missing': int(x.isna().sum()), 'observed_false': int((~obs.astype(bool)).sum()),
                  'quote_rows': len(px), 'eligible_days': int(px.eligible.sum()),
                  'raw_open_min_cny_per_share': float(px.raw_open.min()),
                  'raw_open_max_cny_per_share': float(px.raw_open.max()),
                  'one_lot_open_max_cny': 100.0 * float(px.raw_open.max()),
                  'return_min_decimal': float(x.min()), 'return_max_decimal': float(x.max()),
                  'first_possible_63_session_risk': str(x.index[62])}
report = {'codes': list(CODES), 'rows': rows, 'source_ref': session.reference(ART / 'source-check.json'),
          'contract_ref': session.reference(ART / 'contract.json'),
          'return_units': 'corporate-action aware daily decimal, not percent',
          'quote_units': 'CNY per share, 100 shares per execution lot',
          'window': '2021-07-01..2023-12-29, 609 official sessions',
          'information_clock': 'formation-close observed prefix; T+1/T+2 raw open proxies; first vintage and exact opening capacity uncertified',
          'candidate_targets_computed': False, 'candidate_returns_computed': False}
write_json(ART / 'selected-sources.json', report)
print(json.dumps({'selected': len(CODES), 'families': sorted(set(v['family'] for v in rows.values())),
                  'all_609_eligible': all(v['eligible_days'] == 609 for v in rows.values())}, ensure_ascii=False))
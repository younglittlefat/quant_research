"""从已存的 Tushare etf_basic 原件按 SHA 核拟用载体身份。"""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-d7b0812e5f544f8b8b2f8082bfcf3264'
ART = ROOT / 'artifacts/research-sessions' / RUN
old = read_json(ROOT / 'reports/research-0df4abb9548a4e4192b90a07c4f0f467/receipts/actual-target-audit.json')
refs = [v['evidence_ref'] for v in old['preflight']['permission_receipts'] if v['endpoint'] == 'etf_basic']
assert len(refs) == 1
ref = refs[0]
path = Path(ref['path'])
assert file_hash(path) == ref['sha256']
basic = pd.read_parquet(path)
codes = read_json(ART / 'selected-sources.json')['codes']
assert 'ts_code' in basic.columns
rows = {}
for code in codes:
    hits = basic[basic.ts_code == code]
    assert len(hits) == 1 and hits.iloc[0]['cname'] and hits.iloc[0]['index_name'], code
    rows[code] = hits.to_dict(orient='records')
write_json(ART / 'carrier-identity.json', {'source': ref, 'source_kind': 'existing etf_basic retained original',
    'rows': rows, 'columns': list(basic.columns),
    'scope': 'ETF ticker/product label identity from retained source. Does not certify first-publication PIT, exact capacity, constituent cash flow or causal macro mechanism.',
    'candidate_targets_computed': False, 'candidate_returns_computed': False})
print(json.dumps({'source': ref, 'identity': {k: [x.get('cname') for x in v] for k, v in rows.items()}}, ensure_ascii=False))
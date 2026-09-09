from pathlib import Path
import json
import pandas as pd

root = Path(__file__).resolve().parents[1]
for domain, names in {'stocks':['balance_detail','income_detail','cashflow','indicator'], 'etf':['shares','treasury','valuation','global_index']}.items():
    for name in names:
        f=pd.read_parquet(root/f'artifacts/snapshots/{domain}/{name}.parquet')
        print(domain, name, list(f.columns), f.head(1).to_json(orient='records',date_format='iso'))
for path in (root/'artifacts/legacy/history').glob('*/summary.json'):
    o=json.loads(path.read_text(encoding='utf-8'))
    print(path.parent.name, 'QUOTA',o.get('research_quota'))
    candidates=o.get('candidate_gate_results',{})
    if candidates:
        print([(k,{n:v.get(n) for n in ['display_name','name','mechanism','hypothesis','conclusion'] if n in v}) for k,v in candidates.items()][:20])

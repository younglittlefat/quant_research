from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
for lane in ['20260909_equity_market_neutral_emn52_broad_mainboard_formal','20260909_fire_iter39_seven_formal']:
    o=json.loads((root/'artifacts/legacy/history'/lane/'research_item_contracts.json').read_text(encoding='utf-8'))
    items=o.get('items',[]) if isinstance(o,dict) else o
    print(lane)
    for x in items:
        if x.get('research_count',1):print(x.get('item_id'),x.get('hypothesis'),x.get('formula'),x.get('verdict'))
pre=json.loads((root/'artifacts/legacy/history_preflight.json').read_text(encoding='utf-8'))
for lane,queries in pre['queries'].items():
    print(lane,{q:[r['run_id'] for r in v['matches']] for q,v in queries.items()})

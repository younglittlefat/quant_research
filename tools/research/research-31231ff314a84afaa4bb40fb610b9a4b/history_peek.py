import json
from pathlib import Path
p=Path('artifacts/research-sessions/research-31231ff314a84afaa4bb40fb610b9a4b/history.json');h=json.loads(p.read_text())
print('historykeys',list(h));q=h['previous_completed_task'];print('comparisonslen',len(q['comparisons']));print(json.dumps(q['comparisons'],ensure_ascii=False));print('deliveries',[(d['item_id'],list(d)) for d in q['deliveries']])

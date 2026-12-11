from pathlib import Path
import json
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import write_json
root=Path(__file__).resolve().parents[3]
out=root/'artifacts/round6-fire/history'
out.mkdir(parents=True,exist_ok=True)
s=CentralStore()
write_json(out/'initial-search.json',s.legacy_search(lane='bank_fire_cashflow',query='cohort',limit=50))
with s.connection() as con,con.cursor() as c:
 c.execute('SELECT r.run_id,r.title,r.status,d.logical_name,d.sha256,d.byte_size FROM research_artifact_run r LEFT JOIN research_artifact_document d ON r.run_id=d.run_id WHERE r.strategy_family=%s ORDER BY r.run_id,d.logical_name',('bank_fire_cashflow',))
 rows=c.fetchall()
fields=['run_id','title','status','logical_name','sha256','byte_size']
items=[dict(zip(fields,r)) for r in rows]
write_json(out/'full-document-inventory.json',items)
print(json.dumps({'runs':len(set(r['run_id'] for r in items)),'documents':len(items),'logical_names':sorted(set(r['logical_name'] or '' for r in items))},ensure_ascii=False))

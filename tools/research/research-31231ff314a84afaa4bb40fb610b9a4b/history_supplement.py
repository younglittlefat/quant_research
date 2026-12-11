from common import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
s=CentralStore(); rows=[]; seen=set()
for f in sorted((OUT/'history').glob('search-*.json')):
 b=read_json(f)
 for m in b['legacy']['matches']:
  for x in m.get('evidence',[]):
   n=x.get('logical_name','')
   if not any(t in n for t in ('summary','decision')):continue
   pair=(m['run_id'],n)
   if pair in seen:continue
   seen.add(pair);d=OUT/'history/legacy-supplement'/x['sha256']/'database-projection.json';d.parent.mkdir(parents=True,exist_ok=True)
   doc=s.legacy_document(*pair);write_json(d,doc)
   print('ACTUAL MYSQL CONTENT PROJECTION',pair,doc,flush=True)
   rows.append({'query_file':str(f),'declared_historical_sha256':x['sha256'],'readback':str(d),'readback_sha256':file_hash(d),'identity':'current MySQL content_json projection; historical frozen bytes unavailable, not identical recovery'})
sha='10ebcc4a58d81837a999a7de0f071520b5ab5dd145911f26d86424771236503f'
p=s.resolve(sha);assert file_hash(p)==sha;d=OUT/'history/parent-tax-projection.json';d.write_bytes(p.read_bytes())
print('PARENT REGISTERED PROJECTION ORIGINAL',read_json(d),flush=True)
rows.append({'sha256':sha,'readback':str(d),'identity':'parent newly archived current content projection, not legacy ae64 frozen original'})
write_json(OUT/'history-supplement-originals.json',{'rows':rows,'scope':'summary and decision projections matching exact 17 searches; incomplete historical byte recovery remains unknown'})

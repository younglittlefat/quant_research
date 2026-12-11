"""Read provider documentation/native admitted metadata, no targets/API capture."""
from common import *
from urllib.request import urlopen
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
import pandas as pd
doc=OUT/'documentation/limits183.html'
if not doc.exists():
 with urlopen('https://tushare.pro/document/2?doc_id=183',timeout=30)as h:doc.write_bytes(h.read())
m=read_json(SNAPSHOTS/'stocks/manifest.json');q=m['entries']['quotes'];request=q['source_reference']['request_payload']
fm=read_json(SNAPSHOTS/'fire/manifest.json');events=pd.read_parquet(OUT/'source-actions-v1.parquet')
rows={'quotes':{'rows':q['rows'],'sha256':q['sha256'],'source_file':q['source_file'],'columns':q['columns'],'request':{k:v for k,v in request.items()if k!='codes'},'source_codes':len(request['codes']),'captured_at':q['source_reference']['captured_at_utc']},'fire_entries':{k:{'rows':v.get('rows'),'sha256':v.get('sha256'),'source_file':v.get('source_file'),'columns':v.get('columns')}for k,v in fm['entries'].items()if 'action'in k or 'div'in k or 'quote'in k},'native_action_counts':{'rows':len(events),'codes':int(events.ts_code.nunique()),'bond_events':events[events.ts_code.isin(['511010.SH','511260.SH'])].to_dict('records')},'limits_doc_ref':reference(doc),'native_stocks_manifest_ref':reference(SNAPSHOTS/'stocks/manifest.json'),'native_fire_manifest_ref':reference(SNAPSHOTS/'fire/manifest.json'),'scope':'nativequotesactualstk_limit source, priceper-share; grossactions fromadmittedledger fields, nooriginalPITcertification; quote start20220104 means01 thirdformation lackspreviousrawclose onfirstof120; noAPIcalls, no candidate targets/accounts'}
write_json(OUT/'source-native-documentation-v1.json',rows)
print('quotessource',rows['quotes'],'fireactionentries',rows['fire_entries'],'bondevents',len(rows['native_action_counts']['bond_events']),flush=True)

from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
s=CentralStore();refs=[];seen=set()
for key in ('search-fire69.json','search-receivable.json','search-rd.json','search-season.json','search-lag.json'):
    ms=read_json(OUT/key)['documents']['matches']
    for m in ms:
        if m['sha256'] in seen:continue
        seen.add(m['sha256']);origin=s.object_path(m['sha256']);assert file_hash(origin)==m['sha256']
        dest=OUT/'history-readback'/m['sha256']/Path(m['path']).name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(origin.read_bytes());assert file_hash(dest)==m['sha256']
        refs.append({**m,'readback':str(dest)})
        print(m['path'],m['sha256'],flush=True)
        content=dest.read_text(encoding='utf8')
        # Full bytes read and retained. Console focuses on prose; account metric
        # tables have already been summarized in the parent batch report.
        print('\n'.join(line for line in content.splitlines() if not line.startswith('|')),flush=True)
write_json(OUT/'history-originals-v2.json',{'references':refs,'queries':['FIRE69','应收','研发','同季','相邻'],'coverage':'Bounded exact registered documents and hash readback; no novelty or total coverage certificate.'})

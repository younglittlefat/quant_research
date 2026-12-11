from common import *
import json
m=read_json(ART/'current-snapshot-manifest.json')
for k,v in m['entries'].items():
 if k in ('etf_quotes','shares') or ('canonical' in k and any(c in k for c in ['159919','510300'])):print(k,json.dumps(v,ensure_ascii=False))
print('CONFIG',json.dumps(read_json(ART/'contract.json')['benchmarks']['deployed']['config'],ensure_ascii=False))

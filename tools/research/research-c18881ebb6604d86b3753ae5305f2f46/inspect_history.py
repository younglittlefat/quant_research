from pathlib import Path
import json
root=Path(__file__).resolve().parents[3]
p=root/'artifacts/research-sessions/research-c18881ebb6604d86b3753ae5305f2f46/history'
for f in p.glob('*-search.json'):
 d=json.loads(f.read_text(encoding='utf8'))
 print('\nSEARCH',f.name)
 for row in d.get('continuous',{}).get('matches',[]):
  e=row.get('experiment',{})
  print(row.get('trial_id'), e.get('formula',row.get('mechanism',''))[:700])
 print('LEGACY',str(d.get('legacy'))[:1300])
 docs=d.get('documents',{})
 print('DOCS',str(docs)[:800])

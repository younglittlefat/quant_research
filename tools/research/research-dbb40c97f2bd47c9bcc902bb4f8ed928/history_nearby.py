"""Summarize exact old research-item contracts returned by the existing storage document CLI."""
from pathlib import Path
import json
from quant_research.adapters.storage import write_json
root=Path.cwd().resolve();art=root/'artifacts/research-sessions/research-dbb40c97f2bd47c9bcc902bb4f8ed928'
expected={'i105-document.json':'c51ba5bd48e393fdedbbd9b4dc79fe6213892a668e84972a301c77e6c8998d55',
          'd12-document.json':'8c5ea84095f0c2bfaeeffe8a27f3a4d6bef00330599cce4b065792fc7ecd2286'}
summary={}
for name,sha in expected.items():
    value=json.loads((art/name).read_text(encoding='utf-8-sig'))
    assert value['sha256']==sha
    wanted={r['item_id']:r for r in value['body']['items'] if r['item_id'] in ({'D12'} if name.startswith('d12') else {'I105-A01','I105-A02','I105-A03','I105-A04','I105-A05'})}
    assert len(wanted)==(1 if name.startswith('d12') else 5)
    summary[name]={'original_sha256':sha,'run_id':value['run_id'],'logical_name':value['logical_name'],
                   'items':{k:{'formula':v.get('formula'),'logic':v.get('logic'),'title':v.get('title'),
                               'normalization_role':v.get('normalization_role')} for k,v in wanted.items()}}
write_json(art/'legacy-neighbor-snippets.json',summary)
print(json.dumps({name:list(row['items']) for name,row in summary.items()},ensure_ascii=False))

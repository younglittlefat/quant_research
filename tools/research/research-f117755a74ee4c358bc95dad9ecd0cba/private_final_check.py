"""Final syntax/byte and immutable economic code identities, no new economic computation."""
import ast
from common import ROOT,OUT,REPORT,RUN
from quant_research.adapters.storage import file_hash,write_json
expected={'sources_v3.py':'2645791574499d5cb449896a10192e985a723e9ed21378c4a65582b7d5f41434','policy.py':'6f1719534c25044fa541c154174a35971ebd4479792f5f2dbe8033b432e0fb37','study.py':'411f32941df11793299e36086202510cbd91b8bda827c54900b6d3bc51151b9e'}
rows=[]
for p in sorted((ROOT/'tools/research'/RUN).glob('*.py')):
    t=p.read_text(encoding='utf-8');ast.parse(t)
    assert not any(ord(c)<32 and c not in '\n\r\t' for c in t)
    if p.name in expected:assert file_hash(p)==expected[p.name]
    rows.append({'name':p.name,'sha256':file_hash(p),'ast_passed':True})
write_json(OUT/'private-code-final-check.json',{'scope':'Private research/report helpers only, no engine change and no additional accounts; original static-check.json preserved. Final economic source/policy/study identities match pre-return freeze.','frozen_economic_code':expected,'private_python':rows})
write_json(REPORT/'receipts/private-code-check.json',{'scope':'AST/control-byte checks; native representative seven-step and 105 frozen participation checks carry economic validation. No new tests mirror policy formulas.','private_python_files':len(rows),'frozen_economic_code':expected,'detail_path':str(OUT/'private-code-final-check.json')})
print('Final private syntax/control bytes and 3 frozen economic code hashes passed',len(rows),flush=True)

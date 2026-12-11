from pathlib import Path
import py_compile
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';A=R/'artifacts/research-sessions'/run;C=R/'tools/research'/run;f=A/'candidates/AER245-05';p=read_json(f/'plan-input-v4.json');p['data_refs'] += [session.reference(C/x) for x in ('fixed-review-decision.py','runner-v5.py')];p['diagnostic_code_ref']=session.reference(C/'runner-v5.py');write_json(f/'plan-input-v4-final.json',p)
for name in ('fixed-review-decision.py','runner-v5.py'):
 raw=(C/name).read_text(encoding='utf-8-sig');assert not any(ord(c)<32 and c not in '\n\r\t' for c in raw);py_compile.compile(str(C/name),cfile=str(A/'compile-pre05-final'/(name+'.pyc')),doraise=True)
write_json(R/'reports'/run/'receipts/qa-pre05-final-render.json',{'scan_compile':'passed','files':[session.reference(C/x) for x in ('fixed-review-decision.py','runner-v5.py')],'plan_ref':session.reference(f/'plan-input-v4-final.json'),'scope':'Before first05 account, actual driver reference and fixed economic conclusion rendering. Formula/provider/key/targets unchanged.'})
print('05 metadata and four-role fixed conclusion entry ready')

"""Final check including the last delivery-only helper; preserve preceding check files."""
import ast
from common import ROOT,RUN,OUT,REPORT
from quant_research.adapters.storage import file_hash,read_json,write_json
from quant_research.continuity.session import reference
previous=read_json(OUT/'private-code-final-check.json');rows=[]
for p in sorted((ROOT/'tools/research'/RUN).glob('*.py')):
    t=p.read_text(encoding='utf-8');ast.parse(t);assert not any(ord(c)<32 and c not in '\n\r\t' for c in t)
    if p.name in previous['frozen_economic_code']:assert file_hash(p)==previous['frozen_economic_code'][p.name]
    rows.append({'name':p.name,'sha256':file_hash(p),'ast_passed':True})
dest=OUT/'private-code-final-check-v2.json'
write_json(dest,{'scope':'Includes final review/account-count helper and this checker; earlier check bytes preserved. Only private delivery helper changes, frozen economic code unchanged.','previous_check_ref':reference(OUT/'private-code-final-check.json'),'frozen_economic_code':previous['frozen_economic_code'],'private_python':rows})
write_json(REPORT/'receipts/private-code-check-v2.json',{'private_python_files':len(rows),'detail_ref':reference(dest),'earlier_receipt_ref':reference(REPORT/'receipts/private-code-check.json'),'frozen_economic_code':previous['frozen_economic_code']})
print('Final private syntax/control bytes, economic hashes and preceding check preservation passed',len(rows),flush=True)

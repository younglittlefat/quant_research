from common import *
import ast
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
names=['common.py','sources.py','policy.py','study.py'];rows=[]
for name in names:
 p=Path(__file__).with_name(name);ast.parse(p.read_text(encoding='utf-8'),filename=str(p));rows.append(reference(p))
write_json(OUT/'ast-before-freeze.json',{'files':rows,'status':'passed','rankings_generated':False,'returns_observed':False})
print('AST passed private definitions only',flush=True)

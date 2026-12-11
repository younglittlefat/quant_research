from common import *
import ast
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
rows=[]
for p in sorted(Path(__file__).parent.glob('*.py')):
 ast.parse(p.read_text(encoding='utf-8'),filename=str(p));rows.append(reference(p))
write_json(OUT/'delivery-helpers-ast.json',{'status':'passed','refs':rows,'scope':'Private script syntax only; draft failures preserved, no new public runtime changes or historical account retests.'})
print('All private Python sources AST passed',len(rows),flush=True)

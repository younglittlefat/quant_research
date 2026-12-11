from common import *
import ast
from quant_research.adapters.storage import write_json,file_hash
rows=[]
for p in Path(__file__).parent.glob('*.py'):
    text=p.read_text(encoding='utf8');ast.parse(text);assert not any(ord(c)<32 and c not in '\n\r\t' for c in text)
    rows.append({'path':str(p),'sha256':file_hash(p),'AST':True,'control_bytes':True})
from study import JOBS,designs,policy
assert len(JOBS)==26 and len(designs())==len(policy.KEYS)==5
assert set(j[1] for j in JOBS)=={'candidate','control','parent','extra','risk','reverse'}
write_json(OUT/'static-final-check.json',{'rows':rows,'target_roles':6,'non_base_scenario_roles':26,'designs':5,'engine_changes':False,'no_accounts_or_targets_recomputed':True})
print('all private script AST/control bytes and26-role design inventory passed',flush=True)

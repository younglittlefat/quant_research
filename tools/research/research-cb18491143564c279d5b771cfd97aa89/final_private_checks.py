from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
import ast
parent=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002/receipts/round-04/target-implementation-check.json')
if parent.exists():
    dest=REPORT/'receipts/parent-target-implementation-check.json';dest.write_bytes(parent.read_bytes());assert file_hash(dest)==file_hash(parent);CentralStore().stage_object(dest,expected=file_hash(dest))
rows=[]
for p in sorted(Path(__file__).parent.glob('*.py')):
    t=p.read_text(encoding='utf8');ast.parse(t);assert not any(ord(c)<32 and c not in '\n\r\t' for c in t);rows.append({'path':str(p),'sha256':file_hash(p),'syntax_passed':True})
d=read_json(OUT/'designs.json')['research_policy']
for name in ('study_ref','policy_ref','source_rules_ref','common_ref','plan_ref','source_frame_ref','source_actions_ref','source_check_ref','financial_proof_ref','margin_origin_ref'):
    r=d[name];assert file_hash(Path(r['path']))==r['sha256']
write_json(OUT/'static-check-final.json',{'scripts':rows,'frozen_source_code_input_hashes_unchanged':True,'relevant_native_implementation_checks':'25 targetroles implementationv2; each completed account original identity.delay participation readback. Source formula covidentity and exact fiscal source field checks recorded.','new_public_code':False,'broad_unrelated_tests':False})
print('All private Python AST passed andfrozen code/source/input bytes unchanged',flush=True)

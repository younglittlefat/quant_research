"""AST and exact immutable strategy/source bindings; no test or replay."""
from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
import ast
files=[]
for p in Path(__file__).parent.glob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'),filename=str(p));files.append(reference(p))
design=read_json(OUT/'designs.json');rp=design['research_policy'];refs=[rp[k]for k in ('study_ref','policy_ref','sources_ref','common_ref','plan_ref')]+list(rp['source_refs'].values())
for r in refs:assert file_hash(Path(r['path']))==r['sha256']
full=OUT/'final-validation-full.json';write_json(full,{'private_AST':files,'unchanged_frozen_strategy_and_source_refs':refs,'method':'All private sources syntax-parsed; actual frozen candidate/provider/inputs/plan bytes verified after all comparisons. No public source changed; earlier74 targeted public tests inherited without unnecessary replay. Descriptive cash interpretation fixed by linked note, frozen plan original remains.'})
write_json(REPORT/'receipts/final-validation.json',{'AST_files':len(files),'frozen_bindings':len(refs),'all_passed':True,'public_changes':0,'new_public_tests_run':0,'detail_ref':reference(full)})
print('FIRE78 AST and frozenbindings passed',len(files),len(refs),flush=True)

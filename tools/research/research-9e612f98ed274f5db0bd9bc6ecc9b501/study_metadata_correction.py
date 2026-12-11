from common import *
import ast
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
here=Path(__file__).parent;oldp=here/'study-draft-v2-before-metadata.py';newp=here/'study.py'
o=oldp.read_text(encoding='utf-8-sig');n=newp.read_text(encoding='utf-8-sig');assert n==o.replace('candidateandthreecontrolsfivecases','candidateandnecessarycontrolsfivecases')
for p in here.glob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'),filename=str(p))
write_json(REPORT/'receipts/study-metadata-correction.json',{'original_ref':reference(oldp),'corrected_ref':reference(newp),'only_change':'comparison text candidateandthreecontrolsfivecases ->candidateandnecessarycontrolsfivecases;05 fournecessarycontrols eachfivecases plus reverse1 trueBase5=31 others26 total135','candidate_control_code_unchanged':True,'source_pools_unchanged':True,'source_replays':0,'targets_generated':False,'returns_observed':False,'AST_latest_private_passed':True})
print(reference(REPORT/'receipts/study-metadata-correction.json'),reference(newp),flush=True)

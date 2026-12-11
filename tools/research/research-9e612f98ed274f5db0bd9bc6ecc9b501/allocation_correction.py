from common import *
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
import ast
for p in Path(__file__).parent.glob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'),filename=str(p))
folder=REPORT/'candidates/FIRE78-01'
write_json(REPORT/'receipts/allocation-correction.json',{'scope':'Parent identified human nominal cash/base semantics. Preserve original human/machine review and frozen plan, correct explanation only; no account replay or target change. Later review-v2 links original bytes and public delivery.','original_human_ref':reference(folder/'review.md'),'original_machine_ref':reference(OUT/'reviews/FIRE78-01/economic-review.json'),'frozen_plan_ref':reference(REPORT/'plan.md'),'public_source_ref':reference(ROOT/'src/quant_research/markets/cash_account.py'),'note_ref':reference(REPORT/'allocation-note.md'),'old_helper_ref':reference(Path(__file__).with_name('review-before-allocation-correction.py')),'new_helper_ref':reference(Path(__file__).with_name('review.py'))})
import review
review.register('FIRE78-01','v2')

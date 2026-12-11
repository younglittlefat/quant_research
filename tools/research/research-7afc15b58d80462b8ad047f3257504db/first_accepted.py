from common import *
import shutil
from quant_research.adapters.storage import write_json,read_json
from quant_research.continuity.session import reference,stage_session
p=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002')
shutil.copy2(p/'receipts/round-06/first-economic-review.json',REPORT/'receipts/parent-first-economic-review.json')
shutil.copy2(p/'round-06-first-economic-review.md',REPORT/'parent-first-economic-review.md')
write_json(REPORT/'receipts/first-feedback.json',{'accepted':True,'remaining_four_frozen_candidates_authorized':True,'review_ref':reference(REPORT/'parent-first-economic-review.md'),'receipt_ref':reference(REPORT/'receipts/parent-first-economic-review.json'),'first_accounts_not_rerun':True,'original_first_review_preserved':True,'latest_first_review_ref':reference(REPORT/'candidates/FIRE74-01/review-v2.md'),'interpretation':'HHI currentupgrade unsupported;02 original12gatefails5events; no sourceformula/pool/ties/qualificationchange'})
write_json(OUT/'phase-first-feedback-wait-ended.json',stage_session(ledger(),span_id=read_json(OUT/'phase-first-feedback-wait.json')['span_id']))
write_json(OUT/'phase-campaign-02.json',stage_session(ledger(),phase='candidate02_native_campaign'))
print('FIRE74 firstreview accepted; actualwait ended; frozen02begins',flush=True)

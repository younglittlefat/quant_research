from common import *
import shutil
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
p=Path('D:/git/quant-research-fire-ten-20261002-parent/reports/fire-ten-rounds-20261002')
shutil.copy2(p/'receipts/round-05/first-economic-review-check.json',REPORT/'receipts/parent-first-economic-review-check.json')
shutil.copy2(p/'round-05-first-economic-review.md',REPORT/'parent-first-economic-review.md')
write_json(REPORT/'receipts/first-feedback.json',{'accepted':True,'remaining_four_frozen_candidates_authorized':True,'review_ref':reference(REPORT/'parent-first-economic-review.md'),'receipt_ref':reference(REPORT/'receipts/parent-first-economic-review-check.json'),'first_accounts_not_rerun':True,'first_human_review_not_changed':True,'interpretation':'precise across-session spread upgrade unsupported; no change to prior same-day family or old accounts; continue same frozen campaign'})
print('first review accepted; original frozen campaign continuation',flush=True)

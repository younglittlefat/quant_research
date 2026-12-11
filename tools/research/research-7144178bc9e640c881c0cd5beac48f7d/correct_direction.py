"""Append a linked economic-review wording correction without rerunning accounts."""
from datetime import datetime, timezone
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import reference, economic_review, record_delivery
from study import ROOT, RUN, OUT, REPORT, ledger

item='FIRE51-04'
old_path=OUT/'reviews'/item/'economic-review.json'
old=read_json(old_path)
analysis=old['analysis'].copy()
wrong='control同池用当前净占用/当前资产'
right='control同池按 -(当前应收+当前存货-当前经营应付)/当前资产 排序，偏好较低净占用'
assert wrong in analysis['hypothesis']
analysis['hypothesis']=analysis['hypothesis'].replace(wrong,right)
analysis['controls_and_qualification']=right+'。'+analysis['controls_and_qualification']
analysis['decision']='本次仅纠正控制方向文字；冻结公式和原账户不变。'+analysis['decision']
result_path=OUT/'campaign/bank_fire_cashflow/items'/item/'result.json'
result=read_json(result_path)
report=REPORT/'candidates'/item/'review-direction-corrected.md'
output=OUT/'reviews'/item/'economic-review-direction-corrected.json'
l=ledger()
er=economic_review(l,comparison_id=result['delivery_comparison_id'],report_ref=reference(report),analysis=analysis,
    evidence_refs=[reference(old_path),reference(REPORT/'candidates'/item/'review.md'),reference(result_path),
                   reference(ROOT/'tools/research'/RUN/'study.py'),
                   reference(OUT/'analysis'/item/'metrics.json')],output=output)
record_delivery(l,item_id=result['delivery_comparison_id']+':economic-review-direction-correction',
    comparison_id=result['delivery_comparison_id'],classification='new',status='completed',
    result_ref=reference(result_path),economic_review_ref=er)
write_json(REPORT/'receipts/FIRE51-04-review-direction-correction.json',
   {'item_id':item,'corrected_at_utc':datetime.now(timezone.utc).isoformat(),
    'original_review_ref':reference(REPORT/'candidates'/item/'review.md'),
    'original_economic_review_ref':reference(old_path),'corrected_review_ref':reference(report),
    'corrected_economic_review_ref':er,'account_or_formula_change':False})
print('FIRE51-04 direction correction linked; accounts unchanged')

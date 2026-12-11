"""Register a linked FIRE55-04 formula-wording correction; preserve original bytes."""
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import reference, economic_review, record_delivery
from study import OUT, REPORT, ledger

item = 'FIRE55-04'
old_path = OUT/'reviews'/item/'economic-review.json'
old = read_json(old_path)
wrong = 'equity weight 25%+50%*b'
right = 'equity weight 25%+35%*b'
analysis = dict(old['analysis'])
assert analysis['hypothesis'].count(wrong) == 1
analysis['hypothesis'] = analysis['hypothesis'].replace(wrong, right)
analysis['hypothesis'] += ' 机器原设计误写50%系数；收益前中文计划和账户目标代码实际均为35%系数，详见关联更正。'
errata = REPORT/'candidates'/item/'review-errata.md'
result = OUT/'campaign/bank_fire_cashflow/items'/item/'result.json'
corrected = OUT/'reviews'/item/'economic-review-corrected.json'
l = ledger()
er = economic_review(l, comparison_id=old['comparison_id'], report_ref=reference(errata),
    analysis=analysis,
    evidence_refs=[reference(old_path), old['report_ref'], reference(result),
        reference(OUT/'analysis'/item/'metrics.json'), reference(OUT/'designs.json'),
        reference(REPORT/'plan.md'), reference(OUT/'target-preflight.json'),
        reference(OUT.parent.parent.parent/'tools/research'/OUT.name/'study.py')],
    output=corrected)
record_delivery(l, item_id=old['comparison_id']+':economic-review-correction',
    comparison_id=old['comparison_id'], classification='new', status='completed',
    result_ref=reference(result), economic_review_ref=er)
write_json(REPORT/'receipts/FIRE55-04-text-correction.json', {
    'item_id': item, 'original_review_ref': reference(old_path),
    'original_human_review_ref': old['report_ref'], 'correction_ref': er,
    'human_errata_ref': reference(errata), 'accounts_recomputed': 0,
    'old_formula_text': wrong, 'actual_formula_text': right})
print(item, 'formula wording correction linked', flush=True)

"""Link target-intervention clarification to original FIRE60-05 comparison."""
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import economic_review, record_delivery, reference
from study_v2 import OUT, REPORT, ledger

ITEM='FIRE60-05'
ORIGINAL=OUT/'reviews'/ITEM/'economic-review.json'
NOTE=REPORT/'candidates'/ITEM/'intervention-qualification-note.md'
RESULT=OUT/'campaign/bank_fire_cashflow/items'/ITEM/'result.json'
AUDIT=OUT/'analysis'/ITEM/'budget-switch-audit.json'
OUTPUT=OUT/'reviews'/ITEM/'economic-review-intervention-corrected.json'
RECEIPT=REPORT/'receipts'/'FIRE60-05-intervention-correction.json'

def main():
    previous=read_json(ORIGINAL);result=read_json(RESULT)
    comparison_id=result['delivery_comparison_id']
    assert previous['comparison_id']==comparison_id
    assert result['interventions']==3
    assert result['qualification']['minimum_interventions']==12
    assert result['qualification']['target_interventions_passed'] is False
    analysis=dict(previous['analysis'])
    analysis['controls_and_qualification'] += (' 目标差异为3个形成日，但只有一次2025-06-26进入压力的'
        '50%→25%状态切换、无恢复；原campaign目标干预下限12未达，target_interventions_passed=false。'
        '原资格字段switching=false检查双费和T+2相对真实Base，非预算切换。原生bootstrap已运行；'
        '独立功效评价器未运行，详见关联补注。')
    analysis['decision'] += ' 05目标干预下限失败及有限独立压力事件见关联补注。'
    l=ledger()
    review_ref=economic_review(l,comparison_id=comparison_id,report_ref=reference(NOTE),analysis=analysis,
        evidence_refs=[*previous['evidence_refs'],reference(ORIGINAL),
                       reference(REPORT/'candidates'/ITEM/'review.md'),reference(AUDIT)],output=OUTPUT)
    delivery=record_delivery(l,item_id=comparison_id+':economic-review-intervention-correction',
        comparison_id=comparison_id,classification='new',status='completed',
        result_ref=reference(RESULT),economic_review_ref=review_ref)
    write_json(RECEIPT,{'item_id':ITEM,'original_review_ref':reference(ORIGINAL),
        'original_report_ref':reference(REPORT/'candidates'/ITEM/'review.md'),
        'correction_ref':reference(NOTE),'effective_review_ref':review_ref,
        'linked_delivery':delivery,
        'scope':'intervention interpretation only; no target, account, result, N/M/R or production change'})
    print('FIRE60-05 target-intervention correction linked',flush=True)

if __name__=='__main__':main()

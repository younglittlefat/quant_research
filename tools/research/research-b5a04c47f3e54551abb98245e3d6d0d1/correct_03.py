"""Link FIRE59-03's narrower causal wording without altering original evidence."""
from pathlib import Path

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import economic_review, record_delivery, reference
from study import OUT, REPORT, ledger

ITEM = "FIRE59-03"
ORIGINAL = OUT / "reviews" / ITEM / "economic-review.json"
CORRECTION = REPORT / "candidates" / ITEM / "attribution-correction.md"
RESULT = OUT / "campaign" / "bank_fire_cashflow" / "items" / ITEM / "result.json"
OUTPUT = OUT / "reviews" / ITEM / "economic-review-wording-corrected.json"
RECEIPT = REPORT / "receipts" / "FIRE59-03-attribution-correction.json"
OLD = "排除了仅选低分母即可解释全部普通财富差"
NEW = "本次低支付单项控制未复现候选财富优势；仍不能排除分母、行业、残差估计及个股路径共同作用"


def main():
    previous = read_json(ORIGINAL)
    analysis = dict(previous["analysis"])
    assert OLD in analysis["controls_and_qualification"]
    analysis["controls_and_qualification"] = analysis["controls_and_qualification"].replace(
        "低混合实付/资产的control收益为负，" + OLD,
        NEW,
    )
    assert OLD not in analysis["controls_and_qualification"]
    comparison_id = read_json(RESULT)["delivery_comparison_id"]
    assert previous["comparison_id"] == comparison_id
    l = ledger()
    review_ref = economic_review(
        l,
        comparison_id=comparison_id,
        report_ref=reference(CORRECTION),
        analysis=analysis,
        evidence_refs=[*previous["evidence_refs"], reference(ORIGINAL),
                       reference(REPORT / "candidates" / ITEM / "review.md")],
        output=OUTPUT,
    )
    delivery = record_delivery(
        l,
        item_id=comparison_id + ":economic-review-wording-correction",
        comparison_id=comparison_id,
        classification="variant",
        status="completed",
        result_ref=reference(RESULT),
        economic_review_ref=review_ref,
    )
    write_json(RECEIPT, {
        "item_id": ITEM,
        "original_review_ref": reference(ORIGINAL),
        "original_report_ref": reference(REPORT / "candidates" / ITEM / "review.md"),
        "correction_ref": reference(CORRECTION),
        "effective_review_ref": review_ref,
        "linked_delivery": delivery,
        "scope": "wording only; no target, account, qualification, N/M/R or production change",
    })
    print("FIRE59-03 wording correction linked to same comparison", flush=True)


if __name__ == "__main__":
    main()

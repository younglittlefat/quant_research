"""Link two review wording repairs without changing original books or reviews."""
import argparse
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import reference, economic_review, record_delivery
from study_v2 import OUT, REPORT, ledger

def amend(item):
    if item=='FIRE54-03':
        old_path=OUT/'reviews'/item/'economic-review.json'
        field='risk_and_regimes';wrong='候选普通波动约12.8%';correct='候选普通波动13.173%'
        correction=REPORT/'candidates'/item/'review-errata.md'
        suffix='economic-review-corrected.json';delivery_suffix=':economic-review-correction'
        classification='new'
    else:
        assert item=='FIRE54-04'
        old_path=OUT/'reviews'/item/'economic-review-corrected.json'
        field='hypothesis'
        wrong='过去365天实际每股已付款乘形成日原价/总市值推算的当前总股数'
        correct='过去365天实际每股已付款乘（形成日总市值万元×10000/形成日原价）推算的当前总股数'
        correction=REPORT/'candidates'/item/'review-errata-2.md'
        suffix='economic-review-corrected-v2.json';delivery_suffix=':economic-review-correction-2'
        classification='new'
    old=read_json(old_path);analysis=dict(old['analysis']);assert wrong in analysis[field],item
    analysis[field]=analysis[field].replace(wrong,correct)
    result=OUT/'campaign/bank_fire_cashflow/items'/item/'result.json'
    l=ledger()
    er=economic_review(l,comparison_id=old['comparison_id'],report_ref=reference(correction),analysis=analysis,
        evidence_refs=[reference(old_path),old['report_ref'],reference(result),
                       reference(OUT/'analysis'/item/'metrics.json')],
        output=OUT/'reviews'/item/suffix)
    record_delivery(l,item_id=old['comparison_id']+delivery_suffix,comparison_id=old['comparison_id'],
                    classification=classification,status='completed',result_ref=reference(result),economic_review_ref=er)
    write_json(REPORT/'receipts'/(item+'-text-correction.json'),
               {'item_id':item,'original_review_ref':reference(old_path),'correction_ref':er,
                'human_errata_ref':reference(correction),'accounts_recomputed':0})
    print(item,'wording correction linked',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item',choices=['FIRE54-03','FIRE54-04'])
    amend(p.parse_args().item)

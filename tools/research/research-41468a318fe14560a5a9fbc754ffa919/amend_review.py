"""Preserve registered FIRE53 reviews and link a cost-sign explanation repair."""
import argparse
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import reference, economic_review, record_delivery
from study import OUT, REPORT, ledger

ITEMS={'FIRE53-02':'variant','FIRE53-03':'new','FIRE53-05':'new'}

def amend(item):
    old_path=OUT/'reviews'/item/'economic-review.json'
    old=read_json(old_path)
    analysis=dict(old['analysis'])
    wrong='两项相加为净差；该毛加回不是零成本反事实。'
    correct='毛加回差与有符号成本节省相加为净差；候选多付的费税应从毛加回差中减去。该毛加回不是零成本反事实。'
    assert wrong in analysis['pnl_drivers'],item
    analysis['pnl_drivers']=analysis['pnl_drivers'].replace(wrong,correct)
    correction=REPORT/'candidates'/item/'review-errata.md'
    result=OUT/'campaign/bank_fire_cashflow/items'/item/'result.json'
    l=ledger()
    er=economic_review(l,comparison_id=old['comparison_id'],report_ref=reference(correction),analysis=analysis,
        evidence_refs=[reference(old_path),old['report_ref'],reference(result),
                       reference(OUT/'analysis'/item/'metrics.json'),reference(REPORT/'method-clarification.md')],
        output=OUT/'reviews'/item/'economic-review-corrected.json')
    record_delivery(l,item_id=old['comparison_id']+':economic-review-correction',
        comparison_id=old['comparison_id'],classification=ITEMS[item],
        status='completed',result_ref=reference(result),economic_review_ref=er)
    write_json(REPORT/'receipts'/(item+'-review-correction.json'),
               {'item_id':item,'original_review_ref':reference(old_path),'correction_ref':er,
                'human_errata_ref':reference(correction),'accounts_recomputed':0})
    print(item,'linked correction registered')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item',choices=ITEMS)
    amend(p.parse_args().item)

"""Preserve original FIRE52 reviews and register linked text-only corrections."""
import argparse
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import reference, economic_review, record_delivery
from study_v3 import OUT, REPORT, ledger

REPAIRS={
 'FIRE52-03':{
  'risk_and_regimes':('候选普通回撤约15.5%', '候选普通回撤15.940%'),
  'controls_and_qualification':('金额控制本身也可能偏向高价或大股本股票',
    '每股实付金额控制的名义每股单位、历史拆细和原始价格尺度可能影响排名；大股本方向未经量化，不能由每股金额推出')},
 'FIRE52-05':{
  'risk_and_regimes':('候选普通回撤约19.5%，低于控制约26.7%',
                      '候选普通回撤20.322%，低于控制27.308%')},
}

def amend(item):
    old_path=OUT/'reviews'/item/'economic-review.json'
    old=read_json(old_path)
    analysis=dict(old['analysis'])
    for field,(wrong,correct) in REPAIRS[item].items():
        assert wrong in analysis[field],(item,field)
        analysis[field]=analysis[field].replace(wrong,correct)
    correction=REPORT/'candidates'/item/'review-errata.md'
    result=OUT/'campaign/bank_fire_cashflow/items'/item/'result.json'
    l=ledger()
    er=economic_review(l,comparison_id=old['comparison_id'],report_ref=reference(correction),analysis=analysis,
        evidence_refs=[reference(old_path),old['report_ref'],reference(result),
                       reference(OUT/'analysis'/item/'metrics.json')],
        output=OUT/'reviews'/item/'economic-review-corrected.json')
    record_delivery(l,item_id=old['comparison_id']+':economic-review-correction',
        comparison_id=old['comparison_id'],classification='variant' if item=='FIRE52-03' else 'new',
        status='completed',result_ref=reference(result),economic_review_ref=er)
    write_json(REPORT/'receipts'/(item+'-review-correction.json'),
               {'item_id':item,'original_review_ref':reference(old_path),'correction_ref':er,
                'human_errata_ref':reference(correction),'accounts_recomputed':0})
    print(item,'linked correction registered')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item',choices=REPAIRS)
    amend(p.parse_args().item)

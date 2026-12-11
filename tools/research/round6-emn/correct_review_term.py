"""Preserve original reviews; correct significance/power terminology only."""
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity import session
from campaign import task_paths,CANDIDATES,ROOT


def main():
    ledger,body,out=task_paths();root=ROOT/'reports'/body['run_id']
    old='对真实Base的Holm调整功效未通过'
    new='对真实Base的Holm调整统计显著性未通过（未作统计功效计算）'
    summary=[]
    for row in CANDIDATES:
        folder=root/'candidates'/row['item_id']
        original=read_json(folder/'economic-review.json')
        details=read_json(folder/'economic-details.json')
        details['qualification']['failures']=[v.replace(old,new) for v in details['qualification']['failures']]
        details['terminology_correction']='The reported bootstrap p-value tests significance, not statistical power. Original reports preserved; no account, metric, gate threshold or research decision changed.'
        write_json(folder/'economic-details-corrected.json',details)
        markdown=(folder/'review.md').read_text(encoding='utf8').replace(old,new)
        markdown+='\n\n术语勘误：初版把Holm后p值不显著写成“功效未通过”；此处更正为统计显著性。没有执行统计功效计算。所有原账户、指标、门槛和决定保持不变，原review.md保留。\n'
        (folder/'review-corrected.md').write_text(markdown,encoding='utf8')
        analysis={k:v.replace(old,new) for k,v in original['analysis'].items()}
        result=out/'campaign/equity_market_neutral/items'/row['item_id']/'result.json'
        review=session.economic_review(ledger,comparison_id=original['comparison_id'],
            report_ref=session.reference(folder/'review-corrected.md'),analysis=analysis,
            evidence_refs=[session.reference(folder/'economic-details-corrected.json'),session.reference(result),
                           session.reference(folder/'economic-review.json')],output=folder/'economic-review-corrected.json')
        session.record_delivery(ledger,item_id=original['comparison_id']+':terminology-correction',comparison_id=original['comparison_id'],
            classification='variant',status='completed',result_ref=session.reference(result),economic_review_ref=review)
        summary.append(details)
    write_json(root/'economic-summary-corrected.json',summary)
    progress=session.task_progress(ledger);write_json(root/'progress-final.json',progress)
    print({k:progress[k] for k in ['N','M','R','ready','economic_review_rate']})


if __name__=='__main__':main()

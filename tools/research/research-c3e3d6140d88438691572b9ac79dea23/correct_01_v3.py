"""Clarify campaign target gate versus formal switching qualification."""
from datetime import datetime,timezone
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference,economic_review,record_delivery,task_progress
from study import OUT,REPORT,ledger
from review import result_path,CLASS,KEY_BY_ITEM

ITEM='FIRE66-01'

def main():
    old=OUT/'reviews'/ITEM/'economic-review-correction-v2.json'
    prior=read_json(old);a=dict(prior['analysis'])
    a['controls_and_qualification']=a['controls_and_qualification'].replace(
        '冻结目标中候选相对固定50%只有7个形成日发生目标干预，低于原资格函数切换门槛12；该检查实际失败。',
        '冻结目标中候选相对固定50%只有7个形成日目标干预，低于campaign的minimum_interventions=12目标门；这是campaign目标检查，不是原正式资格的switching检查。原资格函数switching定义为候选相对真实Base在双费和延迟情景的收益差均非负，此处两者皆负，故该正式资格项失败。')
    a['decision'] += ' 本版只澄清两种不同门槛，不更改原生结果或经济取舍。'
    report=REPORT/'candidates'/ITEM/'review-addendum-v3.md'
    report.write_text('\n'.join([
        '# FIRE66-01：目标干预门与正式切换资格口径更正','',
        f'保留[首版复盘](review.md)及[首份关联更正](review-addendum.md)（SHA256 `{reference(REPORT/"candidates"/ITEM/"review-addendum.md")["sha256"]}`）。本版再澄清一个评价口径；未修改冻结目标、原生账户、收益和第一份更正中的强卖/活动期原账。','',
        '`campaign` 结果的 `minimum_interventions=12` 是目标形成差的最低检查，候选相对固定50%仅7个形成日目标不同，故这个门未通过。正式资格函数的 `switching` 是另一项：相对真实Base的双费和T+2延迟收益差必须都非负。本候选两项均负，正式 `switching=false`。不能把7个目标差当成成交、功效、独立确认或正式switching定义。','',
        '此前关联更正中“原资格的切换门槛12”这一称法不准确，以上述区分为当前有效口径。经济结论仍为不采用；窗口暴露及首发PIT缺证不变。'
    ])+'\n',encoding='utf-8')
    result=read_json(result_path(ITEM));l=ledger()
    evidence=[reference(result_path(ITEM)),reference(OUT/'analysis'/ITEM/'metrics.json'),
              reference(OUT/'analysis'/ITEM/'active-and-payment-readback-v2.json'),
              reference(OUT/'target-preflight-v1.json'),reference(old),
              reference(REPORT/'candidates'/ITEM/'review-addendum.md')]
    output=OUT/'reviews'/ITEM/'economic-review-correction-v3.json'
    er=economic_review(l,comparison_id=result['delivery_comparison_id'],report_ref=reference(report),analysis=a,evidence_refs=evidence,output=output)
    row=record_delivery(l,item_id=result['delivery_comparison_id']+':economic-review-correction-v3',comparison_id=result['delivery_comparison_id'],classification=CLASS[KEY_BY_ITEM[ITEM]],status='completed',result_ref=reference(result_path(ITEM)),economic_review_ref=er)
    write_json(REPORT/'receipts'/'FIRE66-01-review-correction-v3.json',{'at_utc':datetime.now(timezone.utc).isoformat(),
      'prior_ref':reference(old),'correction_review_ref':er,'delivery':row,'progress':task_progress(l)})
    print('FIRE66-01 campaign target gate and formal switching gate clarified',flush=True)

if __name__=='__main__':main()

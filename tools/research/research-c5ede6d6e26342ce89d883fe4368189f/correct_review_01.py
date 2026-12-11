"""Link FIRE68-01 active-rule risk clarification without rewriting old evidence."""
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import economic_review, record_delivery, reference
from study import OUT, REPORT, ledger
from review import result_path

def main():
    item='FIRE68-01'
    original=OUT/'reviews'/item/'economic-review.json'
    addendum=REPORT/'candidates'/item/'review-addendum-v2.md'
    active=OUT/'analysis'/item/'active-window.json'
    output=OUT/'reviews'/item/'economic-review-addendum-v2.json'
    result=read_json(result_path(item));old=read_json(original)
    analysis=dict(old['analysis'])
    analysis['risk_and_regimes'] += (' 全窗10.508%最大回撤的峰谷2022-01-11至04-28发生在'
        '2022-07-06首次新规则信号及07-07首执行以前，三角色共同暖机；它不证明新规则风险相同。'
        '只读同一旧账户2022-07-07至2025-12-31的848会话收益切片：候选年化/波动/回撤'
        '10.481%/8.164%/6.165%，旧价格联合10.205%/8.391%/7.250%，'
        '毛权利单项10.151%/7.510%/5.157%，真实Base18.353%/7.209%/4.632%。'
        '截取指标重基准化只供同cohort描述，不是新本金账户、独立样本或样本外确认。')
    analysis['pnl_drivers'] += (' 同一848会话内原账户候选净财富增加393,030.95元、'
        '旧价格联合381,478.99元；候选股票净贡献323,560.43元、两国债69,470.51元，'
        '贡献之和与既有账户财富变化误差小于0.10元。此差不能单独归因于毛权利回撤信号。')
    evidence=[reference(original),old['report_ref'],reference(addendum),
              reference(result_path(item)),reference(OUT/'analysis'/item/'metrics.json'),reference(active)]
    l=ledger();new=economic_review(l,comparison_id=result['delivery_comparison_id'],
        report_ref=reference(addendum),analysis=analysis,evidence_refs=evidence,output=output)
    record_delivery(l,item_id=result['delivery_comparison_id']+':economic-review:addendum-v2',
        comparison_id=result['delivery_comparison_id'],classification='variant',status='completed',
        result_ref=reference(result_path(item)),economic_review_ref=new)
    write_json(REPORT/'receipts'/(item+'-review-addendum-v2.json'),
        {'item_id':item,'comparison_id':result['delivery_comparison_id'],
         'original_review_ref':reference(original),'addendum_ref':reference(addendum),
         'active_window_ref':reference(active),'corrected_review_ref':new})
    print(item,'linked active-window addendum registered',flush=True)

if __name__=='__main__': main()

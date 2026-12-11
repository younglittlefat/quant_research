"""Link a corrected FIRE66-01 economic interpretation; preserve the first review."""
from pathlib import Path
from datetime import datetime, timezone
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import reference, economic_review, record_delivery, task_progress
from study import OUT, REPORT, ledger
from review import result_path, CLASS, KEY_BY_ITEM

ITEM='FIRE66-01'

def main():
    original=OUT/'reviews'/ITEM/'economic-review.json'
    previous=read_json(original)
    result=read_json(result_path(ITEM))
    metrics=OUT/'analysis'/ITEM/'metrics.json'
    active=OUT/'analysis'/ITEM/'active-and-payment-readback-v2.json'
    report=REPORT/'candidates'/ITEM/'review-addendum.md'
    original_report=REPORT/'candidates'/ITEM/'review.md'
    analysis=dict(previous['analysis'])
    analysis['hypothesis'] += ' 本更正版关联并保留首版六项分析；历史题型、来源和账户均未重算。'
    analysis['pnl_drivers'] += ' 固定45% extra的平均实际股票市值/NAV为44.753%，候选为44.703%，平均暴露近似但候选净财富较低，不能把差额全归因于平均股比。'
    analysis['risk_and_regimes'] = (
        '全期候选/真实Base净年化7.475%/16.643%，波动8.129%/6.953%，回撤幅度10.508%/4.632%。全期候选与固定50%对照的峰谷均为2022-01-11至2022-04-28，发生在共同预热，不能据此判断新规则的回撤效果。'
        '严格从首次新规则成交日2022-07-07起的原账户连续848会话切片，候选年化9.032%、波动7.351%、回撤5.932%；固定50%对照10.260%/8.385%/7.250%，固定45%对照9.573%/7.535%/6.304%，固定40%对照8.897%/6.687%/5.245%。'
        '候选在活动期比固定45%回撤较小，却损失净年化；这是现金、风险、财富取舍，不是新空仓cohort或独立确认。相对真实Base最弱年度2025。'
    )
    analysis['cost_and_exposure'] += (
        ' 原复盘判断JSON称所有相关提款账户均无强卖，此句错误：候选普通/双费提款确为0次，但固定50%普通提款在2022-12-01与2023-05-04各有一次reserve_refill强卖，双费固定50%在2023-05-04一次；固定45%双费提款也在2023-05-04一次。'
        '各路径收盘储备不足0日不能证明盘中没有回补强卖。候选覆盖92.657%高于固定45%86.770%和固定40%78.446%，但低于固定50%95.430%；候选提款总财富1,268,255.42元低于固定45%1,285,474.30元与固定50%1,308,271.91元。'
    )
    analysis['controls_and_qualification'] += (
        ' 冻结目标中候选相对固定50%只有7个形成日发生目标干预，低于原资格函数切换门槛12；该检查实际失败。2024-09-25选中的600390.SH因stock_price_limit零成交，当天9只本期目标股持有；已保存未成交原账，不把目标差等同成交差。独立功效评价未执行，亦非该切换门槛。'
    )
    analysis['decision'] += ' 更正后仍不采用；强卖较少和活动期回撤较低是实情，伴随同池财富与收益代价。'
    lines=[
        '# FIRE66-01：已登记经济复盘的关联更正','',
        f'首版[复盘](review.md)（SHA256 `{reference(original_report)["sha256"]}`）与[机器复盘]({original})（SHA256 `{reference(original)["sha256"]}`）保留。此版修正强卖解释并补活动期经济判断；冻结策略、五角色账户及原比较结果未重算。','',
        '首版判词中的“所有相关提款账户均无储备不足或强卖”有误。候选普通/双费提款均无强卖；固定50%普通提款在2022-12-01和2023-05-04各有一次储备回补强卖，固定50%双费及固定45%双费在2023-05-04各一次。收盘储备不足0日是回补后的结果，不代表没有强卖。','',
        '首个非预热信号在2022-07-06收盘形成，2022-07-07首次执行。全期候选与固定50%回撤峰谷同为2022-01-11至2022-04-28，在共同预热内。严格从首次执行日起的原账户连续848会话切片：候选年化9.032%、波动7.351%、回撤幅度5.932%；固定50%为10.260%/8.385%/7.250%，固定45%为9.573%/7.535%/6.304%，固定40%为8.897%/6.687%/5.245%。该切片非重新空仓起账，也非独立样本。','',
        '候选与固定45%的全期平均实际股票市值/NAV几乎相同（44.703%与44.753%）。候选全期普通年化7.475%低于固定45%的7.941%；普通提款净实付覆盖92.657%高于固定45%的86.770%，但提款总财富1,268,255.42元低于其1,285,474.30元。相对固定50%，候选覆盖较低（95.430%为固定50%）、提款财富低40,016.50元，但强卖较少。活动期回撤较低伴随收益代价，不能只用单一现金或风险指标宣称胜出。','',
        '形成目标相对固定50%在7/17形成日不同，原资格的切换门槛12未通过；独立功效未执行。2024-09-25的600390.SH因价格限制零成交，实际仅持有九只本期所选股。原始订单和冻结目标保留，不把目标、成交或发布事件互换。旧窗已暴露，首发PIT仍缺证，正式替代与新认证Base为0。','',
        f'[原生账户活动期与强卖回读]({active}) SHA256 `{reference(active)["sha256"]}`。'
    ]
    report.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    l=ledger()
    refs=[reference(result_path(ITEM)),reference(metrics),reference(active),reference(original),reference(original_report),reference(REPORT/'candidates'/ITEM/'judgment.json')]
    output=OUT/'reviews'/ITEM/'economic-review-correction-v2.json'
    er=economic_review(l,comparison_id=result['delivery_comparison_id'],report_ref=reference(report),analysis=analysis,evidence_refs=refs,output=output)
    row=record_delivery(l,item_id=result['delivery_comparison_id']+':economic-review-correction-v2',comparison_id=result['delivery_comparison_id'],classification=CLASS[KEY_BY_ITEM[ITEM]],status='completed',result_ref=reference(result_path(ITEM)),economic_review_ref=er)
    write_json(REPORT/'receipts'/'FIRE66-01-review-correction.json',{'at_utc':datetime.now(timezone.utc).isoformat(),'original_review_ref':reference(original),'correction_review_ref':er,'delivery':row,'progress':task_progress(l)})
    print('FIRE66-01 corrected economic analysis linked; original preserved',flush=True)

if __name__=='__main__':main()

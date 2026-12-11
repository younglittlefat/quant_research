"""Register linked wording correction for FIRE67-04, preserving original review."""
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import economic_review, record_delivery, reference
from study import OUT, REPORT, ledger
from review import result_path


def main():
    item = 'FIRE67-04'
    original = OUT / 'reviews' / item / 'economic-review.json'
    addendum = REPORT / 'candidates' / item / 'review-addendum-v2.md'
    output = OUT / 'reviews' / item / 'economic-review-addendum-v2.json'
    result = read_json(result_path(item))
    old = read_json(original)
    analysis = dict(old['analysis'])
    substitutions = {
        '低于冻结的12/17门': '未达到本次冻结的至少12次目标形成差计数门（本次9/17）',
        '超过原12/17目标切换门': '达到未来重新冻结的目标形成差计数门；本次原门为至少12次而非固定12/17比例',
        '一次股票跌停阻断': '一次股票原生涨跌停约束阻断（未核具体上限或下限）',
    }
    joined = '\n'.join(analysis.values())
    for before, after in substitutions.items():
        assert before in joined, before
        for key in analysis:
            analysis[key] = analysis[key].replace(before, after)
    analysis['controls_and_qualification'] += (' 原campaign minimum_interventions=12是目标形成差至少12次的计数，'
        '非固定12/17比例；reverse只在压力门内取低已付率，extra才取低压力可卖率。'
        '正式switching另按原资格函数相对真实Base的双费/T+2等收益情景判断，本次失败。')
    analysis['decision'] += (' 原生提款补储备卖单全为511010.SH国债ETF且成交，'
        '没有观察到本门改善实际股票压力期开盘卖出；财富差异不作执行机制因果归因。')
    evidence = [reference(original), old['report_ref'], reference(addendum),
                reference(result_path(item)), reference(OUT / 'analysis' / item / 'metrics.json'),
                reference(OUT / 'analysis' / item / 'sell-execution-audit.json')]
    corrected = economic_review(ledger(), comparison_id=result['delivery_comparison_id'],
                                report_ref=reference(addendum), analysis=analysis,
                                evidence_refs=evidence, output=output)
    record_delivery(ledger(), item_id=result['delivery_comparison_id'] + ':economic-review:addendum-v2',
                    comparison_id=result['delivery_comparison_id'], classification='new',
                    status='completed', result_ref=reference(result_path(item)), economic_review_ref=corrected)
    write_json(REPORT / 'receipts' / (item + '-review-addendum-v2.json'),
               {'item_id':item, 'comparison_id':result['delivery_comparison_id'],
                'original_review_ref':reference(original), 'addendum_ref':reference(addendum),
                'corrected_review_ref':corrected})
    print(item, 'linked wording correction registered', flush=True)


if __name__ == '__main__':
    main()

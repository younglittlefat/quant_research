"""Link a corrected six-field economic review to FIRE67-01 without changing originals."""
from __future__ import annotations

from pathlib import Path

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.session import economic_review, record_delivery, reference

from study import OUT, REPORT, ledger
from review import result_path


def main():
    item = 'FIRE67-01'
    original = OUT / 'reviews' / item / 'economic-review.json'
    addendum = REPORT / 'candidates' / item / 'review-addendum-v2.md'
    output = OUT / 'reviews' / item / 'economic-review-addendum-v2.json'
    result = read_json(result_path(item))
    old = read_json(original)
    analysis = dict(old['analysis'])
    before = '五角色及真实Base的普通、双费、T+2、提款、双费提款原生账户均已产生；'
    after = ('非Base共21角色路径：candidate/control/parent/extra各普通、双费、T+2、提款、双费提款五情景，'
             'reverse仅普通；真实Base另有五情景，合计26条；')
    assert before in analysis['controls_and_qualification']
    analysis['controls_and_qualification'] = analysis['controls_and_qualification'].replace(before, after, 1)
    analysis['pnl_drivers'] += (' 普通候选首日511010.SH请求2700份、成交1600份；原生状态'
                                '`partial_capacity_or_cash`，按20,300,704.05元ADV20、126.418元开盘和'
                                '1%容量/100份整手公式限额恰为1600份。普通账户现金足以支付2700份及买费，'
                                '故仅这笔订单可归因为容量约束；其他订单原因未据此推断。')
    evidence = [reference(original), old['report_ref'], reference(addendum),
                reference(result_path(item)),
                reference(OUT / 'analysis' / item / 'metrics.json'),
                reference(OUT / 'analysis' / item / 'first-orders.csv')]
    l = ledger()
    new = economic_review(l, comparison_id=result['delivery_comparison_id'],
                          report_ref=reference(addendum), analysis=analysis,
                          evidence_refs=evidence, output=output)
    record_delivery(l,
                    item_id=result['delivery_comparison_id'] + ':economic-review:addendum-v2',
                    comparison_id=result['delivery_comparison_id'],
                    classification='variant', status='completed',
                    result_ref=reference(result_path(item)), economic_review_ref=new)
    write_json(REPORT / 'receipts' / (item + '-review-addendum-v2.json'),
               {'item_id': item, 'comparison_id': result['delivery_comparison_id'],
                'original_review_ref': reference(original),
                'addendum_ref': reference(addendum), 'corrected_review_ref': new})
    print(item, 'six-field linked correction registered', flush=True)


if __name__ == '__main__':
    main()

"""Append the signed-fill counting correction without changing prior evidence."""
from copy import deepcopy
from pathlib import Path
import json

import pandas as pd

from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.adapters.storage import read_json, write_json
from trend_history_inventory import ref


def main():
    root = Path(__file__).resolve().parents[1]
    base = root / 'artifacts/trend-history-capital-v1'
    work = base / 'execution-updates-v1'
    receipt = work / 'signed-fill-count-correction.json'
    assert not receipt.exists()
    ledger = MySQLResearchLedger('trend_following', workspace=root)
    state = ledger.status()['state']
    assert state['lease'] is None
    results, bundles = {}, []
    for label, directory, expected in [
        ('historical', 'halt-all-completed-account-audit-v2', (26190, 2055, 7005)),
        ('baseline', 'halt-baseline-account-audit-v2', (204, 25, 29)),
        ('parent', 'halt-parent-account-audit-v2', (45, 6, 17)),
    ]:
        location = work / directory
        audit = read_json(location / 'audit.json')
        fills = pd.read_parquet(location / 'forbidden-opening-fills.parquet')
        assert (audit['accounts'], int(fills.fill_quantity.gt(0).sum()),
                int(fills.fill_quantity.lt(0).sum())) == expected
        assert audit['forbidden_opening_fills'] == expected[1] + expected[2] == len(fills)
        results[label] = dict(accounts=expected[0], old_buy_only_count=expected[1],
                              omitted_sell_count=expected[2], corrected_count=len(fills),
                              audit_ref=ref(location / 'audit.json'),
                              forbidden_by_symbol={str(k): int(v) for k, v in fills.ts_code.value_counts().items()},
                              affected_accounts=audit['affected_accounts'])
        bundles.append(ledger.store.freeze_tree(location))
    report = root / 'reports/trend-history-capital-v1/source-correction-review-v2.md'
    report.write_text('''# 历史10万元账户：停牌成交统计更正

2026-09-12。本说明追加更正[原来源复盘](source-correction-review.md)的成交计数。原审计以 `fill_quantity > 0` 筛选成交，漏掉账户表中以负数记录的卖出；现改为非零，并逐包核验原始不可变成交表。原公告、账户、失败、审计v1及报告不覆盖。

| 范围 | 账户数 | 原已统计买入 | 漏计卖出 | 更正后禁止开盘成交 |
| --- | ---: | ---: | ---: | ---: |
| 582个历史策略／对照包 | 26,190 | 2,055 | 7,005 | 9,060 |
| T22共同Base及对照 | 204 | 25 | 29 | 54 |
| 冻结母策略诊断包 | 45 | 6 | 17 | 23 |

历史包中159901为1,827笔、159866为7,233笔。T22共54笔中，实际部署规则的普通／双倍滑点／T+2分别14／14／22笔；无趋势对照的普通及双倍滑点各2笔。母策略诊断包与历史582包有重叠，三行不能相加。重叠cohort和执行路径也不能视为独立经济样本。

已知停牌日存在持仓或订单的历史账户仍为11,868个，T22为45个；该范围筛选此前已包含双向订单，不因成交符号修正而变化。批次34停止的依据仍成立，但原来的买入小计不能继续表述为全部成交数。旧T22、T33及T34数值保留来源身份，更正后的共同Base与受影响账户须重新验证或执行。本次只扫描既有证据，没有生成新候选收益，没有减记旧资源消耗或改变统计门槛。

审计v2的逐笔表、账户范围表、输入包哈希及实际运行代码一起归档NAS；中心向T22、T33和T34追加本更正。来源补录及执行验收继续先于后续候选账户。原报告中关于已知停牌、510190缺证和首发／开盘深度边界的说明继续适用。
''', encoding='utf-8')
    obj = ledger.store.stage_object(report)
    obj['sources'] = ['quant-research:reports/trend-history-capital-v1/source-correction-review-v2.md']
    ledger.store.register_objects([obj])
    for trial in ['TREND-CAPITAL-VALIDATION-22', 'TREND-HISTORY-PILOT-33', 'TREND-HISTORY-REST-34']:
        ledger.reflect(dict(trial_id=trial,
            observed='Signed-fill correction: historical26190 accounts have9060 forbidden opening fills (2055 buys+7005 sells); T22 has54 (25 buys+29 sells). Prior v1 counts included buys only.',
            explanation='Negative fill_quantity represents executed sales. The first audit incorrectly selected only positive quantities. Reaudit selects nonzero quantities and verifies immutable source tables; v1 and old reports are preserved.',
            next_action='Complete corrected source and execution admission, recompute the common Base and affected accounts, and continue the same678 definitions/17 cohorts.',
            memory_application='Preserve both the source-clock failure and this measurement error. No independent strategy failure, no budget refund, no sample reset and no candidate NAV in this correction.',
            asset_attribution=results, regime_attribution={'boundary': 'Known halt dates and overlapping cohorts only; not independent economic evidence.'},
            bad_windows={'historical_affected_accounts': 11868, 'baseline_affected_accounts': 45},
            concentration='Counts measure repeated account executions, not independent events or economic concentration.',
            information_clock='Original09:30/10:30 source-clock finding remains; count correction additionally includes sell fills.',
            control_findings={'baseline_total_forbidden_fills': 54, 'deployed_variants': [14, 14, 22], 'no_trend_variants': [2, 2, 0]},
            failure_boundary='V1 is a buy-only undercount. T34 remains data-blocked; T22/T33 retain original completion plus qualification corrections.',
            learning_refs=bundles + [ref(report)]))
    state = ledger.status()['state']
    mandate = deepcopy(ledger.mandate(state))
    mandate['historical_source_correction_v1_ref'] = mandate['historical_source_correction_ref']
    mandate['historical_source_correction_ref'] = ref(report)
    used = deepcopy(state['used'])
    ledger.revise(dict(mandate=mandate, authorization_ref=mandate['requirements_ref'],
                       reason='Append signed sell-fill counting correction to the existing source failure; update the report pointer only, retaining v1, budgets, sources, definitions and sample contracts.'))
    assert ledger.status()['state']['used'] == used
    write_json(receipt, dict(results=results, bundles=bundles, report_ref=ref(report),
                             old_report_ref=mandate['historical_source_correction_v1_ref'],
                             code_ref=ref(__file__), used_preserved=used, candidate_returns_computed=0))
    obj = ledger.store.stage_object(receipt)
    obj['sources'] = ['quant-research:artifacts/trend-history-capital-v1/signed-fill-count-correction.json']
    ledger.store.register_objects([obj])
    print(json.dumps(dict(receipt_ref=ref(receipt), results=results), ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()

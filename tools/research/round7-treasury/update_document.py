"""Append actual Round7 completion economics to the existing requirements."""
from quant_research.adapters.storage import read_json
from complete import ROOT, OUT, REPORT, STRATEGY_ID, BASE
from review import pct


def main():
    path = ROOT/'docs/research-efficiency-round7-requirements.md'
    old = path.read_text(encoding='utf-8')
    assert '### 5.2 新国债156格的回测与经济复盘' not in old
    plan = read_json(OUT/'plan.json')
    summary = read_json(REPORT/'receipts/reviews.json')
    reviews = {s['strategy_id']: read_json(s['review_ref']['path'])['cells'] for s in summary['strategies']}
    treasury = reviews[STRATEGY_ID]
    lines = ['', '### 5.2 新国债156格的回测与经济复盘', '',
        '全部156账户已经完成，156/156经济复盘。普通场景只有首日一次买入，分红留现金；提款场景后续只因支出和补储备卖出。各场景均无未满足提款。国债价格有涨跌，理论参考不等于保本或保证利率。', '',
        '下面列出全部26个独立起账cohort的普通情景。包括原5万元研究的所有21个时间范围（12个原独立范围、9个原年度/开发/验证切片改为独立百万账户），以及5个新增窗口。窗口重叠，不能把26个当作独立统计样本。6情景完整表、费用、提款和同条件差值见[国债逐账户复盘](../reports/round7-treasury/candidates/'+STRATEGY_ID+'/theoretical-comparison.md)。', '',
        '| Cohort起止 | 交易日 | 国债年化收益 | 波动 | 最大回撤 | 相对每日Base年化差 |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for c in plan['cohorts']:
        r = treasury[c['cohort_id']+'/normal']; m = r['metrics']; delta = r['comparison']['base']['annual_return_gap']
        lines.append(f"| {c['actual_start']}—{c['actual_end']} | {c['sessions']} | {pct(m['annual_return'])} | {pct(m['annual_volatility'])} | {pct(m['max_drawdown'])} | {100*delta:+.2f}pp |")
    extended = next(c for c in plan['cohorts'] if c['cohort_id'] == 'extended_full_to_T')
    r = treasury['extended_full_to_T/normal']; w = treasury['extended_full_to_T/withdrawal']
    lines += ['',
        f"经济结论：延长全周期普通场景（{extended['actual_start']}—{extended['actual_end']}、{extended['sessions']}日），国债期末账户{r['terminal_nav_cny']:,.2f}元，年化{pct(r['metrics']['annual_return'])}，波动{pct(r['metrics']['annual_volatility'])}，最大回撤{pct(r['metrics']['max_drawdown'])}。对应提款场景累计提款{w['withdrawn_cny']:,.2f}元，期末账户{w['terminal_nav_cny']:,.2f}元，含提款总财富{w['total_wealth_cny']:,.2f}元，未满足提款{w['unmet_withdrawal_cny']:.2f}元。提款支出不是投资亏损，两个财富口径分列。", '',
        '旧容量允许买满的96格在新口径下经济指标恰好相同，但全部是新身份真实计算；旧容量失败的60格首单确实超过旧1%上限，不能反过来声称原真实容量问题已解决。', '',
        '### 5.3 每日Base和固定Top10相对新国债的结果', '',
        '11个既有策略共1716账户与原账户SHA完全一致。本次逐格补充与新理论国债的比较，原六项复盘及原报告保留。下表统一使用延长全周期普通场景；全26×6明细从策略名进入。理论国债无容量上限，真实策略仍有上限，因此收益差只是机会成本对照。', '',
        '| 策略 | 年化收益 | 波动 | 最大回撤 | 相对每日Base年化差 | 相对理论国债年化差 |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for s in sorted(summary['strategies'], key=lambda s: (s['strategy_id'] not in (BASE, STRATEGY_ID), s['strategy_id'])):
        sid = s['strategy_id']; r = reviews[sid]['extended_full_to_T/normal']; m = r['metrics']
        lines.append(f"| [{s['name']}](../reports/round7-treasury/candidates/{sid}/theoretical-comparison.md) | {pct(m['annual_return'])} | {pct(m['annual_volatility'])} | {pct(m['max_drawdown'])} | {100*r['comparison']['base']['annual_return_gap']:+.2f}pp | {100*r['comparison']['treasury_theoretical']['annual_return_gap']:+.2f}pp |")
    lines += ['',
        '经济结论：相对国债的较高收益同时带来更高波动和回撤，不能只看收益就宣布替代。Top10仍是原68策略池中49个完整账户按冻结Calmar/Sharpe/成本筛选的历史参考，19个来源受阻策略继续保留失败；新国债结果没有改变名单。原研究五候选已经5/5且100%经济复盘，本次156/1716参考账户均不凑五候选。正式替代仍为0。', '',
        '### 5.4 独立验收、修复与完成检查', '',
        '独立subagent `round7_treasury_qa`在独立worktree完成13项fixture，逐一检查新156真实账户，以及全部1872经济复盘的身份和同cohort比较。新156的开盘价、整手最大可买、实际ADV留存、费用/分红、现金、持仓损益、年度切片、提款和原96不混用全部通过；旧1716计划cell、策略定义及账户SHA不变，原60失败也有真实新算证据。', '',
        '主工作区最终36项相关测试通过，包含上述13项独立fixture，不能与19项初测相加。此前公共86项是上一阶段不同快照的基线，保留原回执。此次错误与处理：批量脚本缓存校验漏传identity，导致代表账户的复用入口报错；155个并行新账户已完整落盘，修复后逐文件校验156成功账户并复用，没有重算或删掉失败证据。一次测试命令引用不存在的测试文件，实际执行0项；随后按真实文件清单完成36项，原错误记录保留。', '',
        '[测试与代码SHA](../reports/round7-treasury/receipts/tests.json)、[新参考复盘索引](../reports/round7-treasury/receipts/reviews.json)。归档、结束检查和worktree清理在正式回执完成后补入本节。', '']
    path.write_text(old+'\n'.join(lines), encoding='utf-8')


if __name__ == '__main__': main()

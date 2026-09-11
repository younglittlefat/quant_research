# 策略检索入口与比较范围

2026-09-12。当前可复核候选是七资产长期绝对趋势 `TREND-CROSSASSET-18`；10万元、原17个 cohort 的资金敏感性复测为 `TREND-CAPITAL-VALIDATION-22`。**尚未证明它是整条趋势 lane 的最优策略，也未获得部署替代资格。**

## 已经比较了什么

本次204个账户 = 17个独立起账窗口 × 4个角色 × 3条执行路径。四个角色是同一个冻结候选、真实每日部署规则、同资产去趋势对照、现金对照；并非204个不同策略。各账户以人民币100,000元空仓起账，路径为普通、双倍滑点、T+2。

普通路径年化收益如下；短期窗口的年化是折算值：

| 收益区间 | 候选 | 每日部署规则 | 去趋势对照 |
| --- | ---: | ---: | ---: |
| 2020-08-14—2025-12-01 | 5.89% | 2.68% | 4.76% |
| 2025-12-02—2026-09-08 | 6.19% | -9.70% | 9.44% |
| 2026-04-10—2026-09-08 | 5.30% | -4.64% | 5.90% |

主窗口候选年化波动5.07%、最大回撤5.03%；每日部署规则为7.32%、9.45%。候选普通四项门槛通过10/17；三路径与对照筛选通过6/17。它没有在每个窗口胜出，两个近期窗口都不及去趋势对照。正式替代资格为0，原统计功效、首发数据、容量及未来确认边界保留。完整数据见 [cohort-metrics.csv](cohort-metrics.csv) 和 [研究复盘](research-review.md)。

## 尚未完成的横向排名

本次未将 T42-01—T42-15、旧 iter1—41 的候选全部按当前10万元、相同17个 cohort、统一执行及来源合同重新运行。旧 iter37—41 的77个会计机制定义也未包含在本次204账户中。原文中某个策略年化更高、旧组内“最好”或精确定义已关闭，均不能直接推导本次候选在新合同下的全 lane 排名。

中心仍明确 `history_complete=false`，原有未知历史和关闭条件保留。资金相同与日期相同还不足以确认完全可比，须核对真实 Base、独立起账、形成时点、费用、整手成交、来源快照和适用范围。没有完成的统一复测标记为“未比较”，不能改成“已被击败”。本说明只核对范围，不开启新的研究轮次。

## 其他 agent 如何查到

正式结果在跨工作区共享的 NAS MySQL lane 中，原始账户和报告在NAS哈希归档中。本次已实测：从 `D:/git/backtesting` 使用已安装解释器、不设置本研究分支的 `PYTHONPATH`，仍能读取试验22的10万元、17窗口、204账户、结果哈希及完整复盘。

```powershell
& D:/git/quant-research/.venv/Scripts/python.exe -B -m quant_research.cli storage search --lane trend_following --query capital --limit 1
& D:/git/quant-research/.venv/Scripts/python.exe -B -m quant_research.cli storage source --name quant-research:reports/trend-capital-v1/README.md
& D:/git/quant-research/.venv/Scripts/python.exe -B -m quant_research.cli storage object --sha256 3af2fe2c13a335689292072a2d6d99fdaf737eb4993d68259e4b48497f04ce75
```

第一步读取 `continuity_context.last_outcomes` 中试验22及其 `reflection`，不能只看旧发布记忆的 `current` 列表。第二步列出报告路径的已登记版本；第三步按这次报告的精确哈希读取验哈希后的原文。同路径若有多个版本，以该次试验引用为准。一次恢复整组八份报告可使用已归档的 bundle `ce609388085713e159c9f07022cd36ae832aadedd39869c29f9de48ba1e98397`，恢复目标须为不存在的新目录。

代码、配置和skills文档已提交在 `codex/trend-continuous` 与旧工程 `codex/trend-capital-100k` worktree，尚未合并主分支。其他 agent 只读主分支的旧状态文档或旧 `research_status.py` 发布列表，可能漏掉这次结果；中心检索及本说明是当前证据入口。执行或复现时须恢复对应代码和数据哈希，旧版CLI能查询不代表能执行新阶段。

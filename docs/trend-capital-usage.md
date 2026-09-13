# 趋势 lane 的回测资金与证据

2026-09-13：旧1万元Base、候选18及cohort19已正式退役为历史资金口径，不参与当前排名或替代判断；失败17继续保留。当前10万元结果入口、旧证据索引及可恢复副本清理见[退役登记](../reports/trend-10k-retirement-v1/README.md)。共享来源和原生函数仍可作为10万元研究依赖。

标准回测使用人民币100,000元和空仓。唯一资金配置是 `src/quant_research/data/trend_backtest.json`，由 `lanes.capital` 读取；趋势 CLI 默认、ETF 适配器、原生每日策略回放、对照、独立账户审计、归因和账户身份都使用声明本金。其他 lane 的资金合同保持原值。

`D:/git/backtesting/config/trend_backtest_capital.json` 是旧工程主干的配置投影；资金执行验收逐字段核对两处配置。实际每日策略从隔离归档的函数、配置和行情运行，新账户资金及实际持仓进入每日决策；独立审计检查资金与执行合同一致。这里的10万元不改变生产账户资金。主干迁移后的运行路径见[整合回执](../reports/trend-mainline-merge-v1/README.md)。

| 证据 | 本金 | 用途 |
| --- | ---: | --- |
| DeployedTrendBase-20260909-v2、TREND-CROSSASSET-18、TREND-COHORT-VALIDATION-19 | 10,000元 | 已封存的历史比较；显式旧本金和原代码复现 |
| TREND-CAPITAL-ADMISSION-20 | 目标100,000元 | 实现失败；目标表排列差异导致旧账回归检查中止，完整失败预算保留 |
| TREND-CAPITAL-ADMISSION-21 | 100,000元 | 资金执行验收：3个完整原生 Base、50个来源执行账户、旧12账户/96表精确回归、新进程审计与NAS恢复 |
| TREND-CAPITAL-VALIDATION-22 | 100,000元 | 原17窗口各自空仓起账；部署策略、原候选、去趋势和现金，普通/双倍滑点/T+2，共204账户 |

旧 `trend_initialise.py`、`trend_first_research.py`、`trend_archived_provider.py` 和原 cohort 注册/报告脚本内的1万元属于对应已登记历史轮次，不能作为新轮次入口。旧实验标识中的 `10k` 是不可改写的父实验身份，不表示新账户仍用1万元。不得批量替换基点除数、成交额单位换算或历史记录中的10000。

接手先读取中心：

```powershell
$env:PYTHONPATH = 'D:/git/quant-research/src'
& D:/git/quant-research/.venv/Scripts/python.exe -B -m quant_research.cli research handoff --lane trend_following --compact
& D:/git/quant-research/.venv/Scripts/python.exe -B -m quant_research.cli storage search --lane trend_following --query capital --limit 4
```

`trend_capital_admission.py` 与 `trend_capital_validation.py` 是这次已登记执行的可复现实现，重复运行会拒绝，不会创建新预算。恢复时使用中心 plan、实际代码哈希、数据哈希与归档身份；本地同名文件不能覆盖旧版本。结果和当前限制见[10万元报告](../reports/trend-capital-v1/README.md)，完整旧本金结果见[1万元报告](../reports/trend-continuous-v1/cohort-review.md)。

本金变化不改变公式、费用、样本和门槛，也不增加经济机制或未来确认。所有原反例和来源边界继续有效。

跨工作区检索和“当前候选是否全 lane 最优”的证据边界见[比较范围与恢复入口](../reports/trend-capital-v1/comparison-scope.md)。本次只重测四个角色，没有将旧 lane 全部策略纳入统一排名；各报告已归档的原哈希版本保持不变。

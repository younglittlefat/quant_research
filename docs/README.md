# 文档入口

从[AGENTS](../AGENTS.md)按当前任务选择入口。中心合同与账本决定研究事实；这里不复制资金、闭合数字和历史“下一步”。

## 研究与工程入口

新研究线的首轮合同见 [A 股现金分红策略研究线需求](research-framework/a-share-dividend-income-lane.md)。五项研究以 100 万元独立起账，核对个人补税、场内 ETF 到账和八周期收益风险。[首轮冻结规则](../reports/dividend-income-20261201/freeze.md)

| 需要做的事 | 入口 |
| --- | --- |
| 了解系统职责 | [架构](architecture.md)、[数据准入](data-access.md)、[复现](reproducibility.md) |
| 开始或继续lane研究 | [共同skill](../.agents/skills/continuous-lane-research/SKILL.md)、[实际命令](research-efficiency-usage.md) |
| 研究周期与比较 | [周期合同](research-period-coverage.md)；实际版本由中心取得 |
| 筛选可点名替代每日实盘策略的候选 | [实盘点名规则与名单命令](research-framework/live-strategy-nomination.md) |
| 全 lane 防前视偏差、防投机治理与反例验收 | [防前视治理需求](research-framework/anti-lookahead-governance-requirements.md)（长期规范；触发排查见[2026-12-07 审计报告](../reports/lookahead-audit-20261207/README.md)） |
| 查历史、归档及取回原件 | [统一存储](unified-storage-usage.md) |
| 开发或使用新信号/执行框架 | [框架README](research-framework/README.md)、[总需求与进度](research-signal-and-cohort-execution-requirements.md) |
| 原生480／3840补录 | 2026-11-07已退役；[原契约](native-3840-execution-contract.md)仅作历史，不约束任何研究 |
| 后台任务启动 | [无窗口入口](background-no-window.md) |

趋势研究另按[趋势skill](../.agents/skills/trend-following-research/SKILL.md)读取实际资金与合同。AER合同见[说明](adaptive-etf-continuous-requirement.md)；不要把历史研究Base自动当部署Base。

## 历史与证据

2026-11-15 旧 backtesting 代表策略的新框架迁移、标准周期补证及逐 lane 结论，见[本轮交付报告](../reports/legacy-top10-migration-20261115/README.md)。这是历史补证结果，不是新的必读流程或自动研究授权。

[Round13](research-efficiency-round13-requirements.md)及[3840交接](native-3840-handoff.md)保留其原时点与授权来源，不作为全工程必读；3840补录已退役。普通文档历史从Git取回：整改前ee7d09084、整改版f582e67a2；本次误归档清理见[整理记录](../reports/docs-task-routing-20261031/README.md)。更早研究证据见[既有归档索引](history/pre-round12.references.json)及[20260918盘点](../reports/docs-organization-20260918/README.md)。

历史报告原路径保留，可用中心storage search、storage source/object及有范围的rg定位。未命中不证明未研究过；同路径多版本按所引SHA取回，不猜最新。只读取与当前问题有关的历史，不沿全部链接递归阅读。

长期规范放docs；任务报告放reports/<run_id>；大产物与原件直存NAS。当前要求各有一个维护位置，其他文档链接到它，不再叠加进度前缀。

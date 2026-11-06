# 主线收敛与内联代码治理

2026-11-06。用户要求先完成两项：把整改分支收敛到 main，以及把每轮研究里手写的内联代码收进公共入口。起点为 main `f5774d81e` 与分支 `e5fe74a10`；本次修改及收敛提交见 Git。单 Root，无 subagent。本文件只记录事实与边界，不授予 3840 恢复、其他 lane 扩面或新的研究资格。

## 1 收敛方式

main 是分支的直接祖先，按 fast-forward 收敛，不改写分支历史：`69a3342f3`、`c63529bb6`、`e5fe74a10` 已被中央 v40/v41 准入和 NAS 证据按 SHA 引用，重写提交会使这些引用失效。上次审阅提出的"按性质拆开验收"因此以下面的分类清单和逐类证据实现，而不是拆分提交。

收敛前 main 与分支差异为 156 个文件（新增 138、修改 18、删除 0），另加本次的检查模块、测试和文档。

## 2 变更分类与验收证据

金融身份按 [financial_core_scope.json](../../src/quant_research/continuity/financial_core_scope.json) 和 `financial_runtime()` 判定。

| 类别 | 文件与提交 | 实际影响范围 | 验收证据 |
| --- | --- | --- | --- |
| 金融38 | `core/share_exchange_audit.py`（0e856babb） | 两个旧标的换入同一新标的时逐事件重建权益；FSTA 和 FIRE 的 `fire_reference.py` 都调用 | [接入报告](../../reports/signal-formal-integration-20261105/README.md)第3节：共享继承股反例、真实 Base 六表 exact、完整 N |
| 金融38 | `lanes/fsta.py`（0e856babb） | 仅 FSTA：有限来源与共享继承股接线，旧默认来源分支保留 | 同上 |
| 金融38 | `markets/weight_account.py`（e60c167d5） | 仅 FSTA（唯一调用方）：多笔换股卖出恰好卖光时的末位取整，只在原拒绝分支内用 fsum 核对 | `test_weight_sell_roundoff.py`；FSTA10 结案与恢复记录 |
| 金融38 | `runner.py`（e60c167d5） | 所有 lane 共用代码路径；新分支只在显式 `execution_recovery_ref` 时生效 | `test_campaign_execution_recovery.py`；见第4节过期条件 |
| 整文件身份 | `adapters/fsta_source_tail.py`、`adapters/locked_valuation_admission.py`（e60c167d5、0e856babb） | 仅 FSTA 来源准备与有限估值政策 | `test_fsta_source_tail.py`、`test_locked_valuation_admission.py`；v39–v41 来源检查 |
| 整文件身份 | `continuity/campaign_recovery.py`（新增）、`campaign_delivery.py`、`delivery.py`（e60c167d5） | 所有 lane 共用；`recovery_of` 路径仅在恢复证明存在时生效 | `test_campaign_execution_recovery.py`；四种中断夹具 |
| 整文件身份 | `continuity/period_coverage.py`（c63529bb6） | 普通研究：item_id 与冻结 campaign 定义一对一解析；历史补录沿原专门绑定 | `test_period_coverage.py`；FSTA11 周期 40/40 复核 |
| 检查表达式 | `continuity/session.py`（e60c167d5、0e856babb） | 所有 lane：`recover_start` 启动恢复（显式开关）；无 trial/comparison 的 blocked 来源预检交付不再阻止周期计划登记 | `test_research_session.py`；FSTA10 启动中断恢复 |
| 检查表达式 | `continuity/provider_binding.py`（0e856babb） | 显式 opt-in 的有限串行原生 campaign；普通 trial 与补录 pool 不变 | `test_signal_provider.py` 有限串行用例 |
| 非检查改动 | `continuity/representative.py` | 保存账户恢复时保留 replay-only 审计字段；检查表达式哈希不变 | `test_research_session.py` |
| 管道 | `continuity/cli.py`、`continuity/documents.py` | 命令面与文档路由；不在金融身份内 | 本次第5节测试 |
| 纯信号包 | `src/quant_research_signals/` 12 个文件 | 不在全局金融身份扫描内，按 provider 逐 SHA 钉住 | 75 定义/76 切片/313 角色 exact |
| 运行适配包 | `src/quant_research_signal_runtime/` 10 个文件及本次 `batch_inputs.py` | 批入口；进入每次派发的 `source_release` 闭包 | R01–R04 记录；本次第5节测试 |
| 测试、工程脚本、文档、报告 | tests 31+1、tests/engineering 34、docs、reports | 不进入金融执行 | 工程目录分类见 [README](../../tests/engineering/README.md) |

## 3 金融身份过渡

收敛后 main 的 `financial_runtime()` 与收敛前相差 12 项：新增 `adapters/fsta_source_tail.py`、`adapters/locked_valuation_admission.py`、`continuity/campaign_recovery.py`；变更 `continuity/campaign_delivery.py`、`continuity/delivery.py`、`continuity/period_coverage.py`、`core/share_exchange_audit.py`、`lanes/fsta.py`、`markets/weight_account.py`、`runner.py` 及 `session.py`、`provider_binding.py` 的检查表达式。本次新增的管道与运行适配改动不改变这 12 项。

`ledger._preflight` 和 `continuity/execution.py` 按整份身份字典比较。因此在 main 上，除 FSTA v41 以外，各 lane 已冻结版本和 3840 补录的冻结请求都会报 "frozen evaluator/runtime changed"，在派发前拒绝，不会写账户或中央。这是预期的失败保护，不是故障。

| 任务 | 合并后的状态 | 恢复前须做 |
| --- | --- | --- |
| FSTA 新研究 | v41 已绑定 c63529bb6 的同一金融身份 | 下一轮按 R04 冻结新 provider 和 source_release，并完成该轮中央版本准入 |
| 3840 补录（AER、趋势、股票、FIRE） | 暂停；冻结请求的 runtime 不再匹配 | 用户明确恢复后，按[3840 执行契约](../native-3840-execution-contract.md)做原技术续接；对受影响的共用路径（session 的来源预检条件、period_coverage、runner 恢复分支）跑定向回归，加固定保存金样全部账表 exact；再在 main 实际入口空跑。本次收敛不是该任务的管道安装验收 |
| FIRE 研究任务、其他 lane 的活动任务 | 版本预检会拒绝 | 恢复前同样做技术续接；FIRE 另须覆盖共享继承股审计（`share_exchange_audit`）在有换股事件样本上的回归 |

3840 契约要求 continuous 期间冻结管道。本次在暂停期间按用户决定收敛，恢复时仍按契约逐项验收，不把本文件当作已验收。

按 lane 计算金融身份（每个 lane 只哈希自己实际导入的文件）可以避免一个 lane 的核心改动让所有 lane 一起失效。这属于身份机制的金融核心变更，尚未实施，待用户决定。

## 4 一次性恢复分支的过期条件

`continuity/campaign_recovery.py` 和 `runner.py` 的 `execution_recovery` 只接受 schema `native_weight_sell_recovery_v1`、`SignalFSTA` 引擎，以及写死的一对 `weight_account.py` SHA（旧 `d2ee0959…` → 新 `a08a8558…`）。它为 FSTA10-02 部分成功后的恢复而写，此后不能用于其他文件或其他 lane。

- 现在不改：任何改动都会再次改变全局金融身份，并使 v41 和 FSTA10/11 的复核依赖失效。
- 过期条件：FSTA10 恢复证据改由已归档的复核回执证明，不再需要在现行代码上实时复核。之后与下一次计划内的金融核心变更合并删除。
- 新的恢复需求不得再加一对写死的 SHA；须按原路径设计通用恢复协议。

## 5 内联代码治理

### 5.1 问题

FSTA11 没有新增任务专用的派发、续跑、采集或登记脚本，但收尾时捕获内联文本 51 段、1351 行（Python 1239、PowerShell 112），而且覆盖不完整。历史上 `tools/research` 91 个研究轮目录每轮中位为 1214 有效行。两者口径不同，但量级相同：手写代码从文件挪进了临时命令，没有减少。

本轮记录的机械错误包括：API 参数 `ref`/`plan_ref` 混用、来源引用缺 bytes、可行性枚举错误、新旧引用格式衔接、代表参照两次选错（一次窗口、一次定义级来源）、把 `RunStore.freeze` 返回的内容哈希当文件引用。

1351 行原文只在 NAS 研究根的 `inline-cost-final.json` 及 D 盘回读副本中，本次会话无法读取，逐段分类尚未完成。下一轮开始前须按以下类别分类计数：引用与哈希构造、批输入 JSON 组装（freeze 配置、来源范围、代表请求）、复盘输入与指标投影、故障诊断、证据整理与清理、失败尝试。

### 5.2 本次实施

| 能力 | 入口 | 替代的内联操作 |
| --- | --- | --- |
| 派发前统一检查 | 每个 `research batch-*` 先调用 `batch_inputs.require_valid` | 参数名（给出正确名称）、文件引用 SHA/bytes（单独识别内容哈希）、冻结配置键与 Base 设置、就绪卡（复用 `assess_feasibility`）、具名函数（复用 `provider._function`）、输出目录已存在、代表参照与请求 cohort/本金、复盘六段与报告来源；所有问题一次列出，不加载数据面板、不派发、不写中央 |
| 单独检查与引用工具 | `python -m quant_research_signal_runtime.batch_inputs check/ref/resolve` | 手写 path/sha256/bytes；旧引用只在 SHA 指向该文件时补 bytes |
| 复盘输入草稿 | `research batch-review-template` | 从已登记 campaign 和保存采集生成 40 条复盘条目的编号、分类、result_ref、evidence_refs、输出路径和指标摘要；Root 只写六段分析，空段会被拒绝 |
| 单一动作表 | `batch_inputs.operations()` 同时供 CLI 和检查使用 | 删除 CLI 中重复的动作映射 |

未覆盖的部分：freeze 配置（specifications、references、就绪卡）、来源范围输入、证据整理、清理和人读 review.md 仍需手写。按 5.1 分类后，按行数从高到低继续收进入口。

### 5.3 验证

新增 [test_signal_batch_inputs.py](../../tests/test_signal_batch_inputs.py) 8 项，覆盖参数名提示、内容哈希误用、复盘空段与报告来源、bytes 补齐边界、冻结配置多项错误一次报告且不加载数据、代表参照 cohort 不符、复盘草稿生成与拒绝未编辑草稿，以及 CLI 动作表一致和派发前检查顺序。

实际运行环境为云端 Python 3.13.18、pandas 3.0.5、无 pyarrow：新增 8 项全部通过；`test_signal_workflow.py`、`test_signal_release.py` 中 14 项通过，其余失败均为该环境缺 pyarrow 或测试打包缺少辅助模块，与本次改动无关。这不是固定环境的验收。下一轮开始前，须在 `D:/miniconda3/envs/backtesting` 固定环境中运行新增用例及 `test_signal_workflow.py`、`test_signal_provider.py`、`test_signal_release.py`。

### 5.4 对正式派发的影响

新检查模块和 CLI 改动不改变金融身份，但属于 `source_release` 的执行闭包。从本提交起，FSTA11 冻结批计划不能再由当前 checkout 续跑或重采集（需要时按其冻结发布物恢复）。下一轮须冻结新 provider，并在中央版本中准入。这与每轮的正常流程一致。

## 6 下一轮验收目标

在 R05 基础上增加以下目标，在下一轮看到目标或收益前冻结：

| 指标 | 目标 |
| --- | --- |
| 捕获的内联代码 | ≤300 行，捕获覆盖率≥90%，按 5.1 类别分列 |
| 已记录的机械错误类别重现 | 0 次；新类别记录后进入 `batch_inputs` 检查 |
| 结构化计时覆盖整轮墙钟 | ≥90%（FSTA11 为 54.18%） |
| Root 机械投入 | ≤1800 秒，主动操作与工具等待分列 |
| 批执行 | 剖析每账户耗时（FSTA11 为 24.0 秒，FSTA10 为 15.9 秒，同为 584 账户），在独立工程根做同负载对照后再决定并行方案 |

## 7 worktree 清理

用户随后要求此后直接在 main 开发，并清理 `codex/signal-cohort-requirements` 工作树。清理前核对：该工作树 HEAD 与 main 同为 `5f34c9c43`；src、tests、docs、reports 等目录中没有晚于最终提交的未提交修改。不在 Git 里的内容只有以下三类：

| 内容 | 处理 |
| --- | --- |
| `artifacts/research-sessions` 中 FSTA10、FSTA11 的本地任务投影（34 个文件） | 逐文件核 SHA 后复制到 main 同一相对路径；NAS 结案归档仍是权威 |
| FSTA 活动指针 | main 原指针指向 2026-09 的旧任务，已改为指向 main 中的 `research-fsta-workflow-20261106/session.json`；原指针内容另存 |
| 2026-10-31 审阅文档与 `.pytest_cache` | 审阅文档按根契约作为审阅记录提交到 main；测试缓存移到 D 盘 cleanup |

逐文件映射、SHA/bytes 和旧指针内容见 `D:\cleanup\signal-worktree-cleanup-20261106\cleanup-plan.json`。中央任务记录和 NAS 归档回执仍写着原工作树路径（timing_path、session 路径、归档来源路径），这些是历史出处，不改写；同样的字节可在上表的新位置和 NAS 结案归档中找到。

分支 `codex/signal-cohort-requirements` 保留在 `5f34c9c43`，已全部包含于 main。已合入 main 的 `codex/terra-signal-adoption` 工作树和空的上级目录 `C:\Users\zijunliu\.codex\worktrees\signal-cohort-requirements` 不在本次清理范围内。

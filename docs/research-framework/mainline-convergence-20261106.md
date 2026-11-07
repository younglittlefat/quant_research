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

`ledger._preflight` 和 `continuity/execution.py` 按整份身份字典比较，`_preflight` 还要求进程环境身份相同。因此在 main 上，除 FSTA v41 以外，各 lane 已冻结版本和 3840 补录的冻结请求都会报 "frozen evaluator/runtime changed"，在派发前拒绝，不会写账户或中央。这是预期的失败保护，不是故障。

原因并不只是上述 12 项。2026-11-07 核对各 lane 生效版本：FIRE v62 与收敛前 main 完全相同，只差这 12 项；AER v196（10-26）、趋势 v90 与 EMN v70（10-16）登记于 10-29 指纹收窄（`2944ee7d7`）之前，与收敛前 main 已差 70–76 项。趋势与 EMN 的环境身份也早于 `process` 字段。

| 任务 | 合并后的状态 | 恢复前须做 |
| --- | --- | --- |
| FSTA 新研究 | v41 已绑定 c63529bb6 的同一金融身份 | 下一轮按 R04 冻结新 provider 和 source_release，并完成该轮中央版本准入 |
| 3840 补录（AER、趋势、股票、FIRE） | 2026-11-07 已退役，四个补录任务标记为 retired，见 3.2 | 不再恢复；其契约和交接只作历史 |
| FIRE 研究任务、其他 lane 的活动任务 | 版本预检会拒绝 | 恢复前同样做技术续接；FIRE 另须覆盖共享继承股审计（`share_exchange_audit`）在有换股事件样本上的回归 |

收敛时 3840 处于暂停期，3840 契约要求 continuous 期间冻结管道；该补录随后于 2026-11-07 退役，契约不再约束任何研究。

### 3.1 其他 lane 重新准入（2026-11-07）

用户要求按最小改动重新准入其他 lane，并在被告知 revise 会使各 lane 暂停中的 3840 任务版本绑定过期后，仍选择现在准入、逐个 lane 继续。授权原文、范围和接受的后果见证据根 `\\FNOS\backtesting_archive\quant_research\maintenance\lane-readmission-20261107\authorization.json`。

方法沿 `period_aer.technical_continue` 的检查，但不经 3840 owner、不 continue 3840 任务：用该 lane 上次准入的请求与保存代表，在当前 main 上禁止重放地重新准备；完整账户身份相同、全部账表与独立副本 exact、审计和代表七步通过后，同一合同 `research revise`，再跑 preflight。执行脚本逐 lane 存于证据根 `executed-readmission.py`，不进仓库。

| Lane | 结果 | 依据 |
| --- | --- | --- |
| AER | 已准入：v196 → v197，preflight 通过 | 86 项运行时身份变化均不在代表账户的经济代码身份内；完整 NI `8c12c629…` 不变，7 表 exact，七步通过，重放 0，22.7 秒。按原 3840 进程环境（`PYTHONHASHSEED=20261020`、数值线程 1）运行与登记，此后 AER 派发须用同一环境 |
| EMN | 未准入，版本不变 | 冻结 provider 按硬编码路径读取已删除文件夹 `quant-research-period-pilot-stock-20261008` 中的 `fixed-inputs.json`；该文件在 CAS，但它又引用 11 个已删除的本地文件 |
| 趋势 | 未准入，版本不变 | 冻结 provider 配置按路径和 SHA 钉住 `quant-research-period-history-scopes-20261006` 中的 `representative-binding.json` 等 2 个已删除文件 |
| FIRE | 未尝试，版本不变 | Base 配置钉住的本地文件有 10 个已删除，位于 `pilot-stock-20261008`、`history-scopes-20261006`、`pilot-gaps-20261008` 等文件夹；且代表账户身份含已改的 `share_exchange_audit.py`，须真实重放并 exact 比对 |

三条阻塞 lane 缺的文件按 SHA 都在 CAS 中（首层 FIRE 10、趋势 2、EMN 11），可按原路径逐字节恢复，但这等于重建三个已删除的本地文件夹，待用户决定。EMN、趋势的失败尝试与日志保留在各自证据目录的 `failure.json`、`verify-attempt01.log`。

AER 的 3840 任务 `research-period-aer-20261006` 未被 continue；该任务同日随 3840 退役，见 3.2。FSTA v41 preflight 仍通过。定向回归 28 个文件 272 通过、1 失败；失败用例 `test_fire_pipeline_refresh.py` 把输出写到本地临时目录而代码只允许 NAS，在收敛前 main 上同样失败。

2026-11-07 B3 与 EP 核心改动后，FSTA、AER 再次被预检拒绝。这次改由公共入口 `research lane-readmit` 重新准入：FSTA v42 用重放方法，AER v198 用缓存方法。之后不再为每个 lane 写一次性准入脚本，见[执行性能记录 6.5](execution-performance-20261107.md)。

用户随后要求先准入 EMN、趋势、FIRE。上表所列阻塞都已解除：缺失文件由 `lane-readmit` 的 restore 方式按 SHA 放回原路径，并逐个记录（EMN 9 个、趋势 5 个、FIRE 0 个）；EMN v71、趋势 v91 为缓存准入，FIRE v63 为真实重放准入，10 表 exact，身份只在 `share_exchange_audit.py` 一项不同。但该代表账户（以及同一 cell 的 21 个账户）没有换股事件，所以这次重放没有覆盖上表 FIRE 一行要求的"有换股事件样本上的回归"；换股路径目前只由 EP-A3 的合成换股 fixture 与改造前 oracle 的比对覆盖，有真实换股事件的 FIRE 样本仍待在后续重放中出现时核对。五条 lane 的预检均已通过。FIRE79 研究任务仍绑定 v62，未续接。

按 lane 计算金融身份（每个 lane 只哈希自己实际导入的文件）可以避免一个 lane 的核心改动让所有 lane 一起失效。这属于身份机制的金融核心变更，尚未实施，待用户决定。

### 3.2 3840 补录退役（2026-11-07）

用户要求关闭原生 480 定义／3840 格补录，且不再影响任何研究，包括新研究及对历史策略的重新回测、复盘；随后确认按方案执行。授权原文见 `\\FNOS\backtesting_archive\quant_research\maintenance\native-3840-retirement-20261107\authorization.json`。

原代码中任务只能 completed 结案，而补录覆盖未完成，结案会被拒绝。新增管道模块 `continuity/task_retirement.py` 和 `research task-retire`（提交 5dcbe161b，金融身份不变）：只接受 active 的 `historical_supplement` 任务，写退役回执并归档回读，登记 `operational_review/<lane>/<run_id>/retirement`，以 `retired` 状态结束任务时钟，再把任务状态改为 `retired`。不声称完成，不发布 closeout，保留全部比较、交付、账户、结果、失败和时钟记录。

| Lane | 任务 | 比较 | 交付 | 状态 |
| --- | --- | ---: | ---: | --- |
| AER | `research-period-aer-20261006` | 1543 | 4093 | retired |
| FIRE | `research-period-fire-20261009` | 872 | 1748 | retired |
| EMN | `research-period-emn-20261006` | 723 | 1668 | retired |
| 趋势 | `research-period-trend-20261006` | 1107 | 2927 | retired |

退役后中央已无 active 的 `historical_supplement` 任务；AER、FIRE 的本地活动指针指向 retired 任务，新建任务不再被 "unfinished task exists" 拒绝。AGENTS、文档路由、总需求和执行层规格不再路由到 3840 契约；3840 契约、交接、Round12/13、周期覆盖需求和接手页顶部加了退役说明，只作历史。代码中 `historical_supplement` 分支只对该 scope 的任务生效；新研究及历史策略重测、复盘走普通 `research` 或 `historical_diagnostic` 任务，不受 480/3840 分母、冻结管道、owner 锁、预算和 STOP 规则约束。

未改动：3840 模型代码（`period_aer*`、`period_fire*` 等在金融身份内，删除会让所有 lane 指纹再失效，宜并入下一次计划内的金融核心变更）；四个 lane 的生效版本与合同（它们是补录期的合同，Base provider 引用已删除的本地文件夹，某 lane 开新研究时按其合同重设 Base）；FIRE 的普通研究任务 `research-57d530878e7d46c8849c0d64e6d5929c`（FIRE79 第 1 轮，2026-10-06 起仍为 active，不属于 3840）。

## 4 一次性恢复分支的过期条件

`continuity/campaign_recovery.py` 和 `runner.py` 的 `execution_recovery` 只接受 schema `native_weight_sell_recovery_v1`、`SignalFSTA` 引擎，以及写死的一对 `weight_account.py` SHA（旧 `d2ee0959…` → 新 `a08a8558…`）。它为 FSTA10-02 部分成功后的恢复而写，此后不能用于其他文件或其他 lane。

- 现在不改：任何改动都会再次改变全局金融身份，并使 v41 和 FSTA10/11 的复核依赖失效。
- 过期条件：FSTA10 恢复证据改由已归档的复核回执证明，不再需要在现行代码上实时复核。之后与下一次计划内的金融核心变更合并删除。
- 新的恢复需求不得再加一对写死的 SHA；须按原路径设计通用恢复协议。

## 5 内联代码治理

### 5.1 问题

FSTA11 没有新增任务专用的派发、续跑、采集或登记脚本，但收尾时捕获内联文本 51 段、1351 行（Python 1239、PowerShell 112），而且覆盖不完整：早期只读诊断、shell 包装和收尾后的报告操作没有捕获。历史上 `tools/research` 91 个研究轮目录每轮中位为 1214 有效行。两者口径不同，但量级相同：手写代码从文件挪进了临时命令，没有减少。

本轮记录的机械错误包括：API 参数 `ref`/`plan_ref` 混用、来源引用缺 bytes、可行性枚举错误、新旧引用格式衔接、代表参照两次选错（一次窗口、一次定义级来源）、把 `RunStore.freeze` 返回的内容哈希当文件引用。

### 5.2 逐段分类

原文为 NAS 研究根的 `inline-cost-final.json`（SHA `59c527784e97…`，124860 bytes，51 段）；`inline-cost-payload.json` 是同 51 段未加 SHA 的输入，`inline-cost-draft.json` 是早期 11 段子集。三份文件只读复制到会话临时目录后分类，原件未改。

口径：按物理行计，每段按用途归一类。"失败尝试"只含本身执行失败、随后被重写的文本；因前一输入被拒而重做的段归其功能类，另列返工行。研究者写的假设、公式和复盘正文计入所在类的剩余，入口只能把它们从 Python 移到 JSON 草稿。"原有入口"指 75c05ddbd 已有的 `batch_inputs` 检查与 `batch-review-template`。

| 类别 | 段号 | 行 | 其中返工 | 原有入口覆盖 | 本次新增覆盖 | 剩余 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| B 批输入 JSON 组装（冻结配置、来源范围、代表请求） | 1–12、41 | 381 | 188 | 18 | 200 | 163 |
| E 证据整理与清理 | 26–29、31、33–37、42、44–48、50 | 506 | 0 | 0 | 361 | 145 |
| C 复盘输入与指标投影 | 15–23 | 255 | 0 | 89 | 91 | 75 |
| D 故障诊断 | 0、38、39 | 65 | 0 | 0 | 0 | 65 |
| F 失败尝试 | 30、32、49 | 100 | – | 0 | 68 | 32 |
| A 引用与命令输入包装 | 13、14、24、25、40、43 | 44 | 6 | 6 | 38 | 0 |
| 合计 | 51 段 | 1351 | 194 | 113 | 758 | 480 |

B 的返工来自参数名（2）、就绪卡枚举与 bytes（5）、两次代表参照（7–12）和周期编号修复后的重冻（41）。F 三段的原因分别是 PowerShell `Split-Path` 参数集冲突、任务投影外层 `record` 未展开、内联载荷超过 Windows 命令行长度。

按本轮文本估算，若下一轮重复 FSTA11 的操作，手写剩余约 480 行：研究内容约 101 行（C 75、B 中候选假设与公式 26）改为 JSON 草稿字段，机械与诊断代码约 379 行，仍高于第 6 节的 300 行目标。这是估算，不是测量，下一轮按同口径实测。

### 5.3 已实施入口

| 能力 | 入口 | 替代的段与行 |
| --- | --- | --- |
| 派发前统一检查（原有） | 每个 `research batch-*` 先调用 `batch_inputs.require_valid` | 参数名、文件引用 SHA/bytes、冻结配置键与 Base、就绪卡、具名函数、输出目录、代表参照 cohort/本金、复盘六段与报告来源；所有问题一次列出，不加载数据、不派发、不写中央。避免 5、24 |
| 复盘草稿（原有） | `research batch-review-template` | 16、18、20、22、23 的机械部分 89 行 |
| 命令输入写入 | `batch_inputs input KEY=VALUE`，`@PATH` 生成带 bytes 的引用，可带 `--action` 先检查 | A 类 38 行 |
| 冻结配置模板 | `research batch-freeze-template` | 4 的机械部分 51 行、8、11，共 91 行 |
| 代表输入与参照定位 | `research batch-representative-template` | 6、9、12、41 的机械部分，共 109 行；参照账户须同 cohort、同本金、同定义级来源，否则列出各账户来源对应的定义 |
| 复盘事实投影 | `batch-review-template` 草稿的 `facts`（`reporting.review_facts`） | 15、17、19、21，共 91 行；原单位，不新增指标或门槛 |
| 归档回读 | `closeout archive-readback` | 26、29、42 及 48 的归档部分，共 106 行 |
| 临时文件清理 | `closeout cleanup-plan / cleanup-move / cleanup-verify` | 28、44、34 的清理部分、31、35、45、36 与 47 的核验部分，共 200 行，另替代失败的 30 |
| 计时摘要 | `closeout timing` | 33，另替代失败的 32 |
| 收尾草稿 | `closeout closeout-template` | 50 的证据与文档部分 25 行，另替代 49 的同一部分 |
| 文档链接 | `closeout doc-links` | 37 |

用法见 [provider 入口](provider-entry.md)。模板只生成输入，派发仍走原 `batch-freeze`、`batch-validate`、`research revise` 与中央准入；清理只移动不删除，目标必须是 `D:\cleanup` 下的新目录。

### 5.4 验证

固定环境：`D:/miniconda3/envs/backtesting`，Python 3.10.19、pandas 2.3.3、numpy 2.2.6、pyarrow 可用、pytest 9.0.2；`PYTHONPATH` 指向本仓库 src，`quant_research_signals.__file__` 已核对。

- 75c05ddbd 上运行 `test_signal_batch_inputs.py`、`test_signal_workflow.py`、`test_signal_provider.py`、`test_signal_release.py`：42 项全部通过（68.2 秒），无失败需修。此前云端环境的失败确为环境原因。
- 本次改动后同四个文件加新增 `test_signal_closeout.py`：55 项全部通过（85.2 秒），其中新增 13 项。新增用例覆盖参照账户定位与来源错配提示、冻结模板拒绝沿用模板公式、事实投影、输入写入与检查、归档回读的 schema 与逐文件核对、清理的路径/成员/未归档/中断续移、计时外层、收尾草稿和链接检查。
- 真实数据只读核对，输出只写会话临时目录，不写 NAS 研究根或中央：
  - `review_facts` 对 FSTA11 五项共 40 个 cohort 与原内联投影一致，如 FSTA11-02 滚动 12 月 71/72、36 月 47/47，连续个股盈亏差合计 13290416.06 元。
  - `batch-freeze-template` 以 FSTA11 provider 为模板、reference-scope 市场为来源：references、formats、limitations、snapshot_root、market_ref、base_config、base_metadata 及 Base 规格与实际冻结配置逐字段相同；候选只在有意改写的定义字段不同，scope 只差 budget_basis 与 frozen_at。首次运行时入口自检拒绝了 FSTA11 就绪卡：其 history_refs 中的 plan.md 仍指向已清理的工作树路径，复用旧卡须改引 main 中同一报告。
  - `closeout-template` 对已结案 FSTA11 生成 287 个引用，包含实际 closeout 输入的全部 279 个且 SHA 相同；多出的 8 个是结案后写入的文件。
- `financial_runtime()` 与 HEAD 源码逐项相同（96 项）。改动只在 `quant_research_signal_runtime` 与管道模块 `continuity/cli.py`。

### 5.5 对正式派发的影响

检查、模板和 CLI 改动不改变金融身份，但 `batch_inputs`、`workflow`、`reporting` 属于 `source_release` 的执行闭包。FSTA11 冻结批计划不能由当前 checkout 续跑或重采集（需要时按其冻结发布物恢复）。下一轮须冻结新 provider，并在中央版本中准入，这与每轮的正常流程一致。

### 5.6 剩余项

按剩余行数从高到低：

1. 来源审阅与周期/市场配置（1、7、10，76 行，其中审阅结论由研究者写）和官方交易日历采集（3，40 行）：可做 `batch-market` 输入模板及日历入口，需先确认日历来源的授权与载体。
2. 收尾计量（27 的 probe 与计时汇总 24 行，34、49、50 的内联成本与维护行数约 87 行）：属本治理任务的计量，宜并入计时与收尾入口。
3. 冻结可执行源码复现后归档（48 的复现部分 27 行）和最终中央审计（46，24 行）。
4. 故障诊断（0、38、39，65 行）：一次性，暂不通用化。
5. 非 `batch-*` 研究动作（如 `task-period-plan`）不经过 `batch_inputs` 检查，2 的参数名错误仍可能重现。
6. 额外证据合并归档（36、47 余下 15 行）及各段 reason 与修订审阅记录（12 行）。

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

## 8 B3 同负载对照（进行中）

2026-11-07 按用户要求开始。工程根 `\\FNOS\backtesting_archive\quant_research\tests\b3-execution-20261107`，入口 [execution_b3.py](../../tests/engineering/execution_b3.py)。每次运行在新目录、空工程账户缓存中，对 FSTA11 冻结请求重做 batch-run 的 prepare、来源观察和 run_campaign；不写中央、不写生产缓存，逐账户按目标、成本、窗口与生产 campaign 账户配对，用 `compare_account_tables` 比账表。

前四次在任何账户写入前或首个 cohort 后被既有门拒绝，原因与修正逐一留在根目录 `W1-A*-failure.json`：冻结 provider 的研究专用发布门（改为声明 `engineering_fixture` 目的）；派发时 provider 早于周期编号修复（改用 v41 的同规格 provider）；就绪卡引用已删除工作树的 plan.md（仅在 SHA 相同时改指 main 副本）；研究任务传入的描述性比较协议（按任务同样传入）。

协议 v5（提交 b5f98dfa1）下的 W1 基线：FSTA11-02 × continuous、cash_start_2024，冷缓存，30 个账户全部新算。

| 项 | 实测 |
| --- | ---: |
| 整体墙钟 | 1301.2 秒 |
| 父进程 CPU | 1235.8 秒（单进程，CPU 受限） |
| 峰值进程树 RSS | 1.309 GiB |
| prepare（含来源观察） | continuous 54.2 秒，2024 44.7 秒 |
| campaign | continuous 1009.2 秒，2024 191.6 秒 |
| 账户回放与审计 | 1147.1 秒，占整体 88.2% |
| 写入、回读、缓存发布、查找 | 11.1、8.8、17.4、0.7 秒 |
| 与生产账表 | 30/30 exact；身份仅 packet 哈希（30）与研究专用实施检查字段（10）不同 |

不计入：研究专用的发布校验与中央交付登记。关键路径是单进程逐账户回放与完整审计，NAS 读写不是瓶颈。

### 8.1 B 方案：账户级并行（金融核心变更）

cohort 级并行不可行：研究模式下各 cohort 的 campaign 在运行中多次按版本条件写同一条中央任务记录，研究模式的账户身份又在 `runner.py` 内按任务合同计算。因此改为在一个 campaign 内并行独立账户：提交 d7079f23c、df51f9f2f 修改 `runner.py`，并让有限串行模式的冻结 `concurrency` 允许 1 或 2。调用方在准备前启动 `AccountWorkers`（父进程加一个 worker），worker 通过同一公开 `prepare` 自建 adapter，与父进程同时准备；每个账户先由 worker 重算并核对父进程给出的完整账户身份，再回放与完整审计。写入、回读、缓存发布、账户引用、事件及全部中央步骤仍按原顺序在父进程串行执行；恢复路径和已绑定 provider pool 拒绝该选项。batch-run 按冻结 scope 的 `concurrency` 启用。新增 5 项单元用例，相关回归 92 项通过。

过程中的失败均留在工程根：W8-A1 因 Root 在运行中修改 `runner.py` 使下一 cohort 的运行时指纹不符而作废（未在混合代码上重跑）；W1-B1、W1-B2 的 worker 在工程离线上下文中准备，无法从 CAS 取回已删除本地文件，改为由调用方在 campaign 之前启动 worker。A 与 B 因此都用同一提交 df51f9f2f 和在该代码下冻结的同规格工程 provider，A 为单进程，B 为两个进程。

### 8.2 配对结果（协议 v8，W8：FSTA11-02 × 8 cohort，冷缓存，每次 120 个账户全部新算）

| 配对 | A 墙钟 | B 墙钟 | B/A | 连续 cohort B/A | 峰值进程树 RSS A / B |
| --- | ---: | ---: | ---: | ---: | --- |
| 1（AB） | 2352 秒 | 1448 秒 | 0.6155 | 0.5625 | 1.32 / 2.00 GiB |
| 2（BA） | 2068 秒 | 1353 秒 | 0.6542 | 0.5865 | 1.36 / 2.03 GiB |
| 3（AB） | 2086 秒 | 1432 秒 | 0.6868 | 0.6175 | 1.32 / 2.05 GiB |

- B3（主要负载中位 B/A≤0.80）：中位 0.6542，最大 0.6868，**通过**。W1 两 cohort 抽查为 780 对 1301 秒。
- B5：六次运行各 120 个账户全部与生产账表 exact；六次产生的 120 个账户地址与 manifest SHA 完全相同，并行不改变任何账表或审计。
- B8（同负载总峰值 RSS B/A≤1.10）：约 1.51–1.55，**未过**；绝对值 2.05 GiB 在冻结的 4 GiB 预算内。进程级并行必然多一份市场数据。用户 2026-11-07 裁决按例外接受：仅适用于本方案（父进程加一个账户 worker，冻结 `concurrency` 为 2），4 GiB 绝对预算及每批派发后的进程树内存检查不变；原未过的比例照实留史，不改判为通过。
- 未验证：真实研究模式 batch-run 以 `concurrency=2` 派发（worker 在 `python -m quant_research.cli` 下的发布入口检查、中央串行写入），首次使用前须在实际入口空跑。

证据：工程根 `pair-summary.json`、各次 `result.json` 与日志，归档回执 `\\FNOS\backtesting_archive\quant_research\tests\b3-execution-20261107-archive.json`。

### 8.3 后果

金融身份变化 2 项（`runner.py` 与 `provider_binding.py` 检查表达式），FSTA v41 与 AER v197 的 preflight 现在都会拒绝，下次派发前须重新准入：FSTA 下一轮按常规冻结新 provider（scope 的 `concurrency` 取 1 或 2）并在中央版本准入；AER 可沿 3.1 的缓存方法。

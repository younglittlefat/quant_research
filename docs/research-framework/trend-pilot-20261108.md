# 趋势 lane 有限试点（2026-11-08）

用户 2026-11-08 要求开始趋势试点的工程部分。依据是总需求 §7 的 P5/P6（其他 lane 扩面）、[有限采用计划](composition-remediation.md) §3–§4 与[执行性能记录](execution-performance-20261107.md) §8.11 中"趋势新引擎尚未进入研究路径"。单 Root，不开 subagent，不新建 worktree，不新增 `tools/research` 脚本，不改金融语义。本文件先冻结范围、oracle、负载与预算，再记录实施与结果。

## 1 现状与目标

趋势的研究轮走普通 trial 路径（`research run` → `continuity/execution` 的 `compute` 与 `evaluate`），不走 FSTA 的批入口。每轮都在 `tools/research/<task>/` 下手写一个候选 provider（第 61 轮为 `provider_v2.py`），由它加载冻结桥接 `tools/trend_provider.py`，桥接再按 SHA 执行 `tools/trend_account.py`。第 61 轮的 Base 是桥接的原生模式，读取已准入的保存账户。

试点目标：趋势的一轮研究不再手写 `tools/research` provider，新路径不执行任何 `tools` 代码，账户用 `markets/trend_account.py` 回放；结果与原路径逐表 exact，机器时间实测。

与 2026-11-08 方案说明的偏差（看结果之前确定）：方案原说"把 signal_runtime 的批入口推广到按 lane 注入"。读代码后确认趋势轮次不用批入口，批入口的多 cohort 机制是 FSTA 专有，所以本试点只做 lane 级的公共 provider，接到趋势已在用的普通 trial 路径上，不改批入口。

## 2 范围（冻结）

| 项 | 内容 |
| --- | --- |
| lane | `trend_following` |
| 能力 | 声明式目标权重（weights）；有状态原生 Base 只读已准入的保存账户并重新审计，不重算 |
| 账户模型 | 趋势 ETF 现金账户：CNY 100,000、空仓起账、100 股整手、佣金 3bps 最低 5 元、滑点 5bps（压力 10bps）、T 日收盘决策、T+1 原始开盘执行；引擎 `quant_research.markets.trend_account` |
| 新增代码 | `quant_research_signals.trend`：第 61 轮 5 个机制的具名纯函数；`quant_research_signal_runtime.adapter`：不依赖试验请求的趋势准备函数；`quant_research_signal_runtime/trend_provider.py`：冻结与准备入口、账户适配器 |
| 不变 | 冻结 provider、历史轮次、`tools` 下全部文件、lane 的评价函数与 qualification provider（`tools/trend_qualification.py` 属 mandate 的固定评价，不属候选路径） |
| 不在本试点 | 以新引擎作执行准入、发布新 provider 版本、revise 趋势 lane、首轮正式研究：都改变趋势的执行绑定或开始研究，须用户另行授权 |

## 3 负载与 oracle（冻结）

负载 L-T 为第 61 轮全部 5 个已完成试验（`TREND61-COLOSS-BUDGET-REPAIR1`、`-PATH-JACKKNIFE`、`-LIQUIDITY-RECOVERY`、`-GAP-RISK`、`-CLOSE-VWAP`），每个试验的全部角色（候选、全部对照、deployed Base）× normal/cost/delay，窗口 2020-08-13 至 2026-09-08。共 108 个账户（LIQUIDITY-RECOVERY 有 8 个角色、24 个账户，其余各 7 个角色、21 个账户）。选它是因为它是最近一轮完整研究，不是按速度挑选；首次失败的 `TREND61-COLOSS-BUDGET` 没有完成的账户，不纳入。

oracle：
1. 归档账户：5 个试验的 artifact bundle 按 SHA 回取到工程根 `\\FNOS\backtesting_archive\quant_research\tests\trend-pilot-20261108\oracle`，每个账户 8 张表（corporate_actions、daily_account、daily_equity、decisions、execution_contract、fills、positions、targets）。已核对：deployed 的三个情景与 mandate 中缓存的原生 Base 账户逐表 exact。
2. 原 provider：`provider_v2.py`（751f4df0）、`trend_crossasset_momentum.py`（b9d62f99）、`parent_corr` 的 `provider.py`（9a1292fd）、第 60 轮 `provider.py`（a32f471c）、桥接 `tools/trend_provider.py`（e25e276f）与引擎 `tools/trend_account.py`（89659f2e），只在隔离工程中运行，用于目标、决策日、回执与实施声明的对照。缺失的原文件按 SHA 从对象库取到工程根，不恢复已删除的 worktree。
3. 归档评价：每个试验的 `evaluation.json` 中的 comparisons 与 checks。

## 4 判据与预算（冻结）

| 项 | 判据 |
| --- | --- |
| 正确性 | 新路径每个角色的目标、决策日、回执、实施声明与原 provider exact；108 个账户的 8 张表与归档 exact；每个试验的 comparisons 与 checks 与归档 exact。不加 epsilon |
| 新路径边界 | 候选与 Base 的准备和回放不导入、不执行 `tools` 下任何文件；同一进程内每个账户只审计一次，评价进程的独立重审计保留 |
| 计时 | 每个试验跑 A（原 provider + tools 引擎）与 B（新 provider + src 引擎），各两次，按 A1、B1、B2、A2 严格逐个、冷缓存、性能核、研究现行 2 个账户进程；计 compute 与 evaluate 的墙钟和分段 |
| 资源 | 进程树峰值 RSS ≤ 4 GiB；每个角色的 prepare ≤ 120 秒；工程计时总机器时间 ≤ 3 小时 |
| 停止 | 任一项不 exact 即停止该路径，保留失败，只修受影响代码并只重跑受影响试验；不换试验、不放宽判据 |
| 评价并行 | 事前规则：B 的第一个计时试验中，若 evaluate（准备加串行重审计）超过该试验机器时间的 1/4，才在本试点内实施评价重审计并行；否则留作后续 |

工程入口放在 `tests/engineering`，工程输出全部在上述 NAS 工程根内，不写中央，不写生产缓存，不创建研究 task。

## 5 实施

| 位置 | 内容 |
| --- | --- |
| `quant_research_signals/trend.py` | 第 61 轮的 5 个公式写成具名纯函数 `coloss_budget`、`path_jackknife`、`liquidity_recovery`、`gap_risk`、`close_vwap`，共用生命周期 `session_selection`（每 20 个会话一次，复用 `allocation_policy`、`weighted_target`、`live_risk_cap`）；`session_quotes` 按原桥接的过滤与透视取开盘、收盘、成交额与成交量 |
| `quant_research_signal_runtime/adapter.py` | `prepare_trend_inputs`：不依赖试验请求，冻结的资产、窗口与资本经共用的 `trend_prices` 对照源与执行准入核验；`_validate_spec` 对它核准入、runtime 与 quotes/events/calendar/event_proofs 的 SHA 血缘 |
| `quant_research_signal_runtime/trend_provider.py` | `freeze` 为试验的每个角色（候选与全部对照，各一个 arm）冻结一个 provider，另给原生 Base 一个 `base` 角色；`prepare` 读取冻结 packet 与准入视图，构建该角色的信号；适配器 `SignalTrend` 保留原桥接的 preflight 与审计检查，回放调用 `markets/trend_account.py`，直接使用引擎回放时返回的审计，同一进程每个账户只审计一次；原生 Base 按 SHA 读保存账表并用同一引擎审计。研究用途必须同时满足：mandate 的 Base 就是本 provider 的 `base`；有覆盖该引擎 SHA 与源准入的执行准入；提交源码核验通过。缺任一项都拒绝 |
| 闸门 | `trend_provider.py` 加入 HOT 清单；`tests/test_signal_trend_provider.py` 以 `tools/trend_provider.py` 加 `tools/trend_account.py` 为 oracle，逐表核对权重角色与原生 Base 的回放与审计，并覆盖每账户只审计一次、preflight 拒绝、研究用途拒绝、冻结拒绝、packet 篡改拒绝，以及不导入、不执行 tools；`tests/test_signal_holdout_causality.py` 增加 5 个公式改动未来报价不影响过去目标的反例 |

实施中的偏差与发现（都在正式计时之前确定）：
- **公式写成具名函数。** 初版是一个按 `model` 字符串分支的选择器，被现有闸门 `test_mechanism_selector_branches_do_not_grow` 拒绝；改为每个公式一个具名函数，没有往白名单里加分支。
- **准备开销。** 开发冒烟中单个角色准备约 2.6 秒，剖析发现两处浪费：preflight 跑了两次（provider 内部一次，`execution.prepare` 一次），且可用报价集合逐个遍历 16 万个 Timestamp；每个角色还要核对 24 张 Base 表的 NAS 引用。改为只由 `execution.prepare` 跑一次 preflight（原桥接也不在 prepare 里调用它），可用报价改为向量化成员检查，Base 表只放进 `base` 角色的依赖。单个角色准备降到约 1.6 秒，原生 Base 约 0.5 秒。
- **评价并行未实施。** 冒烟中 B 的 evaluate 为 25 秒，占试验 60 秒的 42%，超过 §4 事前规则的 1/4。但实施要改 `continuity/execution.py`，它是全局金融身份的整文件，改动后五条 lane 都要重新准入并 revise，超出本次工程授权。所以这一项留待用户决定，可与按 lane 计算金融身份一并考虑。evaluate 中约 9 秒是 7 个角色的准备，约 16 秒是 21 个账户的串行重审计。重审计只需要 Base 审计器，worker 只准备 `base` 角色（约 0.5 秒）即可，所以这一项实施后确有收益。
- **全局身份未变。** 本试点只改 `quant_research_signals` 与 `quant_research_signal_runtime`，两者都不在全局金融身份内；改动后五条 lane 预检通过，runtime SHA 仍为 `80faec32…`。

开发冒烟（工程根 `dev/`，不计入结论）：5 个试验全部角色的目标、决策日、回执、实施声明与形成轨迹 exact；CLOSE-VWAP 的 B 臂 21/21 账户与评价 exact，墙钟 60 秒。

## 6 结果（代码 3acda4984）

**条件。** 工程根 `run1`，代码为已提交且无未提交改动的 3acda4984。先对 5 个试验正式冻结并做目标对照，再按试验依次跑 A1、B1、B2、A2：严格逐个、冷缓存、性能核（放置均为 applied）、两臂都用研究现行的 2 个账户进程；最后逐账户对照。批次 14:36 至 15:45，共 69 分钟。A 是当前 main 上的原路径（归档 provider、tools 桥接与 tools 引擎），不是 EP 之前的 15f8603c3。

**表 1　每个试验的机器时间（两次均值，秒）**

| 试验 | 账户 | A：compute / evaluate / 合计 | B：compute / evaluate / 合计 | B/A |
| --- | ---: | --- | --- | ---: |
| COLOSS-BUDGET-REPAIR1 | 21 | 170.0 / 135.2 / 305.1 | 33.2 / 24.2 / 57.4 | 0.188 |
| PATH-JACKKNIFE | 21 | 168.0 / 135.0 / 303.0 | 32.8 / 24.9 / 57.7 | 0.191 |
| LIQUIDITY-RECOVERY | 24 | 224.0 / 164.6 / 388.6 | 43.6 / 32.8 / 76.4 | 0.196 |
| GAP-RISK | 21 | 170.5 / 139.7 / 310.1 | 33.9 / 24.6 / 58.5 | 0.189 |
| CLOSE-VWAP | 21 | 182.8 / 137.3 / 320.1 | 34.9 / 26.9 / 61.8 | 0.193 |
| 合计 | 108 | 1627.0 | 311.8 | **0.192** |

compute 分段的每次运行均值（秒）：
- 角色准备：A 6.5，B 9.6。新路径每个角色多了规格与代码闭包核验，并在公共信号层计算目标。
- 账户回放与审计（2 个进程）：A 169.4，B 18.8。B 用 src 引擎，且去掉了桥接里的第二次审计。
- 写入：A 6.3，B 6.4。

evaluate 中，A 用 tools 引擎逐账户重审计；B 的重审计用 src 引擎。

**正确性。**
- 5 个试验共 36 个角色的目标、决策日、回执、实施声明与形成轨迹，与原 provider exact。Base 的回执只有 `policy_config_sha256` 一列按设计不同，它记录的是各自 provider 的配置。
- 20 次运行共 432 次账户对照（108 个账户 × 4 次），8 张表全部与归档 exact；A 的两次也逐表复现了归档。
- 20 次运行的 status、checks、comparisons、inference 与 qualification checks，都与归档 `evaluation.json` exact。
- 进程树峰值 RSS 两臂都是 1.70 GiB。

**验收（对照 §4）。**

| 项 | 结论 |
| --- | --- |
| 正确性 | 通过 |
| 新路径边界 | 通过：候选与 Base 的准备和回放不导入、不执行 tools，有测试与 AST 检查；每个账户在同一进程只审计一次。evaluate 仍调用 mandate 的固定评价 `tools/trend_qualification.py`，它属 lane 评价，两臂相同，本试点未改 |
| 计时 | 完成：试验级机器时间为 A 的 0.192（约 5.2 倍） |
| 资源 | 峰值 1.70 GiB ≤ 4 GiB；工程计时 69 分钟 ≤ 3 小时 |
| 停止 | 未触发 |
| 评价并行 | 规则已触发，未实施，见第 5 节 |

**整轮推算（推算，不是实测）。** 第 61 轮共 4101 秒，其中机器工作 1801 秒（执行性能记录 8.3）。机器部分乘 0.192 后约 346 秒，整轮约 2646 秒，为原来的 0.645。agent 的阅读、设计与复盘时间假定不变。

**证据归档。** 整个工程根（oracle、dev、run1）用 `closeout archive-readback` 归档：5,709 个文件、474.7 MB，逐个核对 bytes 与 SHA，回读到 `D:\cleanup\trend-pilot-20261108-readback`。回执为 `\FNOS\backtesting_archive\quant_research\tests\trend-pilot-20261108-archive.json`（SHA 89662af1…）。

## 7 剩余步骤（须用户授权）

1. **以新引擎作执行准入。** 写一份执行准入记录，覆盖 `markets/trend_account.py` 的 SHA 与源准入，证据是本试点的逐表对照与 Base 审计。provider 在研究用途下要求这份记录。
2. **发布新 provider 版本并 revise 趋势 lane。** mandate 的 Base 要改为本 provider 的 `base` 角色。注意：第 61 轮（v57）的 deployed Base 就是缓存的原生账户，本试点已核对 exact；但当前生效的 v92，其 deployed 是 `Source85_complete_fallback_plus_original_T42_12_2021` 路由链。revise 之前要先确定这条路由链在连续窗口上对应的已准入保存账户，或者另行决定新一轮的 Base。
3. **首轮正式研究。** 按趋势 skill 至少做 5 个不同候选，实测整轮机器与 agent 时间，再决定是否默认采用。
4. **评价重审计并行。** 要改 `continuity/execution.py`，触发五条 lane 重新准入；宜与按 lane 计算金融身份一并决定。

## 8 机器时间降到 1/10 的预调研与第一步（2026-11-08）

用户要求机器计算时间降到 1/10，正确性不得有任何损失，并要求先做代码检查和小范围预调研。剖析与原型都只在 scratch 和工程根 `dev/` 中进行。

**新路径一个试验（21 个账户）约 60 秒的去向。**
- 父进程准备 7 个角色：约 9.6 秒。
- 账户回放（2 个进程）：约 18.8 秒。每个账户 1.40 秒，其中：
  - 把 15 万行行情转成按日字典 0.62 秒（回放与引擎审计各转一次）；
  - 引擎审计 0.55 秒；
  - 逐日回放约 0.25 秒。
- 写入 NAS：6.4 秒。
- evaluate：25 秒（7 个角色再准备一遍，加 21 次串行重审计）。

**原型（与当前结果逐表 exact）。**
- 行情转换在进程内按内容只做一次：21 个账户的回放从 23.2 秒降到 15.6 秒，重审计从 11.5 秒降到 7.9 秒。
- 同一进程里第二次准备 7 个角色需 7.3 秒，复用后只剩核对引用的约 0.9 秒。

**排除的方案。**
- **在 provider 层只传本试验交易代码的行情：会改变账表。** 引擎会给全部资产的拆分事件记一行，并在 positions 中给未持有的代码记 0 股，要读这些代码的收盘价。
- **一轮内共享角色的账户复用：在当前结构下不省时间。** 归档显示每个试验有 12 个账户与其他试验目标相同，其中 9 个的 provider 也相同。但从共享缓存复用的账户必须在当前进程重新审计；在 2 个进程下，串行的重审计与复制抵消了省下的回放，净收益约为 0。

**第一步：evaluate 复用同进程的信号（deff921f0）。**
- `adapter.build_signal_once` 每次调用都完整核验：环境、输入字节与 SHA、解码后输入的指纹、规格、已加载代码的闭包。
- 只有规格声明、输入引用、输入指纹与环境全部相同才复用，命中时返回深拷贝。`build_signals` 拆成行为不变的核验段与计算段。
- 同一进程内的重算本来就发现不了随机种子导致的不确定性（同一进程的种子相同），机制又必须是纯函数，所以复用不降低检测能力；评价阶段的独立重审计照常执行。
- 测试覆盖：命中时机制不执行、返回的是副本、输入被改动时拒绝，以及换一个声明时重新计算。

**第一步实测（run2，代码 deff921f0）。** 5 个试验按 B1、C1、C2、B2 交替。B 是 run1 冻结的旧 provider，C 是新冻结的 provider：

| 试验 | B（compute / evaluate） | C（compute / evaluate） | C/B |
| --- | --- | --- | ---: |
| COLOSS-BUDGET-REPAIR1 | 55.95（31.71 / 24.24） | 51.19（30.63 / 20.56） | 0.915 |
| PATH-JACKKNIFE | 54.80（31.08 / 23.73） | 52.95（31.43 / 21.52） | 0.966 |
| LIQUIDITY-RECOVERY | 63.72（36.30 / 27.42） | 60.25（36.19 / 24.07） | 0.946 |
| GAP-RISK | 56.44（31.70 / 24.75） | 52.74（32.35 / 20.40） | 0.934 |
| CLOSE-VWAP | 57.60（32.42 / 25.18） | 56.06（34.22 / 21.85） | 0.973 |
| 合计 | 288.5 | 273.2 | **0.947** |

- evaluate 合计从 125.3 秒降到 108.4 秒，compute 不变。
- 正确性：C 的 5 个试验全部角色的目标 exact；20 次运行的全部账户逐表与评价都与归档 exact。峰值 1.70 GiB。
- 本批负载低于 run1，B 合计 288.5 秒，run1 为 311.8 秒，所以只比较同批的 C/B。按 run1 的 B/A 0.192 推算，C 约为 A 的 0.18。
- 证据：run2 已归档并回读到 `D:\cleanup\trend-pilot-20261108-run2-readback`，共 4,163 个文件，回执 `\FNOS\backtesting_archive\quant_research\tests\trend-pilot-20261108-run2-archive.json`（SHA 56862ab6…）。

**剩余手段与金融身份。** 余下手段都会改变全局金融身份：
- 引擎内按内容缓存行情转换（`markets/trend_account.py`）；
- evaluate 重审计并行（`continuity/execution.py`）；
- worker 只建账户适配器，以及账户写入由 worker 并行（`runner.py`）；
- 多于 2 个进程（`runner.py`，且需 B8 裁决）。

按原型推算，全部做完约为 A 的 0.10–0.12，在 1/10 附近，不能保证稳过。

按 lane 计算金融身份只对引擎那一项有效。`runner.py` 与 `continuity/execution.py` 在每条 lane 的路径上，任何 lane 的身份都必须包含它们；而且 `runner.py` 属于代码锁定的 financial38，只能整文件哈希。所以其余各项无论如何都要五条 lane 重新准入。可选做法有两种，都需用户决定：
- 把这些改动攒成一批，只做一次重新准入；
- 改身份机制本身：按 lane 计算身份，并把 `continuity/execution.py` 改为只哈希检查表达式与指定金融函数的混合模块。这属于治理层面的金融核心变更。

## 9 动身份的一批改动与一次重新准入（2026-11-08）

用户选择把改变全局金融身份的提速改动攒成一批，最后只做一次五条 lane 的重新准入，并要求正确性有绝对保障。研究仍按 B8 用 2 个账户进程。代码为 7d6f087dc。

**改动。**

| 位置 | 内容 |
| --- | --- |
| `markets/trend_account.py` | `PreparedQuotes`：在每个账户适配器上只做一次回放原有的查重、按会话的报价记录和报价代码集合，推导与回放、审计原来的方式完全相同；按会话的报价记录还在进程内按内容只保留一份，先以内容哈希定位，再用 `DataFrame.equals` 与索引逐值比对确认，返回只读映射，任何账户都改不动；不传 `PreparedQuotes` 时引擎与原来逐行一致 |
| `quant_research_signal_runtime/trend_provider.py` | 适配器在回放与审计中使用同一个 `PreparedQuotes` |
| `continuity/execution.py` | evaluate 照原顺序做完每个账户的身份与 manifest 检查，再在计划的进程中加载保存账户、用固定审计器审计，最后仍按原顺序逐个检查结果 |
| `runner.py` | `audit_accounts_parallel`：worker 经公共 prepare 只准备审计器角色，必须与父进程的审计器指纹（引擎、来源、执行会话、资本）完全相同才开始审计；进程数按一个探测 worker 准备之后的实测内存决定（8.6 采纳的规则），探测 worker 与父进程的准备同时启动，并且从启动起就在内存守护内；连一个与父进程同样大的 worker 都放不进 4 GiB 预算时，不启动任何 worker，保持串行 |

**闸门。**
- 引擎在使用与不使用 `PreparedQuotes` 两种情况下，账表、审计以及对篡改账表的判定都与 tools 引擎 exact。
- 只有完全相同的行情才复用缓存，值或行序变化都会重新计算；缓存的映射不可修改。
- 并行审计与串行逐项相同；审计器不同或账表被篡改时整批拒绝；探测 worker 用的是实测内存，预算不足时串行。
- 全量测试 48 个失败，全部是已有失败，是 main 基线的子集。

**不做的两项（风险大于收益）。**
- worker 自己写账户：会改变 `execute_account` 中新算与复用的记账，并多一次重审计，每个试验只省约 2.5 秒。
- worker 只建账户适配器：每个试验约省 1 秒。
- 另外，每次准备都对冻结 provider 的约 57 个引用重新核对 SHA，代码闭包也重新核验，这些是正确性保障；按 R-12 的规定，也不能凭路径或修改时间跳过。FSTA 的正式冻结 provider 同样放在 NAS，所以这部分开销是真实的。

**实测（run3，代码 7d6f087dc）。** 5 个试验按 A1、C1、C2、A2 交替，A 为原路径（归档 provider、tools 桥接与 tools 引擎），C 为新冻结的 provider：

| 试验 | A（compute / evaluate） | C（compute / evaluate） | C/A |
| --- | --- | --- | ---: |
| COLOSS-BUDGET-REPAIR1 | 232.08（157.41 / 74.68） | 31.69（20.37 / 11.32） | 0.137 |
| PATH-JACKKNIFE | 230.91（156.21 / 74.70） | 32.78（20.82 / 11.95） | 0.142 |
| LIQUIDITY-RECOVERY | 285.60（192.58 / 93.01） | 37.98（24.90 / 13.08） | 0.133 |
| GAP-RISK | 231.38（156.06 / 75.31） | 30.55（19.63 / 10.92） | 0.132 |
| CLOSE-VWAP | 262.89（176.60 / 86.29） | 34.84（22.36 / 12.48） | 0.133 |
| 合计 | 1242.9 | 167.8 | **0.135** |

- **正确性**：C 的 5 个试验全部角色的目标 exact；20 次运行共 432 次账户逐表对照、全部评价都与归档 exact；峰值 RSS 为 A 1.73 GiB、C 1.67 GiB。
- **A 也变快了**：evaluate 的并行重审计属于共享执行层，A 的旧 provider 一并受益，其 evaluate 合计从 run1 的约 712 秒降到 404 秒。所以同批的 0.135 低估了总提速。
- **与改动之前的原路径比**：run1 的 A 为 1627.0 秒，两批 A 的 compute（未改动）之比为 838.9 / 915.3 = 0.917；按此折算，改动之前的原路径在本批负载下约 1492 秒，C 约为它的 **0.112**。这是推算，不是同批实测。
- **结论**：1/10 未达到，差约 10%。剩下的可行手段是多于 2 个进程（需用户的 B8 裁决）；其余手段或已排除，或需要放弃已采纳的核验。
- **证据**：run3 与 dev 已归档并回读到 `D:\cleanup\trend-pilot-20261108-run3-readback`，共 5,729 个文件，回执 `\FNOS\backtesting_archive\quant_research\tests\trend-pilot-20261108-run3-archive.json`（SHA ef8bc0a3…）。

**一次重新准入**（证据根 `\fnos\backtesting_archive\quant_research\maintenance\lane-readmission-20261108-ep3`）：

| Lane | 版本 | 方法 |
| --- | --- | --- |
| 趋势 | v92 → v93 | cached |
| AER | v199 → v200 | cached |
| FSTA | v43 → v44 | replay，接续上一次重新准入；mandate 只换 Base provider 绑定 |
| EMN | v72 → v73 | rerun，接续上一次 |
| FIRE | v64 → v65 | rerun，接续上一次 |

- 每条 lane 都只变了 3 项 runtime 条目，除 FSTA 的 Base 绑定外 mandate 不变；全部按登记环境预检通过，新的 runtime SHA 为 `c7578c9e…`。
- 授权与不授权的事项见证据根的 `authorization.json`：不改 mandate 的其他部分，不续接 FIRE79，研究仍用 2 个进程，不把趋势 lane 绑到新的趋势 provider。
- 证据根已归档并回读到 `D:\cleanup\lane-readmission-20261108-ep3-readback`，共 308 个文件，回执 SHA e0557a2a…。FIRE79 仍绑定 v62，未续接。

## 10 多于 2 个进程的工程计时（2026-11-08，供 B8 裁决）

用户要求在 TREND61 上测 3–4 个账户进程。研究仍是 2 个进程、4 GiB 预算。工程入口 `run --processes N --budget-gib X` 只在计时进程中覆盖这两个值（6a1fcdc24），每次运行记录 compute 与 evaluate 实际计划出的进程数。

**4 GiB 预算本身就把进程数限制在 2。**
- compute：父进程 1.57 GiB，每个 worker 按父进程峰值估计为 1.65 GiB。
- evaluate：父进程 2.16 GiB，worker 实测 1.15 GiB。
- 两处在 4 GiB 内都只容得下 1 个 worker，所以只允许更多进程而不放宽预算，计划仍是 2。下表的 3、4 进程用 8 GiB 预算。

**实测（run4，run3 的冻结 provider，src 为 7d6f087dc）。** 每个试验按 P2、P3、P4、P4、P3、P2 交替；计时期间整机另有约一半的 CPU 负载。

| 设置 | 合计（compute / evaluate） | 相对 P2 | 计划进程数 | 峰值进程树 RSS |
| --- | --- | ---: | --- | ---: |
| P2：2 进程，4 GiB（研究现行） | 170.9 秒（110.7 / 60.2） | 1.000 | 2 / 2 | 1.71 GiB |
| P3：3 进程，8 GiB | 176.5 秒（114.6 / 62.0） | 1.033 | 3 / 3 | 2.29 GiB |
| P4：4 进程，8 GiB | 180.9 秒（118.9 / 62.0） | 1.059 | 4 / 4 | 3.76 GiB |

- 30 次运行的账户与评价全部与归档 exact。
- **为什么更慢**：每个账户的回放与审计从 2 进程时的 0.38 秒升到 3 进程 0.46 秒、4 进程 0.52 秒（同核争用）。每多一个 worker，就要多一次进程启动，并把它碰到的 3–4 个角色各准备一遍，每个约 1 秒，其中含须保留的 SHA 核验。引擎提速后，21 个账户的计算合计只有约 8 秒，已小于这部分固定成本。
- **结论**：对趋势，放宽 B8 没有收益，不建议放宽；研究保持 2 个进程、4 GiB。
- **证据**：run4 已归档并回读到 `D:\cleanup\trend-pilot-20261108-run4-readback`，回执 `\FNOS\backtesting_archive\quant_research\tests\trend-pilot-20261108-run4-archive.json`（SHA 7324eeed…）。

**1/10 的结论。** 趋势试验级机器时间约为改动之前原路径的 0.11，每个试验约 33 秒。剩余时间都是固定成本：
- 父进程准备 7 个角色约 8 秒；
- worker 启动与准备约 4–5 秒；
- 写入 NAS 约 5 秒；
- evaluate 约 12 秒（其中准备约 3.5 秒，重审计约 3.6 秒，固定评价与统计约 3 秒）。

其中核验是正确性保障，R-12 规定不能凭路径或修改时间跳过，B8 也给不出收益。在现有结构下，不放松任何核验就做不到 1/10。可能的结构性方向是让一个长生命周期的 worker 进程服务一轮的多个试验，摊薄启动与模块加载开销；但 8.10 曾因试验由 agent 在不同时间冻结而否决跨试验合批，所以这需要另行设计并由用户决定。

## 11 方案 A：多 cohort 批执行层，阶段 0–2（2026-11-08 用户批准）

**背景。** 趋势 lane 现行的 v93 带有期间覆盖策略：每轮的候选都要在 8 个 cohort 上比较，即连续窗口 2020-01-02 至截止日，以及 2020–2026 年的逐年空仓起账。在这项策略下，普通 trial 路径必须绑定 provider 池；FSTA 免于绑定，是因为它走自己的原生 campaign 批入口，而这个例外写死了 FSTA。用户选择：
- 首轮沿用 2026-09-30 截止日的期间计划；
- 采用方案 A，把 FSTA 批入口中与 lane 无关的部分抽成公共的多 cohort 批执行层，FSTA 与趋势作为它仅有的两个用户。

阶段 0–2 不改中央状态，不改全局金融身份，不 revise 任何 lane，只改 `quant_research_signals`、`quant_research_signal_runtime` 与测试。阶段 3（推广有限串行派发例外，五条 lane 重新准入）与阶段 4（趋势执行准入与 revise）须在阶段 0–2 的证据之后由用户另行确认。

**oracle（冻结）。**
- 期间目录 `trend-period-delivery/catalog.json`（SHA 2e3d9de0…）中第 61 轮的全部 5 个试验，每个试验的全部角色，在全部 8 个 cohort 上的保存目标、决策日与回执。按期间目标协议，原 prepare 对每个 cohort 独立调用，会话序号的相位从该 cohort 的边界开始，预热数据可用。
- 8 个 cohort 共用的已准入行情 `ae9212a1`（2018-01-02 至 2026-09-30，94 个资产），以及每个 cohort 自己的准入与会话日历。
- 每个 cohort 保存的 Base 账户（normal、cost、delay 三个情景，各 8 张表）。
- tools 桥接 `tools/trend_provider.py` 加 tools 引擎 `tools/trend_account.py`（89659f2e），只在隔离工程中作为账户 oracle 运行。

**验收（冻结，全部 exact，不加 epsilon）。**

| 阶段 | 判据 |
| --- | --- |
| 1 | 5 个试验 × 全部角色 × 8 个 cohort 的目标、决策日、回执、实施声明与保存的期间目标 exact |
| 1 | 每个 cohort 上，每个角色 × 3 个情景：新 provider（src 引擎）与 tools 桥接（tools 引擎）在同一 cohort 准入、同一目标上的 8 张账表 exact |
| 1 | 每个 cohort 的保存 Base 账户由新 provider 按 SHA 读取，src 引擎审计的结果与 tools 审计完全相同 |
| 1 | 单窗口的第 61 轮复现（第 6 节）不变：目标与账户仍然 exact |
| 2 | FSTA 不退步：FSTA 与批入口的现有测试全部通过；W8 负载（FSTA11-02 × 8 cohort，120 个账户）经重构后的代码路径与生产账表 exact；FSTA 冻结产物的 schema 不变 |
| 2 | 趋势在工程用的 SQLite 账本上走完整条批入口（冻结 → 运行 → 收集 → 复盘模板）；账户与阶段 1 的 oracle exact |

**防止过度抽象（冻结）。**
1. 只抽 FSTA 与趋势都实际调用、且行为相同的代码；只有一个 lane 用的逻辑留在该 lane 的模块中。
2. lane 钩子只开放读代码时看到的差异点：构造请求、源观测、账户指标、冻结与 Base、代表核验。新增钩子必须有一个具体 lane 真的需要。
3. 不做注册表、插件或动态加载；lane 的实现来自冻结 packet 中已写死的 provider 模块，显式导入。
4. 加闸门测试：公共模块中不得出现 lane 名字常量，也不得出现按 lane 分支的逻辑。
5. 一个函数要共享就得写 lane 分支时，就不共享。
6. 抽取导致 FSTA 任何一张账表或任何一个测试有差异，就撤回该次抽取。
7. 报告维护量净增行数，与"复制一份 FSTA 批入口"比较。

**预算与停止。** 工程计时总机器时间 ≤ 6 小时；进程树峰值 ≤ 4 GiB；研究仍用 2 个账户进程。任一项不 exact 即停止该路径，保留失败，只修受影响的代码，不换样本，不放宽判据。阶段 2 中凡涉及研究语义的映射，例如趋势哪个对照对应 campaign 的 control 方向、"至少 12 次独立形成干预"的门槛如何适用，先停下请用户决定，不自行设定。

## 12 方案 A 阶段 1：一个 provider 服务 8 个 cohort（2026-11-08 至 11-09）

**改动（只在 `quant_research_signal_runtime` 与测试）。**
- `trend_provider.freeze` 改为接收 `{cohort: {view, specs, base_accounts}}`：同一试验的全部角色在每个 cohort 上各冻结一份，packet schema 升为 `signal_trend_provider_v2`。冻结时要求各 cohort 角色相同、信号代码相同、窗口互不相同、资金与范围一致，Base 每个情景的 8 张表按 bytes 与 SHA 核对。
- 请求的窗口选出唯一一个冻结 cohort；不在 packet 中的窗口拒绝。每个 cohort 从自己的边界起算会话相位，读自己的准入、会话日历与保存的 Base。
- 研究用途的执行准入须覆盖每个 cohort 的准入 SHA（`source_gates`），不再只认一个。
- 测试新增两项：两个 cohort 各自从起点形成、账户与 tools 桥接 exact、Base 读各自的表；角色不同或窗口重复时拒绝。provider 测试 26/26 通过。

**oracle 的构造（工程 harness `tests/engineering/trend_pilot.py`）。**
- `freeze-period` 按期间目标生成器 `tools/research/all-lane-period-coverage-20261006/prepare_trend_period_targets.py` 的规则重建每个 cohort 原 prepare 收到的配置（归档引用换成本地物化字节、该 cohort 的准入、门中的账户代码引用），206 条已准备记录的 `config_identity` 全部与重建结果相同后才冻结；回执中的 `policy_config_sha256` 即此值，`source_gate_sha256` 为该 cohort 准入。
- `targets-period` 让新输出走生成器自己的保存变换（目标带 `formation_date` 列、回执以无索引 parquet、其余细节经 `json_value`），再与保存的字节比较。
- `accounts-period` 按 `PeriodTrend` 的方式构造 tools 桥接（cohort 准入、门中准入的 tools 引擎 89659f2e、ready 资产），在保存的期间目标上重放；新 provider 用 src 引擎重放自己的目标。Base 两边读同一组保存的表，分别用 src 与 tools 审计。

**结果（全部 exact，未加 epsilon）。** 批次 2026-11-08 22:54 至 11-09 00:37，共 103 分钟，代码 35481038c 加本节的未提交改动（三文件）。

| 试验 | 已准备角色×cohort | 记录的缺口 | Base cohort | 账户（8 表＋审计） | 单窗口复现 |
| --- | --- | --- | --- | --- | --- |
| CLOSE-VWAP | 40/40 | 8/8 同因拒绝 | 8/8 | 144/144 | 目标 exact，21/21，评价 exact |
| COLOSS-BUDGET-REPAIR1 | 40/40 | 8/8 | 8/8 | 144/144 | 目标 exact，21/21，评价 exact |
| GAP-RISK | 40/40 | 8/8 | 8/8 | 144/144 | 目标 exact，21/21，评价 exact |
| LIQUIDITY-RECOVERY | 46/46 | 10/10 | 8/8 | 162/162 | 目标 exact，24/24，评价 exact |
| PATH-JACKKNIFE | 40/40 | 8/8 | 8/8 | 144/144 | 目标 exact，21/21，评价 exact |
| 合计 | 206/206 | 42/42 | 40/40 | 738/738 | 108/108 |

- 已准备记录逐项 exact：目标、回执、决策日、决策模式、实施声明以及完整细节（126 条有实施声明，80 条原本没有，新路径同样没有）。
- 账户 738 个＝206×3 个情景＋每个试验 8 个 cohort×3 个 Base 情景；Base 的 src 审计全部 passed，且与 tools 审计逐项相同。
- 单窗口复现在新 schema 的 provider 上重做，计算 22–29 秒、评价 12–17 秒，峰值 1.55–1.78 GB。期间命令本身没有测进程树峰值。

**偏差与记录（不掩盖）。**
- 缺口的拒绝：42 条缺口全部被拒绝，原因文字与保存的相同（38 条 full return history unavailable，4 条 correlation window unavailable）；但新内核抛 `SignalError(原因)`，原 prepare 抛 `EvidenceError("continuity: 原因; {}")`，异常类不同，逐条记为 `same_exception_class: false`。阶段 2 的批入口若按异常类区分缺口，须按原因处理，不得把它当成新失败。
- formation trace 不在期间 oracle 内：生成器曾把 trace 写在目标旁边，但目录记录不引用它、`PeriodTrend` 从不读取、本地目录已清理、中央也未按路径登记，无法取回。冻结判据第 1 条不含 trace；trace 的相等仍由单窗口复现对照在线原 provider 覆盖（本次同样 exact）。
- 第一次 CLOSE-VWAP 的 `targets-period` 按本地目录找 trace，凡有 trace 的角色都报"一侧存在"，异常类也按严格相等判；该结果保留为 `targets-attempt1.json`，没有覆盖。
- Git Bash 把第一次冻结的 NAS 输出路径转成了本地 `D:\FNOS\…`；该目录（未被任何运行使用）已移到 `D:\cleanup\trend-pilot-20261108-period1-misplaced-freeze` 并留映射，`D:\FNOS` 原有的他人内容未动。之后所有运行改用 PowerShell。
- 测试：信号与趋势测试 231 通过；2 个失败（`test_trend_funded_packages`）与 3 个收集错误（缺 `backtesting` 模块）都在不导入本次改动的 tools 模块中，属既有问题。

**证据。** 工程根 `\\FNOS\backtesting_archive\quant_research\tests\trend-pilot-20261108\period1`（每个试验的 packet、`targets.json`、`accounts.json`，单窗口复现，批次脚本与日志）已用 `closeout archive-readback` 归档：1,221 个文件、94.6 MB，逐个核对 bytes 与 SHA，回读到 `D:\cleanup\trend-pilot-20261108-period1-readback`。回执 `\\FNOS\backtesting_archive\quant_research\tests\trend-pilot-20261108-period1-archive.json`（SHA be9e786a…）。工程机器时间累计约 1.8 小时，在 6 小时预算内。

**阶段 2 须用户决定的研究语义（只看目标差异，未看收益）。** campaign 的 `control` 方向承担主配对比较、成本与延迟比较、块推断、逐年窗口以及"至少 12 次独立形成干预"的门槛（候选与 control 目标不同的形成日个数）；`reverse` 方向只给反向比较。FSTA 把真 Base 放在 `control`。趋势的事实：
- 候选在每个整年 cohort 上形成 13 次，2026 年只有 9 次，因此在 `cash_start_2026` 上无论选哪个对照都过不了 12 次门槛。
- 候选对 `direct_parent`（经济上最接近的对照）的干预：PATH-JACKKNIFE 每年 1–3 次，COLOSS-BUDGET-REPAIR1 每年 7–9 次；对其余对照在整年 cohort 上多为 12–13 次，个别为 10–11 次。
- `continuous` 与 `cash_start_2020` 上全部 TREND61 候选都是记录的缺口，没有候选账户。
- 真 Base 是有状态的原生账户，没有目标表，按现行公式算不出对它的干预。
- 现行 v93 期间路线（`PeriodTrend`）按列表位置填槽：第一个对照放 `control`，第二个放 `reverse`，并声明不主张经济含义；对 CLOSE-VWAP 即 `control`＝cash、`reverse`＝no_trend。
明细见工程根下 `interventions-targets-only.json`。

## 13 阶段 1 批次的耗时构成与提速调研（2026-11-09）

**批次 5,918 秒的去向**（由各试验 `targets.json`/`accounts.json` 的计时，以及对 CLOSE-VWAP 一个年度 cohort 和连续窗口的分项计时与 cProfile 得出；证据在工程根 `dev/period-profile1`）。

| 部分 | 约秒 | 占比 | 说明 |
| --- | --- | --- | --- |
| tools oracle（桥接重放＋tools 审计 Base） | 4,400 | 74% | 老引擎每个账户年度 3.8 秒、连续窗口 15 秒，逐日 pandas 行查找 |
| 新路径账户对照（准备、src 重放、Base） | 820 | 14% | src 重放每个账户 0.16–0.47 秒；准备以 NAS 上的引用核验为主 |
| 目标对照 | 485 | 8% | 每个角色×cohort 又完整准备一遍 |
| 单窗口复现 | 196 | 3% | 5 个试验各约 40 秒 |

- 准备的固定成本：候选一次 1.4 秒，其中 74 个引用的核验占 0.88 秒，主要是 SMB 上的 stat 与 realpath 往返，不是哈希字节；Base 一次 2.8 秒，其中 2.5 秒在核验 8 个 cohort 全部 194 张 Base 表，而一个 cohort 只用 24 张。
- 重复：5 个试验 31 个角色只有 23 个不同 provider，206 个已准备角色×cohort 中只有 142 个不同；同一组 Base 被算了 5 遍。

**这类工程验证能到约 1/10（估算，未实测）。**
- tools oracle 只需跑一次，阶段 1 已跑完并全部 exact。以后的回归（阶段 2 的趋势验收、重新准入）可以对照本次已验证代码（9df1c2b72）再生成并按 SHA 保存的新路径账表：同一代码同一输入的输出可复现（此前多次重跑均逐表 exact），因此与 tools 的相等可传递。去掉约 4,400 秒。
- 目标与账户在同一遍里比较，每个角色×cohort 只准备一次；相同 provider 与 Base 只算一次。新路径部分约 ×0.7。
- 依赖按 cohort 限定（Base 194 张 → 24 张，输入 36 个 → 约 10 个），属 `quant_research_signal_runtime` 内的冻结设计，不碰全局身份。
- 合计约 600–800 秒，为本次的 0.10–0.14；两进程（已测单进程峰值 1.1–1.8 GB，估计在 4 GiB 内）墙钟约 0.06–0.08。

**研究时的真实成本另是一回事，且到不了 1/10。** 研究不跑 tools oracle。实测普通试验路径在一个年度 cohort（242 个会话）上 41.3 秒（compute 24.0、evaluate 17.2，峰值 1.09 GB），与 6 年代表窗口的约 39 秒几乎相同：父进程准备 7 个角色 12.3 秒、账户并行 4.1 秒、写 NAS 与回读 5.1 秒、重审计 2.3 秒、evaluate 17.2 秒，几乎全是固定成本。按 v93 每个试验跑 8 个 cohort，若每个 cohort 当作一次普通试验，约 5.5 分钟每试验、一轮 5 个试验约 27 分钟，是单窗口的 8 倍。
- 可做的结构性手段（估算）：依赖按 cohort 限定并减少核验中重复的 stat 与 realpath（仍逐字节哈希；后者改动 `adapters`，动全局身份，须重新准入）；一个试验的 8 个 cohort 在同一进程与同一组 worker 内跑完，摊薄启动与模块加载；跳过已记录缺口的 cohort。预计每个 cohort 约 20–25 秒，每试验约为现在的一半。
- 写 NAS 与回读、evaluate 的固定统计、逐次准备的 SHA 核验（R-12）是正确性保障，不能去掉，所以 8 个 cohort 合计到不了单窗口一次的 1/10。
- 连续窗口与 2020 年在 TREND61 上候选是缺口，普通路径直接报错（本次探针同样如此），批入口必须把它们登记为缺口而不是失败。

**金标准账户与单遍对照（用户 2026-11-09 决定把提速并入阶段 2；实测）。**
- `golden-period` 用阶段 1 的代码与冻结 packet（src 未改，HEAD 37d63ecd9），把每个不同的 provider×cohort×情景只算一次：142 组、426 个账户，8 张表与审计经 RunStore 按 SHA 保存；Base 仍用目录保存的表，另存每个 cohort 的 src 审计。用时 480 秒，一次性。清单 `golden1/golden.json`（SHA 82d5bf88…）。
- `check-period` 每个角色×cohort 只准备一次：目标对照保存的期间目标（缺口须同因拒绝），账户逐表并连同审计对照金标准，Base 核冻结表 SHA 等于目录、src 审计等于金标准；全程不跑 tools 老引擎。5 个试验全部 exact：206/206 目标、42/42 缺口、40/40 Base、738/738 账户。
- 用时：5 个试验共 899 秒，为阶段 1 目标加账户对照 5,722 秒的 0.157；连同单窗口复现为 0.185。没有到 1/10。剩下的主要是每次准备经 NAS 核验全部 cohort 的引用（每个试验约 56 次准备，占约 65%），其次是读取金标准账表与重放。
- 金标准的审计以 JSON 形式比较（`json_value` 规范化），比阶段 1 的字典直接相等略弱：NaN 与 None 在 JSON 中不可区分。账表比较不变，仍逐表 exact。
- 证据：工程根 `golden1`、`check1`、`dev/period-profile1`、`dev/cohort-probe1` 已用 `closeout archive-readback` 归档，4,047 个文件、49.8 MB，回读到 `D:\cleanup\trend-pilot-20261108-golden1-readback`，回执 `\\FNOS\backtesting_archive\quant_research\tests\trend-pilot-20261108-golden1-archive.json`（SHA 42966ff0…）。

**阶段 2 并入的内容（只在 `quant_research_signals`、`quant_research_signal_runtime` 与测试内，不动全局身份）。**
1. 趋势的验收改为对照金标准账户的单遍对照：金标准由阶段 1 已证明与 tools 相等的代码生成，相等可传递，不是放宽判据。只有在需要重新建立 oracle 时才再跑 tools。
2. 依赖按 cohort 限定：一次准备只核验该 cohort 用到的引用（Base 194 张 → 24 张，输入约 36 个 → 约 10 个），仍逐字节核验。预计单遍对照降到约 0.13，研究时每个 cohort 的准备也同样受益；改后须用单遍对照证明与金标准 exact。
3. 批入口在同一进程内依次跑一个试验的全部 cohort；记录的缺口登记为缺口，不当作失败。
4. 不在阶段 2 内（会动全局身份，须另行授权并重新准入）：减少核验中重复的 stat 与 realpath（`adapters`），以及需要改 `runner` 才能做的跨 cohort 复用 worker。

## 14 方案 A 阶段 2：按 cohort 限定依赖；执行层方向调整（2026-11-09 至 11-10）

**方向。** 用户 2026-11-09 选定：五条 lane 共用一份执行骨架，评价（角色、比较、证据门槛、资格）由各 lane 合同声明，现行 campaign 行为作为默认规格逐字节复现。这取代 §11 "只给 FSTA 与趋势"的范围。设计与待决的趋势语义见[执行骨架与评价规格](execution-skeleton-evaluation-spec-20261109.md)。

§13 阶段 2 的四项相应调整：
- 第 1、2 项在本节完成；
- 第 3 项（批入口在同一进程跑完一个试验的全部 cohort）并入骨架；
- 第 4 项不变。

后两项都改变全局身份，不在阶段 2 内。

**实现（998f538c1，只改 `quant_research_signal_runtime` 与测试）。**
- `trend_provider.freeze` 改为返回 `{cohort: {role: provider}}`。每个 provider 在配置里写明 cohort。
- 依赖只含：代码、packet、执行准入、该 cohort 的输入与来源证据；Base 另含该 cohort 的保存表。
- `load` 只核验该 cohort 的来源证据；请求窗口必须等于所写 cohort 的窗口。研究用途还要求 mandate 的 Base 与请求属于同一 cohort。
- packet schema 不变。
- 每次准备核验的依赖：候选从 36 个降到 22 个，Base 从 194 个降到 43–46 个。逐字节核验不变（R-12）。
- 测试 27/27，新增一项：每个 cohort 的依赖只含本 cohort 读取的引用；另一 cohort 的准入被改，只拦下它自己。
- 工程脚手架改读按 cohort 的 provider。`golden-period` 只能在阶段 1 的代码上运行，因为它读的旧 packet 早于本改动。

**验收（新代码，HEAD 998f538c1，工作树干净）。**
- 5 个试验用新代码重新冻结，各约 30 秒，输出在 `period2`。
- 再对金标准账户做单遍对照，输出在 `check2`，全程不跑 tools 老引擎。
- 结果全部 exact：206/206 目标，42/42 缺口同因拒绝，40/40 Base，738/738 账户（8 张表连同审计）。
- 用时：
  - 对照 696 秒（各试验 129–160 秒）；
  - 改前同一对照为 899 秒（165–204 秒），降了 23%；
  - 为阶段 1 目标加账户对照 5,722 秒的 0.122，与 §13 预计的约 0.13 相符。
- 剩下的时间主要是读取金标准账表、重放，以及每次准备核验 22–46 个 NAS 引用的 stat 与 realpath 往返。最后这部分须改 `adapters`，会动全局身份，属骨架那一批。
- 证据：工程根 `period2`（含批次脚本与日志）和 `check2` 已用 `closeout archive-readback` 归档。共 102 个文件、8.5 MB，逐个核对 bytes 与 SHA，回读到 `D:\cleanup\trend-pilot-20261108-period2-readback`。回执为 `\FNOS\backtesting_archive\quant_research\tests\trend-pilot-20261108-period2-archive.json`（SHA 1a67f883…）。

**待用户决定与授权。**
- 趋势评价规格：评价函数、角色集合，以及真 Base 用 Source85 路由链还是保存的原生表。
- 证据门槛规则：计数对象、实质差异、合并层级、阈值。
- 骨架实施：会动全局身份，须另行授权，并与 SMB 往返减少、跨 cohort 复用 worker 一起做一次重新准入。

**后续（2026-11-10 至 11-11）。** 用户已授权骨架实施。第 3a 步与第 3b 步已完成，记录见[执行骨架与评价规格](execution-skeleton-evaluation-spec-20261109.md) §7。趋势试验现在能作为 campaign，经与 lane 无关的批入口跑全部 cohort：每个角色由自己的冻结 provider 准备一次，评价为 `benchmark_trial_v1`。工程夹具上：
- 8 个 cohort 的账本对照本节的金标准账户 exact；
- 每个 cohort 与普通试验路径 exact；
- 耗时为普通路径的 0.63–0.70。

上面三项研究语义仍待用户决定。趋势的研究批入口（带任务与账本）属第 4 步。

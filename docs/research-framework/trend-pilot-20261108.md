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

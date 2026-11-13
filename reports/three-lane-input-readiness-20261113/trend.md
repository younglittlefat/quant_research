# 趋势下一轮真实输入准备（2026-11-13）

## 判定

**来源已可读并冻结一段新增日线；新截止的纯 prepare、`execution.prepare`、Source85 真实 Base 账户/catalog、正式采用均未完成。** 现行中央 `trend_following` 为 v96（本次只读 `MySQLResearchLedger.status()`），compact handoff 于 2026-11-13T10:22:10Z 返回下一轮 62、无 pending/lease，部署标的 `Source85_complete_fallback_plus_original_T42_12_2021`，mandate SHA `7fe474a3fa212b9f8cb9d5dd3d153afea969e2bc621ecfd267cf7c970bee78ff`。本次没有创建 task、continue、revise、候选、账户或中央写入。旧 Source85 catalog 不改；旧到 2026-09-30 的工程 exact 与 TREND61 缺格仍各按原状态保存。可复用输入总索引为 NAS `input-index-v4.json`，SHA `09bdddb573a24e8b5554950f15cc4173191d758b35ed7563c3787be6e078b95d`，前版索引保留。

## 最新截止与冻结来源

截至上海时间 2026-11-13 收盘后，Tushare `trade_cal(exchange=SSE)` 把 2026-11-13 标为开市，`fund_daily(trade_date=20261113)` 实际返回 2,183 行，原 Base 准入池 94/94 资产有当日报价。上交所 [2026 年休市安排](https://www.sse.com.cn/disclosure/dealinstruc/closed/c/c_20251222_10802510.shtml)未列该日休市，其[交易规则](https://www.sse.com.cn/lawandrules/sselawsrules2025/trade/universal/c/c_20260424_10816492.shtml)列常规竞价到 15:00。因此 11 月 13 日是本次应检查的最新已收盘交易日；这不是交易所对全部 94 只 ETF 行情完整性的认证。

NAS 原件根：`\\FNOS\backtesting_archive\quant_research\tests\three-lane-input-readiness-20261113\trend`。`trade-cal-sse-20261001-20261113.json` SHA `6c46fec6044a4836dc9cdc1d03db4721e428e6e0028d2372425c32e4f56ee812` 给出 10 月 8 日至 11 月 13 日 27 个开市日；`fund-daily-tail-index.json` SHA `78861c32f9122dac9a708e7d3bc33877781efc5d51edff8de5ca8d8f2e553ab8` 索引 27 个逐日原始页，共 58,705 行、4,972,056 bytes，逐日准入池 94/94 有行。`supplemental-tail-index.json` SHA `525acc40591abfba8d588fe078021ea98d938349c985ede38e56d92852881683` 索引 `fund_adj`、`etf_limit`、`fund_div(ann_date)` 各 27 页；前两项逐日 94/94，基金池公告日查询零命中。`fund-div-event-date-index.json` SHA `07da1ab9c144ae968200399785c24104e97389db3d6472f79756c77f9fe05a30` 索引 `fund_div(ex_date/pay_date)` 各 27 页，基金池零命中。池内 94 只复权因子相对 9 月 30 日逐日没有变化。

上述原始页尚未按旧市场规则归一化或完成 PIT/事件核验。初次 `fund_div` 公告日扫描仅覆盖开市日；另以 NAS `fund-div-closed-ann-index.json` SHA `7741a44ba506816f47bda9d2a21b9bb5c620e2a233cae9f03c340e55ac08a805` 冻结 17 个休市日的公告日响应，池内零命中。除息/派息日扫描覆盖本账户结算日，但不能证明所有份额调整。上海交易所基金公告的“分红/拆分/折算”标题检索（9 月 30 日至 11 月 13 日）原始响应在 NAS `sse-fund-notices/`，池内代码零命中；未覆盖深交所公告、不同标题及公告正文，不能据此宣称零企业行为。Tushare [基金分红接口](https://tushare.pro/document/2?doc_id=120)列公告日、除息日、派息日为不同查询键。为了完整事件准入，应对实际池另查深市/沪市公告、判别拆分/分红/停复牌，再冻结原件与修订口径。

本次可追溯外部请求：最初 2 次样本查询未冻结；正式冻结的 Tushare 180 次（1 次日历、27 次 `fund_daily`、27 次 `fund_adj`、27 次 `etf_limit`、98 次 `fund_div` 三日期键及补充的休市公告日），上海交易所公告标题查询 3 次；累计 185 次。唯一原始响应共 9,322,295 bytes（11 月 13 日重用副本只计一次）。请求与整体任务耗时、进程峰值 RSS 未同步计量，保持未知；本次没有金融账户或并发 worker，不能从 8 GiB 授权推断实际内存达标。

本机 `D:/git/backtesting` 的设置/策略注册表经只读解析仍给出 `trend_current_default_family_mix` / `family_mix_daily_signal`、`current_default_family_mix` preset；本机 `latest_ready.json` 实际 `trade_date=20261112`，SHA `5464dac374903f24953e0da1dfd3eb83184da3182c96b923430c33b14d5c31dc`。NAS `production-identity.json` SHA `938a41790245c04fb18fe48b36219f646ec0df3f017786f7977e6e8c7d464bed` 保存解析字段、代码/ready/持仓快照引用与 SHA，不保存持仓内容。这仅是本地配置与 ready 文件的读取，不证明实际生产进程已到 11 月 13 日。旧冻结 `frozen_inputs.zip` SHA `aa333abbfb91b21867fb5b5d227c929be058a19f112122b02a8fe623df40a48e` 中 `inputs/effective_config.original.json` SHA `07c06ef5dba6c001510442aa43247c12469347358ada22ddb0ec6f01a21daeaf`；完整代码/资金/池引用见总索引，不把 9 月冻结配置冒称 11 月在线配置。

## cohort、账户和预热

中央 v96 `period_coverage_policy` 指定 `2020-01-01` 起、`latest_completed_session` 止的 `continuous` 与 `annual_cash_start`，分析包含逐日历年、滚动 12/36 个月及预先固定阶段；缺格状态为 `incomplete`。当前旧 catalog 的八格如下，日期为实际旧窗口，2026/continuous 新窗必须延至当前最终已核截止，不能替换旧引用：

| 格 | 旧窗口 | 本次所需截止 |
| --- | --- | --- |
| `cash_start_2020` | 2020-01-02—12-31 | 不变，重新核旧原件 |
| `cash_start_2021` | 2021-01-04—12-31 | 不变 |
| `cash_start_2022` | 2022-01-04—12-30 | 不变 |
| `cash_start_2023` | 2023-01-03—12-29 | 不变 |
| `cash_start_2024` | 2024-01-02—12-31 | 不变 |
| `cash_start_2025` | 2025-01-02—12-31 | 不变 |
| `cash_start_2026` | 2026-01-05—09-30 | 待核 2026-11-13 |
| `continuous` | 2020-01-02—2026-09-30 | 待核 2026-11-13 |

每格从 CNY 100,000 空仓独立起账，`normal`、双倍滑点 `cost`、额外延一交易日 `delay` 三路径的 Base 账户均须真实对应。旧 catalog 每格保存八张表/路径，共 24 个 Base 账户引用；新的 2026 和 continuous 账户不能仅续接旧 NAV，因为每日部署目标依余额/持仓状态变化。候选和控制亦须同格、同本金、同来源。原 Base 形成日 T 收盘、T+1 开盘成交、原始收盘估值；100 股整手、3bp 最低 5 元佣金、普通 5bp/压力 10bp 滑点及保守日线成交门保持。连续账户逐年与滚动分析直接从连续账本计算，不拼接独立年度 NAV。

NAS `cohort-requirements.json` SHA `a399eb198adf7701b6cdf07882d0a13e9c47a22a75634d6a78f74e5290175323` 按中央 v96 period policy、旧 catalog、最新待准入截止列出八格、三路径、预热和旧 17 窗口；它只是输入要求索引，不是已冻结可执行 period plan。

原历史资金合同还有 17 个独立起账诊断窗口：`full_supported` 2020-08-14—2025-12-01；`wf_01` 2021-01-04—2021-12-31、`wf_02` 2022-01-04—2023-01-04、`wf_03` 2023-01-05—2024-01-05、`wf_04` 2024-01-08—2025-01-03；`nonoverlap_01..10` 依次为 2020-08-14—2021-02-26、2021-03-01—2021-09-02、2021-09-03—2022-03-21、2022-03-22—2022-09-27、2022-09-28—2023-04-11、2023-04-12—2023-10-23、2023-10-24—2024-05-06、2024-05-07—2024-11-12、2024-11-13—2025-05-26、2025-05-27—2025-12-01；`recent_bridge` 2025-12-02—2026-09-08；`v1_recent` 2026-04-10—2026-09-08。精确原件为 `reports/trend-capital-v1/cohort-metrics.csv`。这些是原有重叠历史诊断，不自动扩写成新年度主评价账户；在下一轮正式 period plan 中依生效合同逐项声明其适用性，旧结果不作新确认。

生产原信号按形成日读取前 500 **日历日**资料；旧 Source85 执行 quotes 自 2018-01-02 起，包含 2020 起账及 2026 新尾段的既有预热历史。新截止准备须保留原预热来源/版本，按每个回看、事件、报价与首次可交易日独立核验。截窗后才滚动 500 日或给每个 cohort 继承旧账户状态均改变金融含义。2020/continuous 候选缺口不能因为已有 Base 预热而消失。

## 真实 Base 生成缺口和解除条件

现行 `src/quant_research_signal_runtime/trend_base.py::resolve` 只选择 Source85 旧路由与已准入 catalog；`trend_provider.SignalTrend.replay(mode=native)` 只读已保存的 Base 八表、复审 `trend_account.audit`，不会生成新日期账本。`src/quant_research/markets/trend_account.py::replay` 可以计算账户，但需要账户依赖的真实每日决策回调；`src` 内没有 `family_mix_daily_signal` 的现行部署算法。旧 Base oracle 每日把真实现金/持仓交给冻结生产 `run_daily_signal`，入口为外部 archive `etf_trend_following_v2/src/signal_pipeline/entry.py` → `production/family_mix.py::run_family_mix_daily_signal`，并依赖扫描、评分、聚类、仓位、风险、配置、数据与订单策略。其源 archive `src` 有 43 个 Python 模块约 488 KB；将旧 tools/外部金融脚本直接包装成正式 provider 不符合新入口边界。本轮没有移植或执行它，也没有生成 24 个新 Base 账户。

解除顺序：冻结实际部署配置、生产代码依赖闭包及新原始来源修订；仅把所需纯决策规则接入 `quant_research_signals`、将数据/账户状态桥接留在 `quant_research_signal_runtime`，保持旧 Source85 路由与 catalog 可辨识；旧代表按目标、订单、八表和独立审计 exact，再对新 2026/continuous 做真实空仓 Base 三路径及全八格必要绑定；随后各角色纯 prepare、公开 `continuity.execution.prepare`、代表七步交付、来源与执行准入、正式冻结/采用逐层核。没有上述实证时，状态保持“来源有限可读，最新周期不可执行”。

# 四线 Rust、NAS 回读与整轮诊断的实测墙钟

2026-12-08，Windows 工程工作站，基线提交 `99dfed09cfa67ab48e4e105384601991b103bec7`。339 项实盘名单比较的平均墙钟从 144.19 秒降至 128.41 秒。每次读取均保留完整证据核验。各行计时有重叠，不能相加。

## ABBA 配对计时

单位为秒。顺序固定为旧、新、新、旧。每组有两个观测值，均值与中位数相同。机器和 SMB 的系统缓存自然保留，各次名单与 NAS 实验使用新进程。打包对象实验每次从独立的空本地缓存开始。

| 计时边界 | A1 | B1 | B2 | A2 | A 均值／中位数 | B 均值／中位数 | 加速 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rust 回放与独立审核 | 3.312040 | 1.225861 | 1.118261 | 2.428527 | 2.870284 | 1.172061 | 2.449× |
| Rust 完整 worker-once | 5.974048 | 3.344903 | 3.317113 | 4.761485 | 5.367767 | 3.331008 | 1.611× |
| NAS 打包对象定位 | 0.847322 | 0.160004 | 0.139963 | 0.621259 | 0.734290 | 0.149983 | 4.896× |
| NAS 账表回读 | 0.827084 | 0.128824 | 0.110133 | 0.758682 | 0.792883 | 0.119478 | 6.636× |
| 139 候选 C3 | 1.449354 | 0.151972 | 0.146979 | 2.052675 | 1.751014 | 0.149476 | 11.714× |
| 139 候选全套 C1–C10 | 2.175510 | 0.788580 | 0.794341 | 2.199085 | 2.187297 | 0.791460 | 2.764× |
| 实盘名单全流程 | 153.004973 | 133.155380 | 123.663008 | 135.383674 | 144.194324 | 128.409194 | 1.123× |

## Rust 账户与发布

- 实际旧、新 release EXE 经独立工程队列执行同一冻结订单定义 `65d8b3227942b2326dfcbe3bda97b7fc53f3829b3876b94a1fa47fa98d9240bf`。24 个不同的 ETF 账户各重放 1,500 个交易日，再独立核账。作业事件分别给出回放和审核耗时。完整 worker 墙钟还计入进程启动、队列操作和归档。
- 四次均从工程 CAS 读回 120 张 Parquet，按角色与表名排列的 SHA 清单摘要为 `2e684fd3f8add922ac7e9498175929152ca4ff98da68c0dea747704c3b8666ca`。从每日权益表重算的全部账户指标摘要为 `159e516e1c0fc8d26f2f539ab2cba49defe7b3c0832d48f79dfe9fe68cf481b3`。新版回执另外标明该外部订单夹具的形成未认证，资格元数据有相应差异。
- 以每个物理账户目录的创建时刻至最后一张 Parquet 写完的时刻计算实测并行账户数。进程采样记录峰值工作集和主机可用物理内存。四次工作进程优先级实测均为 `BELOW_NORMAL_PRIORITY_CLASS`，研究计算 worker 上限为 4。按 ABBA 次序，Windows 对整个工作进程采样到的线程总数峰值为 9、9、9、11，其中包含运行时和 I/O 线程。

| 次序 | 同时回放账户峰值 | 峰值工作集（MiB） | 最低可用内存（GiB） | 全机平均 CPU 忙碌 | 工程运行 ID |
|---|---:|---:|---:|---:|---|
| A1 | 1 | 57.62 | 13.51 | 43.19% | `4d03697573f345cd8ba96a00318963d0` |
| B1 | 4 | 80.25 | 13.30 | 31.32% | `38146694681d43bc9895dbf15dbf263c` |
| B2 | 4 | 81.35 | 13.22 | 35.00% | `995be05a4fe64b61a9cf0792021c0ed9` |
| A2 | 1 | 57.97 | 13.12 | 32.97% | `8c3037420cea407fbaeac8d2ae1e7777` |

活动目录为 `%LOCALAPPDATA%/QuantResearch/BacktestEngineering/releases/four-lane-rust-6495ca816efc`，构建 SHA-256 为 `6495ca816efc389d5e018551fe4490db39f6128dd1c5fcfdc7ceb09456eb3ad9`。切换后 serve、worker 均在运行，默认 HTTP 入口对未认证请求返回 401。新目录的 plans 与 order-admissions 用于新构建登记。旧版绑定的计划和准入文件保留在原安装。通过默认客户端的 `verify --tables` 对旧构建运行 `6eb9cc9ff089443db280562cf478ad62` 验回 6 个账户、48 张表，归档摘要为 `567381d3f0a0b7fb7ab96f8f893146f498a7b7540a924c00abeed7618549c285`。回执以工程作业和清单核验，全程沿用无签名密钥的 Rust 安装合同。

## NAS 与名单

- 真实 NAS SQLite 索引中按摘要选 32 个打包对象，每个定位 8 次。每次读取 32 个 tar 成员。索引连接由 32 次降为 1 次，热本地文件的重复哈希读取由 224 次降为 0 次。逐件验回后的摘要清单为 `06d2127fb6dfc32af07d3bed61b322c0145138e07bf2861e2f181730754d203c`。
- 对红利 DSV03、510880 基准及趋势连续账户的 8 张实际冻结 NAV 表重复读取 35 轮。读文件次数由 280 降为 8，使用最多 4 个预取线程。280 条日收益数组的字节摘要清单在四次中均为 `b52ba8d2b2910040ac3d43f85bc5f8fd122cfb116e38626077f87d5395438b38`。读数指应用打开并读取源文件的次数，无法从应用读数推算 SMB 缓存命中率。
- 真实 `ops.live_shortlist.build()` 从导入至返回完整名单计时，读取同一中央修订 `bcecf281d3adaa14f0a44f5bc1976e715e77d3ffefaab783468ef6ffb3679888`，保留源核验、压力比较、勘误和点名逻辑。两边均使用同一 NAS 迁移映射与最多 4 个 Python I/O worker。四份名单均为 339 项比较、0 个错误。只移除动态生成时间 `as_of` 后，完整 JSON 的 SHA-256 均为 `778cd98d0d56789a3a960463daf827d385cf5a399cec0aa0f272b7e968fc59e9`。另外实跑 `ops/live_shortlist.py --out`，含进程及写盘共 133.109 秒，名单摘要相同。
- 初测暴露 AER245-05 的旧共享目录路径。迁移后原件的 SHA-256 为 `5b2c85536d19976398f0b51c6870d21cc277a16313f70564d2dad564e88bc14e`。读取器按原摘要核验迁移后的原件，冻结引用和中央研究记录保留原值。

初次激活前的门禁发现名单测试替身未接受新增的读取选项，修复后才切换服务。另一次 CLI 检查在查询中央交付时遇到 MySQL 连接中断，耗时 137.142 秒，重试验回完整名单。上述失败保留于工程证据，未纳入配对样本。

## 整轮诊断与自动探测

139 个候选、1,500 个交易日、1,000 次抽样、20 日循环区块，C3 使用同一随机流，浮点乘法按单候选顺序执行。四次完整结果的 SHA-256 均为 `8af07ed317a4dd63ebd4096e4ab527a38f73e6470f1e5fcb3e3384156f72e9ab`，bootstrap SE 最大绝对差为 0。

全套 C1–C10 另用相同的 139 候选规模、真实执行的十项诊断及 1,500 行逐日财富账进行 ABBA。A 为逐行财富核验的整轮入口，B 对数值型账表复用列式校验，并保留逐日及合计的精确求和。整轮输出含逐事件剔除、C5 联合检验、体检标记和点名决定，四次摘要均为 `d22ce8792faf2f44b7fe4f62a19492d388f94345470e0878bf46c2fe3ceacf7f`。常规 5 候选轮耗时 0.115 秒。计时使用已准备的同历收益和证据，不含 NAS 下载或调用 Rust 补跑账户。

[共同研究流程](../../.agents/skills/continuous-lane-research/SKILL.md)和[趋势流程](../../.agents/skills/trend-following-research/SKILL.md)现要求每轮冻结 A7，执行 A1–A7，并在晋级前对实际形成机制做 U4 资产池、U6 改名和 U7 日期平移探测。新股票和红利研究显式冻结 PreOpenV2。趋势声明与发布共用严格早于冻结时刻的历史结果，重试复用原快照。各 lane 的复盘可调用 [run_round_lookahead_diagnostics](../../src/quant_research/core/lookahead_diagnostics.py)，列出 2020 全段 C1–C10、形成认证、硬前视、未舍入领先幅度、回撤及两项压力。缺少证据保留未核验状态。机制探测由执行研究流程的 agent 提供对应冻结输入和形成函数。

## 工程证据

原始配对读数、名单、运行脚本、输入、源码差异、历史回执与激活日志已经独立工程 CAS 登记并按 SHA 回读。工程前缀为 `qr_bt_eng_rust_fnd_f1_b1_`，对象大小为 336,405 字节，摘要为 `b4b71053dce8c82f7f0639f69aa43bbb4951e0da7156932fb9d5d436a6bcbc00`，归档根为 `\\FNOS\quant\backtesting_archive\quant_research\tests\foundation-f1\B1`。本轮属于工程验收。公共回归覆盖缓存隔离、索引和哈希复用、C3 逐项一致、财富账反例、趋势冻结重试和点名结果。[性能回归](../../tests/test_performance_anti_patterns.py) · [整轮诊断回归](../../tests/test_wave3_diagnostics_and_precommitment.py)

## 变更文件

| 范围 | 文件 |
|---|---|
| 研究流程 | [共同 skill](../../.agents/skills/continuous-lane-research/SKILL.md)、[趋势 skill](../../.agents/skills/trend-following-research/SKILL.md) |
| 冻结和发布 | [趋势声明](../../ops/backtest_service/declare_trend_study.py)、[趋势发布](../../ops/backtest_service/publish_trend_round.py)、[红利发布](../../ops/backtest_service/publish_dividend_search.py) |
| 归档与读取 | [CAS 包](../../src/quant_research/adapters/cas_pack.py)、[中央存储](../../src/quant_research/adapters/central.py)、[新增冻结读取器](../../src/quant_research/adapters/readback.py)、[模块清单](../../src/quant_research/continuity/financial_core_scope.json)、[观测数据](../../src/quant_research_observatory/data.py) |
| 名单与诊断 | [实盘名单](../../ops/live_shortlist.py)、[统计诊断](../../src/quant_research/core/lookahead_diagnostics.py)、[财富恒等式](../../src/quant_research/core/wealth.py) |
| 测试 | [读取器](../../tests/test_observatory_data.py)、[性能](../../tests/test_performance_anti_patterns.py)、[趋势发布](../../tests/test_publish_trend_round.py)、[名单](../../tests/test_wave1_anti_lookahead.py)、[全窗诊断](../../tests/test_wave3_diagnostics_and_precommitment.py) |
| 报告 | 本报告、[前轮 Rust 性能报告入口](../rust-resource-governor-perf-20261208/README.md) |

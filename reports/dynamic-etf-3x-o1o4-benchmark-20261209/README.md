# R93 同输入工程验收 · O1–O4

九周期的目标权重、11,016 格全量物理前缀、3,024 张账户账表以及未舍入评分卡全部通过 exact。可计量的形成、服务和报告三阶段合计从 389.24 秒降至 179.00 秒，约 2.17×。生产全轮 3× 仍未实证。

## 实测墙钟

| 阶段 | R93 或逐条基线（秒） | 优化后（秒） | 倍数 |
| --- | ---: | ---: | ---: |
| O3 行情准备 | 14.31 | 14.85 | 0.96× |
| O3 形成、U6/U7 与被动权重 | 76.53 | 20.12 | 3.80× |
| O3 全量物理前缀 | 23.81 | 10.84 | 2.20× |
| O3 小计 | 114.65 | 45.81 | 2.50× |
| O2 首次 prepare 至最后一次 verify | 234.46 | 84.27 | 2.78× |
| O2 含新增原回执选择与工程冻结 | 234.46 | 100.18 | 2.34× |
| O4 实际服务回执报告 | 40.13 | 33.00 | 1.22× |
| O1 隔离 SQLite / 本地 CAS | 7.04 | 1.73 | 4.07× |
| O3 + 含复用核验的 O2 + O4，阶段之和 | 389.24 | 179.00 | 2.17× |

O2 新增 15.91 秒选择与冻结，其中包括对九份原回执执行完整账表核验。历史服务窗口来自 27 个 prepare、submit、wait_verify 事件的首尾，去除事件间隙后区间并集为 224.87 秒。旧窗口包含部分穿插的账户读回，新的独立工程派发只包含准备、提交和验回。逐表对照另耗 61.46 秒，两侧均将其排除在服务时钟之外。

R93 中央总时钟 763.26 秒，中央登记机器 382.50 秒。规格估算真实机器约 600 秒。隔离实验没有观测本次生产 NAS 交付、中央 closeout 或整轮总时钟，不能把阶段之和除进 600 或 763.26 作为生产提速。

## Exact 核验与边界

- **O1** 在同一 SQLite session 和本地 CAS，用 R93 的 45 条比较及经济观测跑逐条和合批接口。9 次计划登记、45 次比较登记、9 次经济复盘、9 次交付共 72 次 API 调用。复盘只读 session，实测写入 63 → 2。两侧 CAS 命中拷贝均为 0，45 条比较和 45 条交付的完整最终 session 逐字段相等。版本摘要为 `6e4a00978b48561a1f6cc224ec55d3c8216e3d5b016fcdf8cac2923f7f5ae034`。fixture 注入已观测账户事实和比较适配器，测量收集登记、复盘、交付，未复演生产账户投影、验证与结案。R93 曾实测 central_collect 88.22 秒、独占 economic_review_register 38.11 秒、delivery_register 52.02 秒，三值不与 fixture 合并。
- **O2** 270 个主动户实际提交，108 个被动户复用原已核回执，提交矩阵中被动户为 0。每周期比较 42 户 × 8 表，按角色、周期和情景配对，检查表字节数与 SHA 后用原 P6 对照器逐行严格核对；3,024 张 Parquet 文件连字节 SHA 也相同。Rust 独立核对父作业、计划、执行条款、冻结目标及原权益表。九个周期的 comparisons、stress_reference、activity 和 trend_attribution 均逐字段相等。
- **O3** 同一 1,878 只 ETF 冻结源包、原补充包与 R93 五策略协议。9 × 14 个角色权重网格经规范序列化逐字节相同，50 个代表日和 11,016 格逐格前缀检查完整。U6/U7 独立重形成。各周期权重摘要、各臂前缀数见 [summary.json](summary.json)。
- **O4** 新回执报告的 scorecard.json 与 R93 字节相同，README 的 381 个核心表行逐行相同。其余九行是原服务身份，已用新的主动回执和原被动来源分别列示。用原回执重新生成时，390 个表行全部匹配。新报告另有 5 个 JSON 附件与原件字节相同。报告读取冻结诊断，以新账表重算报告指标。
- **P10 实报反例** 同一组新回执和内存行情分别关闭和开启缓存。7 个完整输出文件（含 README 和 scorecard）逐字节相同。账户表解码和验哈希各从 2,502 次降到 1,465 次，单表最多 126 → 1 次，面板重读 0 次。该隔离对照耗时 36.99 → 30.96 秒。

## 发布与服务归档

环境 `engineering`，默认 Rust 构建 `6ddfae14de14a20145fe10ff908bd227dcbf95f0b74727408e38b59abda101f3`，授权跨回执读取的 R93 原构建 `ac22bd1077c01b66a55ebedcbc58ba3e8186b834a709e9006b59e342558da103`。原构建保留。每行均已 verify(tables=True)，顺序即按交易会话数降序的实际派发顺序；相同长度保留冻结顺序。

| 周期 | 会话 | 新主动 run_id | 新归档 SHA-256 | R93 原 run_id | R93 归档 SHA-256 |
| --- | ---: | --- | --- | --- | --- |
| continuous_2020 | 1679 | `09ee848211ae4ace8679e036676a8e79` | `e4b8a87dad41cee5b58bac23240eb35528c2d5c06c208b3372ee8df26e6bb6f6` | `277db0c9457b41978be2d57610432d58` | `c02fc4f7184b259aa7d06b49fb561125cbc70889c5f6da3368732687a3950800` |
| early_2015_2019 | 1219 | `49cb72fd09324502a06218b1754340aa` | `4eda146607bba15e7007b3168e884644b2a4ae998c43b34a633ebe8a3b80907e` | `a1ec96e6ab1f470697f03bce9bf1add6` | `b40079b0c2e56e1559b735089a3f8cf63152544aac7b66a2832a41c96bcc36c8` |
| cash_start_2020 | 243 | `ce84cb9f5809473696fcba9f48a06a89` | `380d54f0de69cc6e4c2388116903c915f0f93b89f770e96bc2fafbd8f67dcdae` | `c6877386680c4fc4969e7b367e5655e8` | `29ffe5d2e01bbc794189b22d4386fb62f996882c3ddb6f245dc462d81ba2456b` |
| cash_start_2021 | 243 | `12d1de2492d54e1099b8b24ad16c0eaa` | `65a2039000008895822ba4a0a70faab7fe13797a1f0d04141d2cef52093c4fdd` | `da7c59d490f84d1ab0b182aa92d84171` | `9cfb3738402cf0d1278161ac5acba4b618a468808ec965030e4f92d9e6caabb0` |
| cash_start_2025 | 243 | `e1f8c28f84b0440cb798695ef1b69d3a` | `d33d13455024cb39addd4b73c8196bb1ccc6b1a1b81647a261595bcfe2c433ef` | `a4825d1daa854690b138b700dc5e5625` | `9d30bb9fb7c5bb51214d17ccc15b49dd713f01e06ac20bf832aa0102dc137338` |
| cash_start_2022 | 242 | `9002f15ca85e4e43917402c32e8239ba` | `35534e998a2d10e0be83543002e26970496b97cccb8da551919519e85746c319` | `5d9c238c2ec24f0da1f0c598b607b845` | `6724df1c2b0c2ea7bdb4639dac9d60b8da5c0a3f82a95919e049ff8c76012f26` |
| cash_start_2023 | 242 | `bb6e5a2f9839455c8ee69a66dd4033b7` | `73c46d34c127e5c6948e2146a4c74d619a0e1298d029c9b9337b4d64e933fa03` | `2bdc2ff1668341349ab5ea1628dc65c2` | `ecd1dd6a14e8e8568cf950740e9043bae17805935cdd7d24e7f3079a8f92ae10` |
| cash_start_2024 | 242 | `147512647f754e43b1e20134ad3b8feb` | `11d9fb8a2a2ddee935dcd019a54e590b465726f92c875902d474627fb9eb2fc0` | `19f348ffcf91484fb29c80d122b4b3b5` | `efc75d0e71dbb15dadddd02fbe739365e7073849993da3fb47c4d3c414f15a69` |
| cash_start_2026 | 224 | `f2a35c086c4c49bfb8b76da42891714e` | `33d05fa29d904f9e1bfe8956f1b4f3e7785f37798a261e9569b00c58a9842e76` | `06c1170fc6144fc29278e6dafda5ec09` | `92569f72b14eb9068b7c1791596a95de2fa40a76afa32e9d60a58af07752bf6b` |

首次试发作业 `b1434878f0c64951816ea68fc4818d6d` 在原权益表的纳秒时间戳解码处失败。第二次试发 `a2039d2c82804dfda7a17c89ca70e3b2` 在封存阶段发现压力角色集与实际提交角色集的边界不一致。最终版本保留两项核验，使用原生权益表解码器，并分别核对实际出账矩阵和含复用角色的压力比较。两次失败耗时均未计入成功构建 A/B。

## 改动入口

| 范围 | 实现与回归 |
| --- | --- |
| O1 | [通用 session 合批](../../src/quant_research/continuity/session.py)、[CAS 命中复验](../../src/quant_research/adapters/central.py)、[中央收集](../../ops/backtest_service/dynamic_round_delivery.py)、[跨回执交付核验](../../src/quant_research/continuity/formed_service_delivery.py) |
| O2 | [轮次派发与被动引用选择](../../ops/backtest_service/dynamic_etf_round.py)、[共享行情准备](../../src/quant_research_signal_runtime/dynamic_etf_execution.py)、[Rust 读取原已完成作业](../../rust/backtest-service/src/worker_orders.rs)、[压力矩阵封存](../../rust/backtest-service/src/native_sealing.rs) |
| O3、O4 | [多核形成与最小面板](../../src/quant_research_signal_runtime/dynamic_etf_round.py)、[全量前缀与报告](../../ops/backtest_service/dynamic_round_report.py) |
| 工程验收 | [P1–P10 回归入口](../../tests/engineering/README.md)、[P7–P10 用例](../../tests/engineering/test_dynamic_etf_performance_regressions.py)、[真实报告缓存 A/B](../../tests/engineering/dynamic_etf_report_benchmark.py) |

## 门禁、证据与清理

- P7–P10 定向用例：8 passed, 6 deselected in 27.65s。相邻发布、登记、交付和工程测试：93 passed in 93.26s (0:01:33)。P3 在 Rust worker 测试中执行，P6 读回已发布的固定金样和计时下限。
- 完整门禁：[gate] PASS (docs, inventory, python, rust) 80.47s。
- NAS 工程 CAS 回读：`21fa61950ea8c9acb3f5484a7b3d5d1ad914068df7757a032022707e4312d9aa`，2001 个成员逐文件读回验 SHA。
- 清理映射：`D:/temp/dynamic-etf-3x-o1o4-20261209` → `D:\cleanup\dynamic-etf-3x-o1o4-benchmark-20261209`。已核对移动后的证据与归档清单。
- 本次只登记工程服务作业与工程归档。中央研究库仅用于读取原冻结输入。没有创建中央研究任务或写入生产研究账本。

[R93 阶段计时](../research-9fcbd2913b74453da82745be4713e5fb/stage-timing.json) · [R93 原结案](../research-9fcbd2913b74453da82745be4713e5fb/closeout.json) · [机器可读实测与归档清单](summary.json)

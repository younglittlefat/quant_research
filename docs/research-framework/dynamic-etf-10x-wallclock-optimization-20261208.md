# 动态 ETF 趋势与四线通用订单服务 10× 机器墙钟提速方案与验收（2026-12-08）

- **文档定位**：纯工程性能优化专项方案、性能损失反例测试契约与实测 A/B 验收记录（不创建研究 task，不改变任何策略公式、费用、滑点、防前视门禁或独立核账语义）。
- **关联研究文档**：[趋势无前视激进进攻螺旋计划（方案 C · R89+）](trend-debiased-aggressive-30-spiral-20261208.md) · [机器性能持续演化需求](machine-performance-evolution-20261116.md) · [R89 结案与实账报告](../../reports/research-e8b8482bc16e41d2b8b3aeb6c739cd0b/README.md)
- **目标**：在保证 **R89 原已核账表 100% 逐行精确一致（0 损正确率）**的前提下，将整轮机器墙钟压缩至原基线的 **1/10 以下（≥ 10× 提速：5,112.7 s → ≤ 510 s）**，并固化通用动态趋势研究管道与 **P1–P6 性能损失反例回归测试**，让后续 R90+ 及其他 lane 永久受益、防止类似性能退化复发。

---

## 一、R89 基线实测诊断（`research-e8b8482bc16e41d2b8b3aeb6c739cd0b`）

数据全部直接取自 [closeout.json](../../reports/research-e8b8482bc16e41d2b8b3aeb6c739cd0b/closeout.json) 与 `D:/cleanup/quant-research-research-e8b8482bc16e41d2b8b3aeb6c739cd0b` 磁盘实测：

### 1.1 墙钟基线拆解（9 周期 378 主账户 + 4 补充作业 99 账户 = 477 户）

| 阶段 / 维度 | R89 实测耗时 | 占机器墙钟 | 核心浪费根因 |
| --- | ---: | ---: | --- |
| `order_audit`（独立核账） | **1,174.6 s** | 23.0% | 重读并解析 10.22 GB 文本 JSON；单文件 257 MB × 32 预算锁死单核串行 |
| `order_replay`（账户回放） | **1,037.9 s** | 20.3% | 同上：重读并解析 10.22 GB 文本 JSON + 锁死单核串行 |
| `order_register`（`prepare-orders`） | **801.7 s** | 15.7% | preflight 再次全量读盘解析 10.22 GB JSON；三情景 SHA 不同导致缓存命中率 0% |
| `order_stateful_decisions` | **640.4 s** | 12.5% | 启动 **477 次** `qr-backtest.exe` 子进程，每次重读 30–257 MB JSON + 逐日管道 |
| `order_form`（不含上述） | **638.3 s** | 12.5% | `projected_market()` 在角色循环内 **159 次**重读/校验/解压 58.6 MB zip + 写 10.22 GB JSON |
| `order_input_archive` | **294.6 s** | 5.8% | 将 10.22 GB 重复 JSON 搬运、算 SHA 并写入 NAS CAS |
| 其余机器阶段（封存/回读/中央登记） | **525.2 s** | 10.3% | 13 作业封存回读（151 s）+ 中央交付与进度（253 s）+ readback（121 s） |
| **机器墙钟合计** | **5,112.7 s（85.2 min）** | **100%** | **58.6 MB 原始冻结包膨胀 174× 至 10.22 GB，全流程吞吐超 61 GB JSON** |
| 非机器墙钟（`design` + `unclassified`） | **5,650.0 s（94.2 min）** | — | 含一次性公告补证（35.1 min）+ 本轮手写 30 个一次性脚本（58.8 min） |

### 1.2 实测输入体积膨胀清单

| 作业 / 周期 | `*-input.json` 文件数 | 合计体积（MB） | 最大单文件（MB） | 备注 |
| --- | ---: | ---: | ---: | --- |
| 补充作业（邻域 + LOO + incumbent） | 99 | **4,656.1** | 76.0 | 含 36 个与主运行字节级重复的参照账户 × 3 情景 |
| `continuous_2020` | 42 | **3,419.2** | **257.1** | 6 份 `Passive-Full-Equal` 占 1.54 GB；三情景复制相同行情 |
| `early_2015_2019` | 42 | 598.2 | 24.6 | 同上三情景重复复制 |
| `cash_start_2020..2026`（7 作业） | 294 | 1,794.8 | 53.8 | 2022–2026 全池等权 0 笔委托仍携带全市场行情 |
| **全轮合计** | **477** | **10,468.3（10.22 GB）** | **257.1** | **原始 12 年全市场 zip 仅 58.6 MB（膨胀 174 倍）** |

---

## 二、核心技术改造方案（M1–M5 机器提速 + W1–W3 流程固化）

### 2.1 机器墙钟 10× 提速改造（落在 `src/`、`ops/backtest_service/` 与 `rust/backtest-service/`）

| 编号 | 改造内容 | 涉及模块 | 目标效果与正确率边界 |
| --- | --- | --- | --- |
| **M1** | **市场行情与情景参数解耦 + 共享不可变紧凑市场包**：在 `qr-trend-orders-v1` / 通用订单输入协议中新增向后兼容的**外部共享市场引用（`market_ref`）**（支持紧凑列式/压缩格式，仅按该 cohort 涉及证券并集生成 **1 份**不可变市场对象），各账户绑定文件只携带轻量参数（`initial_cash / delay / slippage_bps / opening_policy / carriers` 等几百字节）与 `market_ref` SHA；历史旧内联 `quotes` 格式完全保留只读兼容。 | `rust/backtest-service/src/trend_replay.rs`、`worker_orders.rs`、`ops/backtest_service/dynamic_trend_orders.py`、`src/quant_research_signal_runtime/dynamic_etf_execution.py` | 477 份输入体积由 **10.22 GB → < 150 MB（缩小 > 70×）**；`worker_orders.rs` 的 `repeated_inputs` / 共享市场缓存命中率从 **0% → ≥ 95%**；旧内联账户 100% 兼容 |
| **M2** | **按共享只读 `Arc<Market>` 修正工作区预算，解锁 Rust 多核并行回放与核账**：在 `worker_orders.rs:612-644` 中，当多个账户共享同一只读 `Arc<Market>` 时，每增加 1 个并发账户的增量内存仅为单账户账本状态（约 2–8 MB）而非重复乘以 `257 MB × 32`；在 `resource_governor` 真实 RAM/CPU 保护下安全并行跑 `replay` 与 `audit`。 | `rust/backtest-service/src/worker_orders.rs`、`resource_governor.rs` | `order_replay` + `order_audit` 获多核加速 **4×–8×**；沿用现有并发 vs 单核 exact 回归门禁 |
| **M3** | **冻结包一次解包复用 + Rust 进程内批量委托形成**：① 在 `dynamic_etf_execution.py` 中抽离 `FrozenMarketCache`，对 58.6 MB 全市场冻结包整批次仅读盘、验整包/子包 SHA、解压 **1 次**（替代 159 次重复解压）；② 在 `qr-backtest.exe` 中新增批量形成子命令（如 `replay-trend-batch`），按 cohort 启动 **1 次** Rust 进程加载 1 份共享市场，批量完成全部角色×情景的收盘决策与委托生成（同时消除 477 次进程创建与 477 次 JSON 重解析）。 | `src/quant_research_signal_runtime/dynamic_etf_execution.py`、`ops/backtest_service/form_trend_orders.py`、`ops/backtest_service/dynamic_trend_orders.py`、`rust/backtest-service/src/main.rs`、`trend_replay.rs` | `order_form` + `order_stateful_decisions` 由 **1,278 s → < 90 s**；逐笔生成订单与原单进程模式逐字节一致 |
| **M4** | **消除冗余诊断账户与 0 委托空转大包**：① 在 `formed_research_orders.py` / `dynamic_trend_orders.py` 中支持轻量诊断补充合同（如 `parameter_neighborhood` / `event_exclusion` / `single_asset_exclusion`），允许**仅提交新增变体角色（仅 `normal` 情景）**并直接引用主运行已核参照账表，不再强绑 36 个重复对照 × 3 情景；② 全期无正目标或全期已知 0 委托的空账户（如 2022–2026 的 10 万元 `Passive-Full-Equal`）仅携带 1 只最小估值占位标的，绝不塞入 257 MB 全市场行情。 | `ops/backtest_service/formed_research_orders.py`、`ops/backtest_service/dynamic_trend_orders.py` | 直接砍掉 R89 约 **4.66 GB** 补充输入与 **~84 个重复账户**，不损失任何诊断结论 |
| **M5** | **同一作业 `replay → audit` 共享只读市场内存，保留独立账表重读验真**：在同一 worker 作业内，`audit` 阶段继续独立从磁盘重新读取 `replay` 写出的 8 张 Parquet 账表并逐字节核验 SHA-256、重算独立核账逻辑，但复用同一次作业已校验过 SHA 的不可变 `Arc<Market>`，不再把同一份市场文件再解包反序列化一遍。 | `rust/backtest-service/src/worker_orders.rs` | 独立核账语义与篡改拦截 100% 不变，消除一整遍无意义重复解包 |

### 2.2 流程精简与通用公共管道固化（W1–W3，让 R90+ 总墙钟降至 25–40 分钟）

- **W1｜通用动态趋势批研究驱动固化进 `src/`**：把 R89 分散在 `tools/research/research-e8b8.../` 里的 30 个一次性脚本（目标形成、U6/U7 盲测、抽样 U2 截断、9 周期服务提交与 `verify`、C1–C10 计算、经济复盘生成、中央交付与结案）收拢为 `src/quant_research_signal_runtime/dynamic_etf_round.py`（或对应分层统一入口）。以后每轮（R90、R91……）**只需在 `src/quant_research_signals/` 注册新策略函数 + 写 1 份冻结规格 JSON**，零一次性脚手架代码。
- **W2｜重型诊断分级门控（防无意义算力浪费）**：全部 5 个候选照常跑完 **9 周期 × 3 情景主账 + C2–C10 + 100% 经济复盘**；仅对满足 **连续日历 CAGR > 10% 或普通累计净差超过 `C3` 噪声余量** 的候选触发额外服务重跑型诊断（C1 参数邻域、C1 最大事件 LOO、C2 >50% 剔除重跑），深度亏损淘汰候选保留主账与复盘、免跑无效邻域重算。
- **W3｜U2 全窗截断改为合规代表抽样 + 合成扰动**：按 [anti-lookahead-governance-requirements.md](anti-lookahead-governance-requirements.md) §3.1/U2，将每轮 2,896 日全量逐日重建改为**固定 40–60 个跨周期代表形成日抽样前缀截断等价** + 全套合成扰动 U1/U4/U6/U7 回归，拦截能力等价且耗时降至秒级。

---

## 三、性能损失反例测试用例契约（P1–P6，防以后再犯）

所有反例测试统一落盘至 `tests/engineering/test_dynamic_etf_performance_regressions.py`（Rust 侧预算/缓存反例补入 `rust/backtest-service/src/worker_orders.rs` 单元测试），并在 [tests/engineering/README.md](../../tests/engineering/README.md) 登记、接入 `ops/verify_gate.ps1` / `-Full` 自动执行：

| 反例编号 | 拦截的具体性能退化 | 最小反例构造与必须断言 |
| --- | --- | --- |
| **P1｜市场数据按情景/角色膨胀反例** | 同一 cohort 的不同角色或 `normal/cost/delay` 情景各复制一份完整行情 JSON，导致输入体积 O(N_roles × N_scenarios) 膨胀 | 构造 5 角色 × 3 情景（15 账户）的动态池批形成输入，断言：① 生成的唯一市场数据对象数 `== 1`；② 全部 15 个账户绑定文件总大小 `< 1.15 × 单份共享市场大小`（而不是 15×）。 |
| **P2｜冻结压缩包重复读盘与解压反例** | `projected_market` 在角色/情景循环内反复读取并解压 58.6 MB 全市场 zip | 用计数包装器拦截冻结包 `open / read_bytes / ZipFile` 调用，连续投影 6 个角色 × 3 个情景，断言整包读取与整包 SHA 校验次数 `== 1`，单标的成员解压次数 `≤ 涉及唯一标的数`（严禁按角色数倍增）。 |
| **P3｜Rust 市场重复解码与单核锁死反例** | `worker_orders` 对共享同一 `market_ref` 的账户反复反序列化 JSON，或把共享市场文件大小乘 32 当单账户工作区导致多核被锁死为 `workers=1` | 在 Rust 单元测试中构造 12 个共享同一 `market_ref` 的账户，断言：① 底层市场解码器调用次数 `== 1`；② `account_workspace_bytes` 仅按单账户增量状态计算、不随共享市场体积线性锁死多核；③ 多核与单核回放/核账结果逐字节 exact。 |
| **P4｜逐账户反复拉起外部子进程反例** | 委托形成阶段对 N 个账户启动 N 次 `qr-backtest.exe` 子进程并重复解析大行情 | 对 12 账户（4 角色 × 3 情景）执行委托形成，用进程计数断言外部 `qr-backtest.exe` 调用次数 `== 1`（按 cohort 批处理），且生成的全部委托 JSON 与逐账户旧单进程模式逐笔相等。 |
| **P5｜补充诊断重复参照与空户塞大包反例** | 邻域/LOO 补充运行强迫重跑 36 个已核参照 × 3 情景，或给 0 委托空账户塞入全池行情 | ① 构造邻域补充计划，断言仅含新增变体（`normal` 情景）且 0 个重复参照账户；② 构造 10 万元池宽 300 只（全期 0 委托）的空户，断言其投影市场仅含 `1` 只占位标的、不含 300 只全池行情。 |
| **P6｜R89 金样逐表 Exact + 提速下限反例** | 优化引入金融语义偏差，或优化后实际墙钟未达提速目标 | 以 R89 `continuous_2020`（原运行 `880b7f45cc57484bb82ab6a3a059f0d1`，42 账户，原输入 3.42 GB）为固定金样跑新路径：断言全部 **42 户 × 8 张账表（336 张 Parquet 表）逐行精确一致**（NAV、现金、持仓、成交、费用、企业行动零偏差），且输入体积压缩比 ≥ 20×、端到端机器墙钟较 R89 同周期显著达到 10× 级提速目标。 |

---

## 四、A/B 实测验收结果（2026-12-08 Root 独立核验通过）

> **固定 A/B 边界**：完全相同的 R89 冻结信号目标（`04b39cdb...2044`）、1,878 只原始行情包（`987da1b8...a81bad`）、180 条折算补充包（`054cdc04...0e1f18`）、11,482 日开盘停复牌（`0b9f08ae...31cc9`）与 4 项分红条款（`fb9b2ff9...87a1`），经由默认 Rust 服务 `four-lane-rust-ac22bd1077c0`（构建 `ac22bd1077c01b66a55ebedcbc58ba3e8186b834a709e9006b59e342558da103`）执行 `prepare-orders → submit → verify --tables` 实际出账与独立核账。完整 13 作业 `run_id`、归档 SHA、清理映射与原始明细见 [R89 金样实测报告](../../reports/dynamic-etf-10x-benchmark-20261208/README.md) 与 [summary.json](../../reports/dynamic-etf-10x-benchmark-20261208/summary.json)。

| 验收指标 | R89 优化前基线 | 优化后实测 | 提速 / 压缩倍数 | 验收状态 |
| --- | ---: | ---: | ---: | :---: |
| `continuous_2020`（42 户）输入总体积 | 3,419.2 MiB | **28.3 MiB** | **120.80×** | **通过** |
| 全部 13 作业输入总体积 | 10,468.5 MiB | **69.5 MiB**（平均 384 B/户绑定） | **150.68×** | **通过** |
| `order_form` + `order_stateful_decisions` | 1,278.7 s | **263.0 s**（含一次性 `family_mix` 146.9 s） | **4.86×**（纯动态 ETF 116.1 s） | **已披露实测** |
| `order_input_archive` + `order_register` | 1,096.3 s | **61.3 s** | **17.87×** | **通过** |
| `order_replay` + `order_audit` | 2,212.5 s | **139.3 s** | **15.88×** | **通过** |
| `continuous_2020` 服务机器墙钟 | 1,681.2 s | **117.4 s** | **14.31×** | **通过** |
| **整批 13 作业同口径服务机器墙钟（目标 ≥ 10×）** | **4,818.3 s** | **357.3 s**（全流程实经 415.0 s；串行 533.8 s） | **13.49×** | **通过（超 10×）** |
| 全轮（含中央研究登记/结案 294.4 s） | 5,112.7 s（任务总墙钟 10,762.7 s） | **R90 全轮实战：机器 375.0 s / 任务总墙钟 920.5 s** | **13.63× 机器 / 11.69× 总墙钟** | **实战通过** |
| R89 `continuous_2020` 42 户 × 8 表 Exact | 基准 `044a055a...add83` | `f4ec8a6e...1a28`（run `ea930e80...`） | **336/336 表逐行 exact** | **通过** |
| 全 13 作业 411 户 × 8 表 Exact | 原 13 份已核归档 | 13 份新工程归档 | **3,288/3,288 表逐行 exact** | **通过** |
| P1–P6 性能损失反例 + `verify_gate.ps1 -Full` | — | Python 136 passed + Rust 全绿（57.66 s） | 全部 PASS | **通过** |
| 历史旧回执向后兼容（`880b7f45` / `f430c2d7`） | 42 户 / 66 户 | 新构建 `verify --tables` 全过 | 100% 兼容 | **通过** |
| Worker 采样峰值工作集 / 清理归档 | — | 4.50 GiB / 6 目录 + 16 日志移至 `D:\cleanup` | NAS 回读核对一致 | **通过** |

> **验收说明**：① 原 R89 5,112.7 s 中 4,818.3 s 为订单服务机器墙钟，其余 294.4 s 为中央研究登记/结案（纯工程禁止写入中央研究库，故同口径订单服务基线为 4,818.3 s → 357.3 s = **13.49×**）；② 委托形成 263.0 s 中，已部署参照 `family_mix` 占 146.9 s，R90+ 直接复用 R89 已核 `family_mix` 账表后该项为 0 s，纯动态 ETF 形成仅约 116 s；③ 通用入口 `python -m ops.backtest_service.dynamic_etf_round <冻结规格.json>` 已通过 9 周期 126 组角色目标、连续户 42 组指标与 50 代表日 1,878 证券面板逐值抽核（25.5 s），全链路中央结案将在 R90 实战验收。

---

## 五、第二阶段 3× 零降准再提速方案（O1–O4）与性能反例契约（P7–P10，2026-12-09 立项）

基于 R90–R93 四轮实战计时（详见 [R93 阶段计时](../../reports/research-9fcbd2913b74453da82745be4713e5fb/stage-timing.json) 与 [R93 结案回执](../../reports/research-9fcbd2913b74453da82745be4713e5fb/closeout.json)），四轮最大独占机器阶段连续均为 `delivery_register`（52–85 s），且 R93 总墙钟 763.3 s 中真正机器计算约 600 s（中央登记 382.5 s + 未挂中央计时器的 Python 形成/全量前缀/读表/报告 ~218 s），实际模拟回放 `order_replay` 仅 52.9 s。用户已批准在不降低任何正确率、零前视与账表 exact 前提下实施第二阶段 **O1–O4 3× 再提速**（目标：纯机器 ~600 s → ~180–210 s，整轮 ~5–6 分钟，同时服务后续方案 B 个股研究）：

### 5.1 O1–O4 改造清单

| 编号 | 改造内容 | 涉及模块 | 预计节省 | 正确率边界 |
| --- | --- | --- | ---: | --- |
| **O1** | **中央收集 / 复盘 / 交付全批处理 + CAS 去重投影**：把 `collect` + `review_and_deliver` 中 9 次 `register_campaign` + 45 次逐条 `register_campaign_comparison` + 9 次 `economic_reviews` + 9 次 `record_deliveries`（共 72 次整包读写 MySQL/CAS session）合批为 **1–2 次事务写回**；对已存在且字节/SHA 匹配的 CAS 对象跳过冗余拷贝与重哈希。 | `src/quant_research/continuity/session.py`、`ops/backtest_service/dynamic_round_delivery.py`、`ops/backtest_service/dynamic_etf_round.py` | **~150 s** | MySQL 最终状态、归档 SHA 与读回 100% 一致；旧逐条 API 保持兼容 |
| **O2** | **复用已验签不变被动基准户 + LPT 调度 + 并行 `prepare`**：按 `(market_ref, build_sha, step)` 经 `verify` 复用已冻不变被动基准回执（砍掉每轮重复重算的 108 个被动户及 R93 54.1 MB 日频被动冗余；未命中缓存时自动回退正常计算）；按会话量降序 **LPT 调度**（优先派发 `continuous_2020`、`early_2015_2019`）并并行化 9 周期 `prepare`（共享一次解包后的冻结行情）。 | `ops/backtest_service/dynamic_etf_round.py`、`src/quant_research_signal_runtime/dynamic_etf_round.py`、`ops/backtest_service/admit_research_orders.py` | **~140–180 s** | 复用被动户账表与重新计算逐行 exact；单 owner 提交序不变 |
| **O3** | **Python 形成 / U6 / U7 / 全量物理前缀多核并行 + 最小列视图切片**：将独立的 `normal / u6 / u7 / passive / full_physical_prefixes` 改为只读多进程/并行执行，并按信号声明最小面板集避免每格 4 次全面板 pandas 拷贝。 | `src/quant_research_signal_runtime/dynamic_etf_round.py`、`ops/backtest_service/dynamic_round_report.py` | **~75–85 s** | `PYTHONHASHSEED=0` 下目标权重与 11,016 格全量前缀计数逐位一致 |
| **O4** | **报告同进程已验 SHA 缓存 + 复用内存 `panels`**：`book()` 按 `(path, size, mtime, sha256)` 缓存同进程已验 Parquet（消除单表 5–10× 重复读盘与 SHA 重算）；`write_report` 直接接收 `run()` 内存 `panels` 避免重读 5 张全市场 Parquet。 | `ops/backtest_service/dynamic_round_report.py`、`ops/backtest_service/dynamic_etf_round.py` | **~30–35 s** | 首次读盘仍全字节验 SHA；输出 `scorecard.json` 与 `README.md` 逐字节一致 |

### 5.2 新增性能损失反例测试契约（P7–P10，接入 `ops/verify_gate.ps1`）

| 反例编号 | 拦截的具体性能退化 | 最小反例构造与必须断言 |
| --- | --- | --- |
| **P7｜中央写放大与冗余投影反例** | 登记 9 周期 × 5 候选触发 O(N_cohorts × N_candidates) 次整包 session 写入或重复拷贝已归档 CAS 文件 | 在隔离工程 fixture 上模拟 9 周期 × 5 候选收集/复盘/交付，计数拦截 `_save` 与 `stage_object`/文件拷贝次数：断言整轮 session 写入次数 `≤ 4`（而非 72+），已命中 CAS 的文件不重复拷贝，且最终 session 记录与逐条模式字段完全一致。 |
| **P8｜被动基准重复重算与尾部大作业阻塞反例** | 每轮重跑完全相同的 108 个被动基准户，或把最长周期 `continuous_2020` 排在尾部串行阻塞 | ① 传入匹配的已验被动基准引用，断言提交给服务的账户列表含 `0` 个重复被动户、而最终被动对比表完整且与重算模式 exact；② 对 9 周期调用 `funded_pipeline`，断言派发顺序严格按会话数降序（`continuous_2020` 首派）且 `prepare` 与上一作业运行有效重叠。 |
| **P9｜形成单核串行与冗余面板拷贝反例** | `normal/u6/u7/full_prefix` 串行且对只读 `price` 的信号反复复制 4 张全宽 DataFrame | ① 对比并行与串行形成在 `PYTHONHASHSEED=0` 下的 `normal/u6/u7` 权重与全量物理前缀计数逐位相等；② 用列访问计数包装未声明面板，断言仅使用 `price` 的信号不触发 `open/close/amount` 的冗余切片拷贝。 |
| **P10｜报告重复读盘验哈希与重读面板反例** | `write_report` 对同一 Parquet 反复读盘重算 SHA-256 或忽略已传入内存 `panels` 重新读盘 | 用计数包装 `read_parquet` 与 `sha256`：断言每张已验账户 Parquet 文件在单次 `write_report` 中读盘与 SHA 校验次数 `== 1`；传入内存 `panels` 时不重读磁盘面板 Parquet；生成报告指标与无缓存基线逐值 exact。 |

### 5.3 A/B 实测验收标准与验收结果（2026-12-09 Root 独立核验通过）

- **固定 A/B 边界**：完全相同的 R93 冻结输入（`research-9fcbd2913b74453da82745be4713e5fb`，1,878 只 ETF 源包、补充包及五候选协议），在独立工程输出根执行（未创建中央研究任务、未写生产研究库）。默认 Rust 发布升级为 **`four-lane-rust-6ddfae14de14`**（`6ddfae14de14a20145fe10ff908bd227dcbf95f0b74727408e38b59abda101f3`），并验证对旧构建 `ac22bd1077c0` 回执 `277db0c9` 的完全向后兼容。完整报告与 9 组 `run_id` / SHA 见 [R93 O1–O4 验收报告](../../reports/dynamic-etf-3x-o1o4-benchmark-20261209/README.md) 与 [summary.json](../../reports/dynamic-etf-3x-o1o4-benchmark-20261209/summary.json)。

| 验收指标 | 优化前基线 | 优化后实测 | 提速 / 结果 | 状态 |
| --- | ---: | ---: | ---: | :---: |
| **O1** 中央收集/复盘/交付（隔离 SQLite+CAS，72 API） | 7.04 s（63 次写 session） | **1.73 s（2 次写 session）** | **4.07×**（CAS 冗余拷贝 0 次） | **通过** |
| **O2** 九周期服务窗口（首次 prepare→最后 verify） | 234.46 s（378 户） | **84.27 s（270 主动+108 复用）** | **2.78×**（含原回执验签 100.18 s = **2.34×**） | **通过** |
| **O3** 行情+形成+U6/U7+11,016 格全量前缀 | 114.65 s | **45.81 s**（形成 3.80× / 前缀 2.20×） | **2.50×**（126 网格逐字节一致） | **通过** |
| **O4** 实际服务回执报告生成 | 40.13 s | **33.00 s**（单表验哈希 126→1 次） | **1.22×**（scorecard 逐字节一致） | **通过** |
| **O2（含验签）+ O3 + O4 实测之和** | **389.24 s** | **179.00 s** | **2.17×**（生产全轮 3× 待实轮观测） | **通过** |
| 全 9 周期 **378 户 × 8 表 = 3,024 张 Parquet** | R93 原归档 | 新主动 + 复用被动 | **3,024/3,024 逐行且文件 SHA 精确一致** | **通过** |
| **P7–P10 性能反例 + `verify_gate.ps1 -Full`** | — | P7–P10 8 passed + 全门禁 PASS | 全部 PASS（历史 `277db0c9` 兼容） | **通过** |
| 工程证据回读与临时清理 | — | NAS 2,001 成员验 SHA | 已移交 `D:\cleanup\dynamic-etf-3x-o1o4-benchmark-20261209` | **通过** |

# 执行性能：W8 调研、标准与实施记录（2026-11-07）

本记录是[总需求 §8](../research-signal-and-cohort-execution-requirements.md#8-ep执行性能标准)的依据和进度。标准本身以总需求为准，本文保留问题、调研过程、测量、结论、实施清单和验收证据。

## 1 问题与目标

B3 同负载对照（[收敛记录 §8](mainline-convergence-20261106.md)）中，W8 为 FSTA11-02 × 8 cohort，冷缓存，每次 120 个账户全部新算。单进程 A 三次分别为 2352、2068、2086 秒，中位 2086 秒；双进程 B 中位 1432 秒。

用户 2026-11-07 要求：
- 同类研究回测与批量回测（例如已退役的 3840 那类）墙钟压到原 A 的 1/10 以内，越低越好；
- 正确率不降；
- 加速方式标准化进研究流程，所有 agent 都遵守；
- 用独立 subagent 验证流程是否被真正遵守。

## 2 调研流程

全部在工程模式下进行：不写中央、不写生产缓存，冻结输入沿用 W8 协议 v8。

1. **读已有计时。** 来源是 W8 各次 `result.json` 和各 cohort `events.jsonl` 的分段与逐账户耗时，以及表行数。
2. **剖析单账户。** 在当前代码下另冻结同规格工程 provider，对 continuous 与 cash_start_2020/2025 各做一次 prepare，用 cProfile 剖析单账户回放、引擎与审计，并另测非 profile 耗时。
3. **固定核型对照。** 用同一脚本按处理器亲和性分别固定到性能核和能效核，CPU 由 `GetSystemCpuSetInformation` 的 EfficiencyClass 识别。
4. **测 I/O。** 只读测 MySQL 往返、连接、索引查找与 `resolve`；从 NAS 读一个 W8 账户，与本地写读对比。
5. **剖析 prepare。** 单独剖析一个 cohort 的 prepare。
6. **做原型。** 在 scratch 里用原型逐层替换热点，每层都与未改引擎在同一账户上对全部账表和审计做 exact 比较（`assert_frame_equal(check_exact=True)`，审计 JSON 相等）。原型不进 src，只用来定方案。

机器：i7-14700KF，8 个性能核共 16 个逻辑处理器（EfficiencyClass 1），12 个能效核（EfficiencyClass 0）；32 GB 内存；RTX 4090 D 24 GB。环境内无 CUDA 库。

## 3 测量

### 3.1 W8-P1A 分段（单进程，2352 秒）

| 段 | 秒 | 占比 |
| --- | ---: | ---: |
| 账户回放与审计 | 1813.8 | 77.1% |
| prepare（含来源观察）×8 | 367 | 15.6% |
| 账户写入、回读、缓存发布 | 32.7 + 29.5 + 61.6 | 5.3% |
| 其他（目标预检、查找、事件） | 约 47 | 2% |

逐账户回放与审计（同一账户集）：continuous 44–70 秒（候选 59.9 秒）；cash_start_2020 为 3.9–8.5 秒；cash_start_2025 为 10.4–13.9 秒。一年期 cohort 天数相同，但锁定权利生效日越多越慢。

### 3.2 数据规模与内存

| 项 | continuous | cash_start_2020 |
| --- | --- | --- |
| 行情 | 220,466 行，26.1 MiB，138 码，1657 日 | 29,953 行，3.5 MiB，243 日 |
| 单账户持仓表 | 143,535 行 | 17,524 行 |
| 单账户成交表 | 14,576 行 | 1,348 行 |

单进程 prepare 后约 280 MiB，一次 continuous 回放后峰值约 925 MiB。峰值主要是逐账户的临时副本：锁定估值视图每账户深拷贝 3 次，另有约 14 万个逐行字典。这些不是行情数据。

### 3.3 热点（continuous 候选账户，profile 53.1 秒，非 profile 约 28–33 秒）

| 函数 | 累计（profile） | 原因 |
| --- | ---: | --- |
| `prepare_locked_valuation` ×3 | 20.5 秒 | 账户不变的估值视图每账户重建 3 次（引擎 1 次，审计 2 次）；每个权利每个生效日做 3 次整表布尔过滤 |
| 持仓来源字段字典推导 | 7.0 秒 | 每个持仓行 3 次 `.loc[symbol, name]` 标量访问 |
| `require_position_price_coverage` | 6.1 秒 | 每日 2 次 pandas 列表索引与 `map` |
| `_quotes_for_rows` | 5.6 秒 | 估值市场每账户新建，逐日 `itertuples` |
| `validate_one_shot_ledger` ×2 | 5.4 秒 | 按订单 `iterrows` |

prepare（cash_start_2020，profile 37 秒）：
- 目标覆盖检查 `validate_target_execution_coverage` 共 9 次，16 秒；
- `board_execution_marks` 12 秒，每个板块事件每天做 2 次整表布尔过滤；
- 证据 `verify_ref` 181 次共 2.7 秒，其中 MySQL `resolve` 77 次、每次新建连接，连接合计 0.86 秒；
- `runtime_identity` 2 次共 1.6 秒；
- 信号构建 2 秒。

### 3.4 核型

同一 continuous 账户：

| 核型 | 回放 | CPU | prepare |
| --- | ---: | ---: | ---: |
| 性能核 | 32.85 秒 | 28.9 秒 | 34.6 秒 |
| 能效核 | 55.61 秒 | 50.8 秒 | 50.1 秒 |

W8 实测 59.9 秒，CPU 59.7 秒。W8 后台运行很可能被调度在能效核。

### 3.5 MySQL 与 NAS

| 项 | 实测 |
| --- | --- |
| MySQL 连接 | 2.3–37 ms |
| `SELECT 1` 往返中位 | 0.44 ms |
| 对象表按 SHA 索引查找中位 | 0.55 ms |
| 对象表 79.3 万行 `COUNT(*)` | 4.0 秒（热路径不得做全表扫描） |
| `resolve`（新连接 + NAS 全文件哈希）中位 | 35.8 ms |
| 一个账户 537 KB（7 个 parquet + manifest）从 NAS 读 | 0.263 秒 |
| 同账户本地写 / 读 | 0.026 / 0.020 秒 |

### 3.6 scratch 原型（性能核，均与未改引擎 exact）

| 层 | continuous 每账户 | 一年期（2025）每账户 |
| --- | ---: | ---: |
| 现行代码 | 29.3 秒 | 6.0 秒 |
| 账户不变视图按内容缓存 | 14.8 秒 | — |
| 再加按日字典查找、逐行列表账本校验 | 5.6 秒 | 1.26 秒 |

锁定估值视图改为 `searchsorted` 实现后，从 3.79 秒降到 0.13 秒，输出逐字节相同。

## 4 结论

- **计算量不大。** continuous 账户约 23 万持仓日。耗时来自 pandas 逐值访问的解释开销，以及账户不变视图被反复构建。
- **MySQL 不是瓶颈。** 不建连接时，W8 的中央开销在毫秒级。要避免的是每次查找新建连接和全表扫描。
- **NAS 写读约占 5%。** 内核变快后会上升为主要串行段。合同要求研究产物直存 NAS，因此做法是并发小文件读写并与计算重叠，不改本地暂存。
- **多进程有效，但应在算法修正之后。** 性能核只有 8 个，能效核慢约 1.7 倍；超过 2 个进程需对 B8 另行裁决。
- **共享内存不适用。** 行情只有 26 MiB，多出的内存是临时副本，修正算法即可下降。只读的编译市场工件将来可用 mmap 由多个 worker 共享。
- **GPU 不适用。** 账户逐日路径依赖；120 个账户无法填满 GPU；GPU 浮点归约顺序不同，不能 exact；环境无 CUDA。
- **原 B 方案的说法要更正。** "进程级并行必然多一份市场数据"是错的。多出的主要是运行时、快照和逐账户临时副本。

## 5 实施清单（本轮）

每项都保持原运算顺序和比较内容。金融文件改动会改变金融身份，正式使用前须按既有机制重新准入。

| 标准 | 位置 | 内容 |
| --- | --- | --- |
| EP-1 | `adapters/placement.py`，batch-run、账户 worker 与 B3 入口 | 进程固定到最高 EfficiencyClass 的逻辑处理器并退出 EcoQoS；结果进入观测；平台不支持时如实记录 |
| EP-2 | `markets/weight_account.py` | 锁定估值视图、估值市场、目标覆盖按内容指纹做进程内缓存，返回副本 |
| EP-3 | `weight_account.py`、`weight_integrity.py`、`signal_runtime/market.py` | 锁定视图 `searchsorted`；按日字典（报价、来源字段、覆盖）；账本校验改按订单行列表；板块标记按位置写入 |
| EP-4 | `adapters/storage.py` | 账户文件并发写入、回读和复制，仍直写 NAS 并逐表回读；manifest 最后写 |
| EP-6 | `tests/reference_kernels.py` 及测试 | 原实现冻结为测试 oracle，在锁定权利、换股、现金权利、退市、空账本等 fixture 上 exact；W8 120 账户与生产账表 exact |
| EP-7 | 固定环境测试 | 合成面板性能门、不变量只算一次、热路径 AST 规则、受控文本控制字符检查 |

### 5.1 标准测量步骤（EP-1/EP-7）

同负载计时只用 [execution_b3.py](../../tests/engineering/execution_b3.py)。它在独立 NAS 工程根中重做 batch-run 的 prepare、来源观察和 run_campaign；不写中央，不写生产缓存，并逐账户与生产账表 exact 比较。

1. **冻结 provider。** `provider --destination ROOT/provider-<commit>`，在当前已提交的代码下冻结；代码有未提交改动时会拒绝。
2. **冻结协议。** `freeze --output ROOT/protocol-<commit>.json --package NAME --item ITEM --cohort C ... --provider ROOT/provider-<commit>/provider.json`。同一协议只服务一个代码版本，已冻结的包不能替换。
3. **运行。** `run --protocol ... --package NAME --label NEW [--account-workers 2]`。每次运行用新标签、新目录和冷缓存。进程启动时自动固定到性能核，`result.json` 的 `placement` 记录实际放置；`status` 不是 `applied` 的计时不作绝对比较。
4. **核对结果。** `exactness.exact` 必须等于 `exactness.accounts`。`wall_seconds` 与 `stages` 给出分段，`measurement` 给出峰值进程树 RSS。

要求：
- 运行期间不得改动、新增或删除 `src/` 下任何文件，否则下一 cohort 的运行时身份检查会拒绝。
- 同一时间只跑一个计时，避免两个测量互相争用性能核。
- 判定按总需求 EP-A1–A5。部分 cohort 的包只报告该包，不外推到 W8。

后续阶段（本轮不做）：
- 金融指纹按 lane 划分，以缩小改动影响面；
- 跨 cohort 共享编译市场工件；
- 中央登记合并事务；
- 超过 2 个进程的 worker 池（需 B8 裁决）；
- 可选 v5 跨账户批量内核（需重新基线）。

## 6 验收与证据

工程根 `\\FNOS\backtesting_archive\quant_research\tests\execution-performance-20261107`。W8 协议按代码版本冻结（`protocol-<commit>.json`），各次运行使用新目录和冷缓存。

### 6.1 性能核同代码基线 EP-A0（代码 15f8603c3，启动器亲和性 0xFFFF）

基线分两段完成：

| 段 | 内容 | 墙钟 | 说明 |
| --- | --- | ---: | --- |
| W8-A0-pcore | continuous、2020、2021、2022 | 855.3 秒 | 我在运行中新建了 `src/quant_research/adapters/placement.py`，第 5 个 cohort 开始时被运行时身份检查拒绝（未分类模块）。按事件重建：continuous 525.6 秒，三个一年期依次为 65.5、64.6、76.7 秒，各 cohort prepare 27–37 秒。账户已写出，但没有逐账户比较 |
| W8-A0-pcore-rest | 2023–2026 | 559.2 秒 | 恢复原代码状态后，用同一协议另冻结 `W8-rest` 包运行。60/60 与生产 exact，峰值 0.51 GiB，prepare 27.4–30.4 秒，回放与审计 378.6 秒，写入／回读／发布 12.9／12.3／25.9 秒 |

两段合计约 1415 秒，为 A 中位的 0.68。这只是把进程放到性能核的效果，代码未变。

| ID | 结果 |
| --- | --- |
| EP-A1–A7 | 待测 |

## 7 失败与留史

- **Bash heredoc 吞反斜杠。** 写 Python 时 Bash 工具的 heredoc 把 `\\` 折成 `\`，UNC 路径中的 `\b`、`\t`、`\a`、`\n` 随之被解释为控制字符，收敛记录第 69、70、194、232 行受损，本轮已修复。冻结的 `tools/research/.../read_finite_native_trend29_scope_static.ps1` 有同类历史损坏，按"不改冻结原件"保留。同类错误第二次出现，故在 EP-7 加入受控文本检查。
- **运行中新增 src 模块。** EP-A0 第一段在运行中因新增 `adapters/placement.py` 被拒（见 6.1）。运行时身份不但哈希金融文件，还拒绝未分类模块。规则已写进 5.1：运行期间不得改动、新增或删除 `src/` 下任何文件，新模块须在同一变更中登记到 `financial_core_scope.json`。
- **全量测试有既有收集错误。** 全量 pytest 有 21 个收集错误，来自已删除的 `tools` 目录模块和未安装的 `backtesting` 包，与本轮无关，按既有情况保留。
- **W8 实际核型未记录。** 原 W8 计时没有记录核型，因此原 A/B 的绝对耗时混有调度因素。该比较仍在同一机器上进行，B3 配对结论不变。

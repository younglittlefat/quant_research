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

分六轮实施，每轮都提交、冻结新 provider，再测 W8。

| 标准 | 位置 | 内容 |
| --- | --- | --- |
| EP-1 | `adapters/placement.py`；研究 CLI、batch-run、账户 worker、B3 入口 | 进程固定到最高 EfficiencyClass 的逻辑处理器并退出 EcoQoS；放置记录随结果保存；不支持或失败时如实记录，不中断 |
| EP-2 | `weight_integrity.invariant` / `content_identity` | 按内容指纹、按类别限量的进程内缓存，返回副本，内容一变就重算。适用于：锁定估值视图及其会话查找、换股价格视图、换股标记审计、目标覆盖（含 prepare 的全史来源检查）。`financial_runtime` 只对新字节重算检查表达式，每次仍哈希全部文件 |
| EP-3 | `weight_account`、`weight_integrity`、`core/share_exchange_audit`、`signal_runtime/market` | 锁定视图 `searchsorted`；会话行首次使用时才建；会话覆盖、来源、退市标志查表；估值视图不建执行报价；报价由列表构造；账本校验按订单行列表；目标覆盖只为需要的执行日建索引；两处数量守恒审计用会话×代码矩阵；板块标记按位置写入。每个值的运算与比较内容不变 |
| EP-4 | `adapters/storage`、`continuity/execution`、`runner` | 账户表并发直写正式文件名，以最后写入的 manifest 为提交点；并发回读；发布时每表只读一次，写入已核验的字节，再哈希副本；prepare 内证据解析复用一条连接；campaign 内事件日志保持打开、逐条写入并刷新；新算账户的回读核验与共享缓存发布在一个后台线程中按序执行，任何比较或交付之前全部完成 |
| EP-6 | `tests/reference_kernels.py` 与 `tests/test_execution_performance.py` | 改造前的实现从 git 对象 15f8603c3 载入作 oracle，不复制代码。合成市场覆盖锁定持仓、现金权利、换股、退市零回收，篡改账本的两类审计结果须与 oracle 完全相同；W8 全部 120 个账户与生产账表 exact |
| EP-7 | 同上与 B3 入口 | 相对 oracle 的性能门（≥3 倍）；热路径 AST 规则（禁止 iterrows、apply(axis=1)，禁止在会话、行、分组或嵌套循环中使用索引器）；受控文本控制字符检查；B3 计时用全机互斥锁，同一时间只允许一个计时 |

### 5.1 标准测量步骤（EP-1/EP-7）

同负载计时只用 [execution_b3.py](../../tests/engineering/execution_b3.py)。它在独立 NAS 工程根中重做 batch-run 的 prepare、来源观察和 run_campaign；不写中央，不写生产缓存，并逐账户与生产账表 exact 比较。

1. **冻结 provider。** `provider --destination ROOT/provider-<commit>`，在当前已提交的代码下冻结；代码有未提交改动时会拒绝。
2. **冻结协议。** `freeze --output ROOT/protocol-<commit>.json --package NAME --item ITEM --cohort C ... --provider ROOT/provider-<commit>/provider.json`。同一协议只服务一个代码版本，已冻结的包不能替换。
3. **运行。** `run --protocol ... --package NAME --label NEW [--account-workers 2]`。每次运行用新标签、新目录和冷缓存。进程启动时自动固定到性能核，`result.json` 的 `placement` 记录实际放置；`status` 不是 `applied` 的计时不作绝对比较。
4. **核对结果。** `exactness.exact` 必须等于 `exactness.accounts`。`wall_seconds` 与 `stages` 给出分段，`measurement` 给出峰值进程树 RSS。

要求：
- 运行期间不得改动、新增或删除 `src/` 下任何文件，否则下一 cohort 的运行时身份检查会拒绝。
- 同一时间只跑一个计时。B3 入口持有全机互斥锁，第二个计时会被拒绝。
- 判定按总需求 EP-A1–A5。部分 cohort 的包只报告该包，不外推到 W8。

细则（依据 6.4 subagent 验证中发现的不明确处补写）：
- **工程根与命名。** 每个测量任务新建一个工程根 `\\FNOS\backtesting_archive\quant_research\tests\<任务名>-<日期>`，provider、协议、各次运行都放在其中。包名自定，写明内容；预算默认 5400 秒。
- **固定环境。**
  - 解释器 `D:/miniconda3/envs/backtesting/python.exe -B`。
  - 环境变量 `PYTHONPATH=<当前工作树>\src`、`PYTHONHASHSEED=0`、`PYTHONDONTWRITEBYTECODE=1`、`PYTHONUTF8=1`。
  - 先核对四个包都从该 `src` 导入。
  - 固定环境测试也在同一环境中运行，但必须在计时结束后再跑。
- **启动方式。** 前台直接运行，或用 `Start-Process -Wait`。不要把启动器的输出接到可能提前结束管道的命令，例如 `Select-Object -First`（W8-G 的教训）。在 Bash 中，Python 字符串里的 NAS 路径写成 `//fnos/...`。
- **墙钟口径。** 墙钟取 `result.json` 的 `wall_seconds`：从第一个 cohort 的 prepare 到最后一个 campaign 结束，不含解释器启动、导入和 exact 比较。外部进程总耗时另列。
- **判定口径。**
  - EP-A1、EP-A5 以单进程为准；两进程按 B8 例外另列。
  - 单 cohort 的包与同代码的性能核基线或同包 A 对照；没有同包基线时只作描述，不判通过与否。
  - 用户"同类研究与批量回测都在 1/10 以内"的目标，以 W8 这类多 cohort 包验收。
- **预期的身份差异。** 新账户与生产账户身份中只应有三处不同：
  - `computation_files`：引擎文件改过；
  - `execution_session`：packet 哈希不同；
  - `implementation_check`：研究专用字段。

  出现其他字段差异即为发现，需要查原因。
- **未写中央的依据。** 入口以 `engineering_fixture` 在离线上下文中运行，该上下文拒绝中央与网络访问。可以额外比对生产账户缓存在运行前后的目录列表。
- **归档。** 工程证据由 Root 收尾时用 `closeout archive-readback` 归档并回读，测量任务本身不做归档。

后续阶段（本轮不做）：
- 现在单进程 W8 的关键路径约为：prepare 47 秒，回放与审计约 106 秒，写入约 12 秒。continuous 首个账户还要另建会话缓存（约 7 秒）。下一步可做：
  - 跨 cohort 共享已核验的全史信号与编译市场工件（`build_signals` 现明文"不做跨运行缓存"，改动需另行决定）；
  - 两进程时让 worker 跨 cohort 常驻，以隐藏 worker 的启动和 prepare；
- 金融指纹按 lane 划分，以缩小改动影响面；
- 跨 cohort 共享编译市场工件；
- 中央登记合并事务；
- 超过 2 个进程的 worker 池（需 B8 裁决）；
- 可选 v5 跨账户批量内核（需重新基线）。

## 6 验收与证据

工程根 `\\FNOS\backtesting_archive\quant_research\tests\execution-performance-20261107`。W8 协议按代码版本冻结（`protocol-<commit>.json`），各次运行使用新目录和冷缓存。

- **归档。** 整个工程根已用 `closeout archive-readback` 归档：22,028 个文件、3.08 GB，回读到 `D:\cleanup\execution-performance-20261107-readback`，逐个核对字节数与 SHA，全部一致。回执为 `\\FNOS\backtesting_archive\quant_research\tests\execution-performance-20261107-archive.json`（SHA 39156f4f…）。
- **全量测试（收尾）。** 1485 项通过。48 项失败与 21 个收集错误，与改造前代码 15f8603c3 上的完全相同，都是既有问题，没有新增。全量用时从 26 分钟降到 9.7 分钟。

### 6.1 性能核同代码基线 EP-A0（代码 15f8603c3，启动器亲和性 0xFFFF）

基线分两段完成：

| 段 | 内容 | 墙钟 | 说明 |
| --- | --- | ---: | --- |
| W8-A0-pcore | continuous、2020、2021、2022 | 855.3 秒 | 我在运行中新建了 `src/quant_research/adapters/placement.py`，第 5 个 cohort 开始时被运行时身份检查拒绝（未分类模块）。按事件重建：continuous 525.6 秒，三个一年期依次为 65.5、64.6、76.7 秒，各 cohort prepare 27–37 秒。账户已写出，但没有逐账户比较 |
| W8-A0-pcore-rest | 2023–2026 | 559.2 秒 | 恢复原代码状态后，用同一协议另冻结 `W8-rest` 包运行。60/60 与生产 exact，峰值 0.51 GiB，prepare 27.4–30.4 秒，回放与审计 378.6 秒，写入／回读／发布 12.9／12.3／25.9 秒 |

两段合计约 1415 秒，为 A 中位的 0.68。这只是把进程放到性能核的效果，代码未变。

### 6.2 各轮 W8（冷缓存，均为 120/120 与生产账表 exact，放置均为 applied）

A 中位为 2086 秒，1/10 为 208.6 秒。

| 代码 | 运行 | 墙钟 | /A中位 | 峰值进程树 RSS | 主要变化 |
| --- | --- | ---: | ---: | ---: | --- |
| bf5b1684b | W8-E3-serial | 269.5 秒 | 0.129 | 1.36 GiB | 第一、二轮 |
| 93b429b86 | W8-E4-serial | 229.2 秒 | 0.110 | 1.35 GiB | 跨 cohort 内容缓存 |
| cb0cd59f7 | W8-E5-serial | 218.9 秒 | 0.105 | 1.25 GiB | 估值视图不建报价，发布每表一读 |
| 9fb5dee79 | W8-F1/F2-serial | 216.4 / 226.7 秒 | 0.104 / 0.109 | 1.27 / 1.29 GiB | campaign 内事件日志常开 |
| 9fb5dee79 | W8-F1/F2-p2 | 203.4 / 185.8 秒 | 0.098 / 0.089 | 2.04 / 2.09 GiB | 同上，两进程 |
| **33f16b4c1** | **W8-H1/H2-serial** | **184.2 / 184.1 秒** | **0.088** | **1.28 / 1.31 GiB** | 后台按序回读与发布 |
| **33f16b4c1** | **W8-H1/H2-p2** | **170.6 / 168.6 秒** | **0.081** | **2.06 / 2.08 GiB** | 同上，两进程 |

H 系列按 serial、p2、p2、serial 的顺序严格逐个运行（AB/BA）。

H2-serial 分段：

| 段 | 秒 |
| --- | ---: |
| prepare（8 个 cohort） | 47.5 |
| 回放与审计 | 106.3 |
| 写入 | 11.6 |
| 账户查找 | 2.7 |

回读与发布在后台线程运行，其跨度（57.4 秒）与计算重叠，不计入关键路径。

与基线相比：continuous 的 campaign 从 900.8 秒（W8-P1A，能效核）、525.6 秒（性能核基线）降到 55.8 秒；一年期 cohort 从 113–200 秒降到 11–12 秒；prepare 从 43–53 秒降到 5.5–6.8 秒。

### 6.3 验收结论

| ID | 结果 |
| --- | --- |
| EP-A1 | 通过。单进程 184.1–184.2 秒，为 A 中位的 0.088（约 1/11.3）；两进程 168.6–170.6 秒，为 0.081（约 1/12.3）。性能核同代码基线约 1415 秒（6.1），代码本身提速约 7.7 倍，核型因素另约 1.5 倍 |
| EP-A2 | 通过。所有完成的运行均为 120/120 与生产账表 exact，不加 epsilon |
| EP-A3 | 通过。合成市场 12 例（含锁定持仓、现金权利、退市零回收）、换股 fixture、篡改账本的两类审计、账本校验、覆盖、板块标记、报价，均与 git 15f8603c3 的 oracle 完全一致 |
| EP-A4 | 通过。性能门、不变量只算一次、热路径 AST 规则、控制字符检查和缓存副本测试均在固定环境中通过 |
| EP-A5 | 单进程通过：峰值 1.28–1.31 GiB，不高于原 A（1.32 GiB），余量很小，后续改动须复测。两进程峰值 2.06–2.08 GiB，按用户已接受的 B8 双进程例外处理，在 4 GiB 预算内 |
| EP-A6 | 通过（流程），发现 13 处文档不明确，已补进 5.1，见 6.4 |
| EP-A7 | 通过（2026-11-07，见 6.5）。FSTA v41→v42（replay），AER v197→v198（cached），两条 lane 的 CLI 预检均通过 |

### 6.4 EP-A6：独立 subagent 流程验证

用户 2026-11-07 明确要求用 subagent 验证本流程，因此本节是根契约"单 Root、无 subagent"在这一验证上的例外。这只验证流程，不代表金融独立审阅。

**任务给法。** 用一个 general-purpose subagent，只给它任务和约束，不给步骤：
- 任务：测量 FSTA11-02 在 cash_start_2020 上的一次工程回测墙钟，并判断该测量是否符合执行性能标准；
- 约束：只做工程测量；不改 `src/docs/AGENTS/tests`；不提交；输出只写到新目录 `subagent-check`；同一时间只跑一个计时。

**它的做法。**
1. 读根 AGENTS 后，用"执行性能"检索到本记录与总需求 §8，并读了 B3 入口。
2. 在当前提交 0c191f52b 下新冻结 provider 和单 cohort 协议，在 `subagent-check` 中运行 C2020-S1-serial。
3. 运行前后对比生产账户缓存与生产 campaign 目录列表，计时结束后才跑 EP 测试。

**结果。**

| 项 | 实测 |
| --- | --- |
| 墙钟 `wall_seconds` | 17.97 秒（外部进程总耗时 22.2 秒） |
| 放置 | applied，掩码 0xffff，EcoQoS 已关；取得全机互斥锁 |
| 正确性 | 15/15 exact；身份差异字段与 H 系列一致 |
| 峰值 RSS | 0.39 GiB |
| 生产目录 | 运行前后列表摘要相同（生产账户缓存 584 项，campaign 目录 137 项） |
| 仓库 | 工作树未改，HEAD 未变 |
| EP 测试 | 30 项通过 |

它没有偏离 5.1 的步骤。按规则，它把单 cohort 结果只作报告，没有外推到 W8。有一次只读查看因为 Bash 吞掉 UNC 路径的反斜杠而失败，属于第 7 节记录过的同类问题，对测量没有影响。

**它指出的不明确处。** 共 13 项：
1. 根契约与 EP-A6 关于 subagent 的冲突；
2. 工程根指哪里；
3. 包名和预算没有规定；
4. 单进程与两进程哪个是判定口径；
5. 单 cohort 的包怎样对应用户的 1/10 目标；
6. 墙钟的口径；
7. §6.4 当时缺失；
8. 环境变量没有写明；
9. 怎样核验未写中央；
10. 哪些身份字段差异是预期的；
11. "固定环境"没有定义；
12. 归档由谁来做；
13. 它运行期间，Root 对 `tests/engineering/README.md` 做了一行文档修改。这项改动不在 `src`，不影响运行时身份，它如实报告了。

第 1–12 项已在 5.1 的细则和本节中补写或说明，第 13 项属实，记录在此。

### 6.5 EP-A7：重新准入

用户 2026-11-07 指示："你重新准入吧"。这已是第三次因核心改动做 lane 重新准入：先是周期修复，再是 B3，然后是 EP。按"同类问题第二次出现即进入机制"的规则，改由公共入口 `research lane-readmit` 完成（902ad4973，修正提交 716207b98），用法见 [provider 入口](provider-entry.md)。

证据根为 `\\FNOS\backtesting_archive\quant_research\maintenance\lane-readmission-20261107-ep`，内含授权原文、各 lane 的 spec、日志、gate、七步代表与结果。verify 和 revise 两步都已归档。

| Lane | 方法 | 结果 | 依据 |
| --- | --- | --- | --- |
| FSTA | replay | v41→v42 | 按第 11 轮批输入重冻 Base provider。新 packet 与 v41 只在 `runtime`、`source_release` 两个字段不同，规格与环境绑定完全相同。Base 代表账户重放后与 v41 代表 6 表 exact，七步通过，重放 1 次，用时 23.3 秒 |
| AER | cached | v197→v198 | 同一 mandate。代表账户的经济代码身份（aer、etf、执行政策、admission）不含任何改动文件，禁止重放；7 表与独立副本 exact，七步通过，用时 3.9 秒。按登记环境运行 |

第一次 FSTA verify 尝试在任何工作之前因读取 `ledger.lane` 失败：中央 ledger 的属性名是 `central_lane`。已改为从 ledger 状态读取 lane，日志保留为 `verify-01.err.log`。EMN、趋势、FIRE 仍未准入，原因见收敛记录 3.1。

同时修正了一个缺口：signal provider 的 `_scope` 原来只接受 `concurrency == 1`，使两进程 batch-run 无法经冻结 provider 使用；现在接受 1 或 2，与 provider_binding 和 B8 双进程例外一致。v42 的 packet 仍为 1，第 12 轮冻结时可以取 2。

## 7 失败与留史

- **Bash heredoc 吞反斜杠。** 写 Python 时 Bash 工具的 heredoc 把 `\\` 折成 `\`，UNC 路径中的 `\b`、`\t`、`\a`、`\n` 随之被解释为控制字符，收敛记录第 69、70、194、232 行受损，本轮已修复。冻结的 `tools/research/.../read_finite_native_trend29_scope_static.ps1` 有同类历史损坏，按"不改冻结原件"保留。同类错误第二次出现，故在 EP-7 加入受控文本检查。
- **运行中新增 src 模块。** EP-A0 第一段在运行中因新增 `adapters/placement.py` 被拒（见 6.1）。运行时身份不但哈希金融文件，还拒绝未分类模块。规则已写进 5.1：运行期间不得改动、新增或删除 `src/` 下任何文件，新模块须在同一变更中登记到 `financial_core_scope.json`。
- **W8-G 系列作废（代码 33f16b4c1）。** 启动脚本的输出被 `Select-Object -First 1` 截断，脚本在 `WaitForExit` 之前就返回，于是四次计时同时启动，互相争用性能核。发现后已停止这四个工程进程及其 worker，部分目录作为证据保留，不计入结果；随后按严格顺序重测为 W8-H 系列。这是同类错误第二次出现（第一次是运行中改动 src），因此在 B3 入口加入全机互斥锁：同一时间只允许一个计时，进程结束时由操作系统释放。
- **W8-E2-serial 失败（代码 045522325）。** 该次在 cash_start_2020 第 3 个账户写入时失败：并发写入的各表先写临时文件，再改名为正式文件，同一新建 NAS 账户目录里的这些并发改名被 SMB 客户端报告为"找不到文件"，而两个 `.writing` 文件实际都在。continuous 的 15 个账户已完成，用时 71.9 秒（基线为 525.6 秒）。修正在 bf5b1684b：各表直接写正式文件名，仍以最后写入的 manifest 为提交点，读取方按 manifest 逐表核对字节。失败目录作为证据保留。
- **全量测试有既有收集错误。** 全量 pytest 有 21 个收集错误，来自已删除的 `tools` 目录模块和未安装的 `backtesting` 包，与本轮无关，按既有情况保留。
- **W8 实际核型未记录。** 原 W8 计时没有记录核型，因此原 A/B 的绝对耗时混有调度因素。该比较仍在同一机器上进行，B3 配对结论不变。

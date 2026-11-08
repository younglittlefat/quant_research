# 执行性能：W8 调研、标准与实施记录（2026-11-07）

本记录是[总需求 §8](../research-signal-and-cohort-execution-requirements.md#8-ep执行性能标准)的依据和进度。标准本身以总需求为准，本文保留问题、调研过程、测量、结论、实施清单和验收证据。第 1–7 节是 W8 与 FSTA 的第一阶段；EMN、趋势、FIRE 的第二阶段（机器部分加速与框架融合）见第 8 节。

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

**旧冻结 provider 的 lane（EMN、趋势、FIRE、AER）。** execution_b3 只服务 signal runtime 的 FSTA 包。其他 lane 用 [legacy_cell_timing.py](../../tests/engineering/legacy_cell_timing.py)：
- 以该 lane 保存代表的 preparation（provider 与请求）定一个 cell；prepare 一次后按 campaign 的逐 item 账户作业重放全部账户，写入独立 NAS 工程根和空缓存，不写中央。旧 lane 的 adapter 都带数据 `context`，`run_campaign` 会把它当研究任务，因此入口按 campaign 的账户循环执行，并打开所测代码上 `run_campaign` 会打开的范围（EP-4 的事件日志与后台按序核验只在 EP 之后存在）。研究专用步骤在新旧代码上都不计入。
- 旧代码用 `git archive <commit> src` 取到 `D:\cleanup` 下，不建 worktree；`PYTHONPATH` 指向该 src，并核对结果中的 `code_root`。EP-1 之前的代码没有放置模块，由启动器设性能核掩码（0xFFFF），结果记为 `external_launcher_affinity`。
- 每条 lane 按旧、新、新、旧（AB/BA）严格逐个运行，环境用该 lane 登记的环境；与 execution_b3 共用全机互斥锁。之后用 `compare` 把新代码各账户与旧代码的同一账户逐表 exact 比较（按目标、费用、窗口匹配，账户地址可因改动文件不同）。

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
| EP-A7 | 通过（2026-11-07/08，见 6.5）。FSTA v41→v42（replay），AER v197→v198、EMN v70→v71、趋势 v90→v91（cached），FIRE v62→v63（rerun），五条 lane 的 CLI 预检均通过 |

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
| EMN | cached | v70→v71 | 先 restore：冻结 provider 读取的 9 个文件（在已删除的 `pilot-stock-20261008`、`history-scopes-20261006` 中）按 SHA 放回原路径，8 个取自 CAS，1 个 README 不在 CAS、取 main 中逐字节相同的副本。保存账户与独立副本从 CAS 按 manifest SHA 恢复。第一次 verify 因身份缺 `implementation_check` 被拒：该检查由原 campaign 计划形成，单独 prepare 不形成；改用 `carry_implementation_check`，其余身份字段全等，9 表 exact，七步通过，禁止重放，31.6 秒。版本早于环境 `process` 字段，本次 revise 补记 |
| 趋势 | cached | v90→v91 | 冻结 provider 需 `tools\research\all-lane-period-coverage-20261006` 在 `PYTHONPATH`。restore 两次共放回 5 个文件（`history-scopes-20261006`、`period-coverage-20261006`）；第二次缺失的 parquet 引用嵌在另一个结构中，`_missing_reference` 改为递归查找。身份全等（实施检查由 prepare 重新形成），8 表 exact，七步通过，禁止重放，7.1 秒。同样补记 `process` 字段 |
| FIRE | rerun | v62→v63 | 代表账户身份含已改的 `core/share_exchange_audit.py`，而旧冻结 provider 不能重冻，因此新增 `rerun` 方法（63ed8e172）。代表取 v62 技术续接的七步代表（账户 `7bb62f69…`，NAS 上 10 表），请求取该次续接写出的当前运行时请求（runtime、mandate 等于 v62）。restore 无需放回文件（EMN、趋势已恢复共用文件夹）。在当前代码上真实重放 1 次，身份只在 `share_exchange_audit.py` 一项不同，10 表与 v62 保存账表 exact，审计与七步通过，11.3 秒。该账户没有换股事件，换股路径的回归仍只由 EP-A3 的合成 fixture 覆盖 |

第一次 FSTA verify 尝试在任何工作之前因读取 `ledger.lane` 失败：中央 ledger 的属性名是 `central_lane`。已改为从 ledger 状态读取 lane，日志保留为 `verify-01.err.log`。

EMN、趋势、FIRE 的授权原文见证据根 `authorization-emn-trend-fire.json`：不改 mandate、门槛、计数、本金、cohort 和 Source，不续接也不结束 FIRE 的活动研究任务 FIRE79，不新建研究任务或派发。FIRE79（`research-57d530878e7d46c8849c0d64e6d5929c`）仍绑定旧版本，须另经明确授权的 continue 才能恢复。五条 lane 在各自登记环境下的 CLI 预检均已通过：FSTA v42、EMN v71、趋势 v91、AER v198、FIRE v63。

同时修正了一个缺口：signal provider 的 `_scope` 原来只接受 `concurrency == 1`，使两进程 batch-run 无法经冻结 provider 使用；现在接受 1 或 2，与 provider_binding 和 B8 双进程例外一致。v42 的 packet 仍为 1，第 12 轮冻结时可以取 2。

### 6.6 EMN、趋势、FIRE 的同负载计时（2026-11-08）

用户 2026-11-07 问：这三条 lane 是否还有研究回测耗时数据；优化之后，它们的回测是否也变快了。

**已有数据。** 普通研究轮的任务时钟已在 closeout 中归档，但它把 agent 的阅读、设计、复盘与回测混在一起，分不出回测本身的时间。例如 FIRE70–74 每轮任务墙钟为 4869–5955 秒，新算账户 105–131 个；EMN56 的 `candidate_execution` 共 7 段 336.8 秒。各轮本地任务日志大多随 worktree 删除。保留最完整的是已退役 3840 补录任务的计时日志，在 NAS `storage-nas-first-20261018\live-research-sessions` 下：

| Lane | 阶段 | 段数 | 平均墙钟 | 合计 |
| --- | --- | ---: | ---: | ---: |
| 趋势 | `period_campaign` | 1101 | 113.3 秒 | 34.6 小时 |
| EMN | `legacy_stock_period_campaign` | 384 | 133.6 秒 | 14.2 小时 |
| EMN | `period_campaign` | 296 | 28.2 秒 | 2.3 小时 |
| FIRE | `fire_historical_period_account` | 218 | 34.7 秒 | 2.1 小时 |

这些段包含研究专用步骤（计划、交付登记、Base 配对、中央写入、归档），运行时可能有多个 worker 并行，核型也没有记录，因此只作描述，不能与下表直接相比。

**同负载对比。** 工程根为 `\\FNOS\backtesting_archive\quant_research\tests\legacy-lane-timing-20261108`，入口与步骤见 5.1。整个根已用 `closeout archive-readback` 归档：2,144 个文件、47.3 MB，回读到 `D:\cleanup\legacy-lane-timing-20261108-readback`，逐个核对 bytes 与 SHA；回执为同目录的 `legacy-lane-timing-20261108-archive.json`（SHA c66eaffa…）。每条 lane 取保存代表所在的 cell：
- FIRE 是 2025 年 cell，21 个账户；
- EMN 是 2020 年 cell，10 个账户；
- 趋势是 2022 年 cell，9 个账户。

旧代码为 EP 之前的 15f8603c3（`git archive` 到 `D:\cleanup\ep-baseline-15f8603c3`），新代码为当前 main。两者都在性能核上运行（旧代码由启动器设掩码 0xFFFF，新代码自行放置），按 A1、B1、B2、A2 的顺序严格逐个运行，冷缓存。下表为两次平均：

| Lane | 旧墙钟 | 新墙钟 | 新/旧 | prepare 旧→新 | 回放与审计 旧→新 | 写入 旧→新 | 峰值 RSS |
| --- | ---: | ---: | ---: | --- | --- | --- | ---: |
| FIRE | 23.9 秒 | 14.1 秒 | 0.59 | 3.0→2.3 | 8.1→9.0 | 5.7→2.1 | 0.56 GiB |
| EMN | 36.7 秒 | 32.1 秒 | 0.875 | 21.1→20.2 | 9.9→10.4 | 2.4→0.9 | 2.2–2.4 GiB |
| 趋势 | 34.9 秒 | 31.6 秒 | 0.905 | 1.5→1.0 | 26.9→27.0 | 1.9→0.8 | 0.40–0.45 GiB |

新代码的回读在后台线程中与回放重叠（EP-4），所以分段相加不等于墙钟。正确性：
- 两个新代码运行都与对应的旧代码运行逐表 exact（FIRE 21/21、EMN 10/10、趋势 9/9）；
- FIRE 的 21 个账户还与生产保存账表（`Root-FIRE70-Source51-representative-Root-actual-20261014`）逐表 exact；
- EMN、趋势的生产代表各 1 个账户 exact，其余账户在生产中没有保存副本。
- 身份差异：FIRE 只差 `computation_files`（`share_exchange_audit.py`），与生产相比另有 5 个账户差研究专用的 `implementation_check`；EMN 与趋势新旧代码的身份完全相同。

**结论。**
- 这三条 lane 有提速，但远小于 FSTA。提速几乎都来自 EP-4 的账户写入与回读：写入快 2.5–2.8 倍，回读移到后台。另有 prepare 的少量节省（prepare 内的证据读取共用一条连接）。
- 账户回放本身没有变快；新代码的回放与审计分段还略长（FIRE 8.1→9.0 秒），因为后台回读线程与它同时运行。EP-2/EP-3 改的是 FSTA 权重引擎（`weight_account`、`weight_integrity`），这三条 lane 用的是现金账户、股票和 ETF 引擎；EMN 的 prepare（20 秒）也是旧冻结 provider 自己的代码，都未改动。
- 后续要再提速，应分别处理：趋势的账户回放（每账户约 3 秒）和 EMN 的 prepare。两者都在金融身份内，须另行设计，并重新准入。
- 不含核型因素：W8 测得能效核慢约 1.7 倍（第 3.4 节），EP-1 的放置对后台运行的这三条 lane 同样适用，但本次两臂都在性能核上，没有单独测量这部分。

## 7 失败与留史

- **Bash heredoc 吞反斜杠。** 写 Python 时 Bash 工具的 heredoc 把 `\\` 折成 `\`，UNC 路径中的 `\b`、`\t`、`\a`、`\n` 随之被解释为控制字符，收敛记录第 69、70、194、232 行受损，本轮已修复。冻结的 `tools/research/.../read_finite_native_trend29_scope_static.ps1` 有同类历史损坏，按"不改冻结原件"保留。同类错误第二次出现，故在 EP-7 加入受控文本检查。
- **运行中新增 src 模块。** EP-A0 第一段在运行中因新增 `adapters/placement.py` 被拒（见 6.1）。运行时身份不但哈希金融文件，还拒绝未分类模块。规则已写进 5.1：运行期间不得改动、新增或删除 `src/` 下任何文件，新模块须在同一变更中登记到 `financial_core_scope.json`。
- **W8-G 系列作废（代码 33f16b4c1）。** 启动脚本的输出被 `Select-Object -First 1` 截断，脚本在 `WaitForExit` 之前就返回，于是四次计时同时启动，互相争用性能核。发现后已停止这四个工程进程及其 worker，部分目录作为证据保留，不计入结果；随后按严格顺序重测为 W8-H 系列。这是同类错误第二次出现（第一次是运行中改动 src），因此在 B3 入口加入全机互斥锁：同一时间只允许一个计时，进程结束时由操作系统释放。
- **W8-E2-serial 失败（代码 045522325）。** 该次在 cash_start_2020 第 3 个账户写入时失败：并发写入的各表先写临时文件，再改名为正式文件，同一新建 NAS 账户目录里的这些并发改名被 SMB 客户端报告为"找不到文件"，而两个 `.writing` 文件实际都在。continuous 的 15 个账户已完成，用时 71.9 秒（基线为 525.6 秒）。修正在 bf5b1684b：各表直接写正式文件名，仍以最后写入的 manifest 为提交点，读取方按 manifest 逐表核对字节。失败目录作为证据保留。
- **全量测试有既有收集错误。** 全量 pytest 有 21 个收集错误，来自已删除的 `tools` 目录模块和未安装的 `backtesting` 包，与本轮无关，按既有情况保留。
- **PowerShell 变量不区分大小写（6.6）。** 首两次 FIRE 冒烟运行在同一命令里先用 `$T` 存工程根、再用 `$t` 存计时器，后者覆盖了前者，输出写进了仓库下的 `System.Diagnostics.Stopwatch\` 目录。已整体移到 `D:\cleanup\legacy-timing-smoke-misplaced-20261108`，不计入结果；启动脚本改用不重名的变量。另有一次 `git archive | tar` 在 PowerShell 管道中失败（管道按文本处理二进制流），改为先写归档文件再解包。
- **W8 实际核型未记录。** 原 W8 计时没有记录核型，因此原 A/B 的绝对耗时混有调度因素。该比较仍在同一机器上进行，B3 配对结论不变。
- **Bash heredoc 再次折叠反斜杠（8.2）。** 第二阶段调研中，用 Bash heredoc 写的一次 Python 字符串替换因 `\\` 被折成 `\` 而没有匹配，scratch 脚本未被修改，随后改用编辑工具。这次没有写入仓库或证据，受控文本检查（EP-7）仍是对仓库文件的防线。
- **启动脚本又接到了 `Select-Object -First 1`（8.2）。** 三次 cProfile 运行的批命令把启动脚本接到了 `Select-Object -First 1`，与 W8-G 的做法相同。该脚本在 `WaitForExit` 之后才输出，三个 profile 文件的时间戳为 07:13、07:14、07:15，确为先后运行，B3 互斥锁也会拒绝并发。结果有效，但这种写法以后不再使用。
- **行尾被整文件改写（8.11）。** 仓库按 `.gitattributes` 逐字节保存文件（冻结身份按字节哈希），部分 src 文件在 HEAD 中逐行混用 LF 与 CRLF。编辑工具和脚本写回把整文件统一成一种行尾，使 `runner.py` 等出现上千行差异。已按 HEAD 逐行恢复：未改动的行保留原字节，新行取该文件在 HEAD 中占多数的行尾；之后每次改动都先核对再继续。
- **第一版现金账户几乎没有变快（8.11）。** 第一版只移出数量为零的批次。FIRE 每日小额补仓，旧批次很少卖空，回放与审计仍为 9.3 秒（改前 9.0 秒）。改为在每处增减批次时维护各代码的数量合计后降到约 4.7 秒。
- **第一版趋势引擎反而变慢（8.11）。** 趋势 provider 的报价表是 16.2 万行、33 列的全史，第一版每次回放和审计都把整张表转成字典，单 cell 从 31.6 秒变成 60.5 秒。改为只转换账户会话的行和引擎读取的 10 个字段。
- **试验 worker 的规格被拆散（8.11）。** `AccountWorkers` 用 `tuple(spec)` 包装规格，把"角色→规格"的映射变成了角色名的元组，worker 准备时报错。全量测试中 continuity、交付与复盘相关的 34 个用例因此失败；修正后这些文件的 96 个用例全部通过。
- **旧代码副本不见了（8.12）。** 6.6 用过的 `D:\cleanup\ep-baseline-15f8603c3` 及同目录其他产物在本次计时前已不在（不是本会话移动的），第一批计时中旧代码的各次运行因此立即失败。已从 git 对象按字节重新取出 15f8603c3 的 src（`runner.py` 的 SHA 与 git 一致）。
- **第一批计时作废（8.12）。** 第一批计时中，EMN 的 2 进程与 8 进程臂在 worker 准备时被 Job Object 上限拦下（`MemoryError`）：计划按父进程 prepare 之后的内存估计 worker，而 worker 准备过程中的峰值更高。内存守护按设计报错，没有拖慢机器。改为按父进程的峰值估计（a1d13c65a）后整批重跑。
- **连续准入缺机制（8.12）。** 上一次准入后，FSTA 的生效 Base provider 是重冻产物，没有冻结计划持有它；FIRE 与 EMN 的生效代表也不是准备中的原始 Base 账户，`lane-readmit` 因此拒绝第二次 replay 和 rerun。另外 EMN 的代表带有原 campaign 形成的实施检查，rerun 没有沿用选项。三处都在 `continuity/lane_readmission.py`（pipeline 模块，不改 runtime）补齐，并加了测试（d942c3145、4d3eff530、361cc2dfb）。
- **再次用 Bash heredoc 写含 UNC 路径的文件（8.12）。** 一次 revise 输入因 `\\fnos` 被折成 `\fnos` 没有写出；之后的规格、校验与 revise 输入都改由脚本文件生成。

## 8 第二阶段：EMN、趋势、FIRE 的机器部分加速与框架融合（2026-11-08）

### 8.1 问题与目标

用户 2026-11-08 先问这三条 lane 的研究能否再快 10 倍。调研后范围限定为机器部分，即 prepare、目标预检、账户回放与审计、写入与回读、评估；agent 的阅读、设计、复盘和等待不在本节范围。用户随后要求把加速融合进框架：其他 agent 研究时照常调用公共入口，就能享受收益。同日用户采纳本节方案。

约束：
- 只做等价加速，运算顺序、核验内容、阈值和金融语义不变。改动金融文件的每一步都以旧实现为 oracle 做到 exact，并经重新准入后才用于正式研究。
- 冻结 provider 和历史轮次按原 SHA 复现，不改冻结原件；只有新的 provider 版本才绑定新引擎。
- 不新增 `tools/research` 脚本，可复用逻辑放入现有 `src` 分层。
- 单 Root，不开 subagent。

### 8.2 调研流程

全部在工程模式下进行，不写中央，不写生产缓存。
1. **归档轮次分段。** 从 NAS 对象库取 FIRE74、FIRE78、EMN56、趋势60、趋势61 的 artifact bundle，读其中 timing 的 `attempts.csv`。把机器阶段（账户、prepare、目标预检、评估）的时间区间取并集，与轮次总时长相比。
2. **剖析三个 cell。** 在当前代码、各 lane 登记环境和性能核上，对 6.6 的三个 cell 各跑一次 cProfile。工程根为 `\\FNOS\backtesting_archive\quant_research\tests\legacy-lane-profile-20261108`。
3. **并行探针。** 把同一 cell 的账户按序号拆给 K 个进程，每个进程经公共 prepare 各自准备。记录总墙钟和全部进程的进程树峰值 RSS，每个账户与 6.6 的串行 B1 逐表比较。工程根为 `\\FNOS\backtesting_archive\quant_research\tests\legacy-lane-parallel-20261108`；探针脚本只在 scratch，未进仓库。
4. **读代码。** 账户执行路径、现有并行机制、EP-7 闸门的覆盖范围，以及各引擎所在位置。

### 8.3 测量

**一轮研究里机器工作的占比。** 以下都是 EP 之前的代码，核型未记录。各轮的机器阶段都串行运行，区间并集等于逐段之和。

| 轮次 | 轮次时长 | 机器工作 | 占比 | 主要机器阶段 |
| --- | ---: | ---: | ---: | --- |
| FIRE74 | 5506 秒 | 388 秒 | 7.1% | 账户 195 秒、prepare 110 秒、目标预检 83 秒 |
| FIRE78 | 8881 秒 | 536 秒 | 6.0% | 账户 211 秒、目标预检 191 秒、prepare 135 秒 |
| EMN56 | 3165 秒 | 435 秒 | 13.7% | prepare 290 秒、账户 116 秒 |
| 趋势60 | 2992 秒 | 1745 秒 | 58.3% | 账户 1086 秒（106 个，每个约 10 秒）、评估 580 秒 |
| 趋势61 | 4101 秒 | 1801 秒 | 43.9% | 账户 1119 秒（109 个）、评估 593 秒 |

其余时间是 agent 的工作。以 FIRE74 为例：读历史与来源 1666 秒，5 次复盘约 1890 秒，等待上一级决定约 270 秒，收尾准备 258 秒。

**热点（cProfile，当前代码）。**

| Lane | 位置 | 内容 | 份量 |
| --- | --- | --- | --- |
| 趋势 | `tools/trend_account.py`（冻结 provider 按 SHA 绑定，在 `src` 之外） | 每日每持仓 `rows.loc`、审计里 `source.loc[(day, s)]` 等标量 pandas 访问 | 约 30% |
| 趋势 | 同上，`replay` | 每个账户把全部行情 `groupby('trade_date')` 后再 `set_index`，结果与账户无关 | 每账户约 1 秒 |
| 趋势 | `tools/trend_provider.py` 的 `replay` 与引擎 `replay` 末尾 | 同一审计每账户在 cell 内跑两次；研究轮的评估进程再跑第三次 | 审计约占 cell 的 37%；评估约每账户 5.5 秒 |
| FIRE、EMN | `markets/cash_account.py`，`replay` | 每天三次对"曾经持有过的所有代码"的全部批次求和；每笔订单再数一遍持仓槽位；每账户复制全部公司行动 | FIRE 回放的 60–75% |
| EMN | `markets/execution_policy.py`，`merge_execution_policy_history` | 每次成交后重建整段执行历史 | EMN 回放约 1/3 |
| EMN | `adapters/market_inputs.py`，`stock_actions` 与 `load_stock_market` | 分红事件逐组 pandas 循环，7 个字段透视；同一快照每次结果相同 | prepare 约 20 秒中的绝大部分 |

**并行探针。** 每次都是全部账户与串行 B1 逐表 exact（趋势 9/9，FIRE 21/21）。

| Cell | 串行（6.6 新代码均值） | K=3 | 最大 K |
| --- | ---: | --- | --- |
| 趋势（9 个账户） | 31.6 秒 | 13.6 秒，峰值 1.15 GiB | K=9：9.2 秒，3.14 GiB |
| FIRE（21 个账户） | 14.1 秒 | 8.0 秒，峰值 1.77 GiB | K=7：6.8 秒，4.03 GiB，超出 4 GiB |

每个 worker 的 prepare 为 1.6–2.2 秒（趋势）和 2.9–3.0 秒（FIRE）。K=9 时趋势每个 worker 只算一个账户，但用时约 6 秒，串行时约 3 秒：8 个性能核的超线程同核争用。EMN 单进程峰值已有 2.2–2.4 GiB，未测并行。

### 8.4 结论

- **整轮不能靠机器加速快 10 倍。** 机器占比 6–14% 时（FIRE、EMN），机器无限快整轮也只快 1.06–1.16 倍；趋势占 44–58%，上限 1.8–2.4 倍。整轮的大头是 agent 工作，不在本节范围。
- **W8 的收益没有传到这三条 lane，也不会自动传给新 lane。** 原因有四：
  - 账户执行有三条路径：`runner._run_campaign`、`continuity/execution` 的 `compute` 与 `evaluate`、signal runtime 的 workflow，最后都经 `execute_account`；
  - 并行只有 FSTA 路径有，`AccountWorkers` 写死 2 个进程，且只在单个 item 内并行；
  - EP-7 的 HOT AST 清单和性能门只覆盖 `weight_account`、`weight_integrity`；
  - 趋势引擎在 `tools`，`src` 的规则管不到。
- **只靠并行，单 cell 快 2–3.4 倍。** 受重复 prepare、超线程争用和每进程 0.4–0.6 GiB 内存限制；EMN 在 4 GiB 内只能 1 个进程。
- **预估（未做原型）：**
  - 趋势：算法约 3–4 倍，乘单个 trial 内（21–24 个账户）的并行约 3 倍，可到 10 倍左右；
  - FIRE：回放约 3 倍，但每进程固定开销约 3–5 秒，要在单个 campaign 的 16–31 个账户上摊薄才接近 10 倍；
  - EMN：取决于 prepare 提速；EMN 每个进程只有 8–11 个账户，并行收益有限。
- GPU 与共享内存仍不适用，理由同第 4 节。

### 8.5 方案

原则：性能由公共入口和准入闸门保证，不靠 agent 自觉。agent 照常调用研究命令，默认走快路径；慢引擎过不了准入。方案按 8.10 的复核做过简化，只做收益确定的部分。

| 层 | 位置 | 内容 |
| --- | --- | --- |
| 账户并行（EP-8） | `runner.py` 现有的 `AccountWorkers` 与 `compute_accounts_parallel`；调用方为 `runner._run_campaign`、`continuity/execution` 的 `compute` 与 `evaluate`、`quant_research_signal_runtime/workflow.py` | 把现有机制从写死 2 个进程推广到按 8.6 选定的 N 个，并在 `compute` 和 `evaluate` 中也使用。并行范围是单个 campaign 或 trial 内的账户（每个 16–31 个，EMN 为 8–11 个），不跨 trial 合批。每个 worker 经公共 prepare 只准备一次，EP-1 放置和 EP-4 后台回读照旧。结果与进程数无关，进程数写入回执。只改管道，不改金融语义 |
| 引擎（EP-2、EP-3 推广） | `markets/cash_account.py`、`markets/execution_policy.py`、`adapters/market_inputs.py`；新建 `markets/trend_account.py` 和 `lanes` 下的新趋势 provider；`tools/trend_account.py` 原样保留作 oracle | 持仓数量与执行历史增量维护；趋势去掉标量 pandas，与账户无关的按日行情索引按 EP-2 只算一次；同一进程对同一账表的重复审计去掉，评估进程的跨进程审计保留并提速；EMN 的 `stock_actions` 与透视改为数组算法，进程内沿用现有的 `Context._shared` |
| 强制（EP-9） | `tests/test_execution_performance.py`；provider 准入（`contracts.verify_provider`） | 重写的引擎文件直接加入现有 HOT 清单；每个重写的引擎沿用现有做法，设"相对 oracle 至少快若干倍"的性能门；准入加一条规则：新研究 provider 的账户引擎代码必须在 `src` 下；一个测试断言 `execute_account` 只经账户并行入口调用 |
| 回执（EP-10） | `adapters/research_efficiency.py` | 在已有的 overview 中加入机器占比、每账户耗时和进程数 |

对 agent 的文档只做路由：AGENTS 已指向总需求 §8，研究 skill 只需补两条——走标准入口；新引擎只写在 `src/markets` 并带 oracle。

### 8.6 进程数策略（2026-11-08 用户采纳）

现行 EP-5：进程数受性能核数、4 GiB 预算和 B8 裁决约束；B8 例外只覆盖 2 个进程。机器为 8 个性能核（16 个逻辑处理器）、32 GB 内存。

用户问：核数能否不写死而按数据量决定，还是写死更多核、再设内存上限以免拖垮系统。采纳的规则是：写死的只是上限，实际进程数按实测决定；操作系统级内存上限只作安全网，不作调度手段。
1. **硬上限。** 物理性能核数 8；内存预算取合同上限与启动时可用物理内存一定比例中的较小者。
2. **上限内按运行内实测选。** 每次运行先起 1 个 worker，量出它 prepare 后的实际内存，再定进程数 = min(性能核上限, 待算账户数, ⌊(内存预算 − 父进程) / 该 worker 峰值⌋)，并剔除分到的计算量不明显大于其 prepare 的进程。不维护历史实测库。
3. **安全网。** 只设一道：Job Object 上限略高于按实测预留的内存，触发说明估算有误，立即报错，不让系统换页拖慢。
4. **正确性与计时。** 账户相互独立且内容寻址，结果与进程数无关；每次的进程数写入回执；计时对照的两臂固定相同进程数。

不按数据量定，因为数据量是很差的代理：EMN 行情不大，单进程峰值却有 2.2–2.4 GiB，来自透视与临时副本；趋势与 FIRE 数据量相近，每账户耗时却差几倍，差别在引擎。

不靠内存上限来调度，原因有二：
- 撞上限就是失败。Job Object 限额会让 worker 在账户中途分配失败，而现行并行实现中任一账户失败都会停掉整批；不设限额则系统大量换页，同机其他项目一起变慢。
- 多开核收益很快饱和。8.3 的探针中，趋势 K=3 时每账户已从约 3 秒升到约 3.8 秒（全核睿频下降、内存带宽争用），K=9 时约 6 秒（超线程同核争用）；FIRE 从 K=3 的 8.0 秒到 K=7 的 6.8 秒几乎不再变快，因为每个进程固定要 prepare 约 3 秒，而每个账户只要约 0.4 秒。能效核慢约 1.7 倍，EP-1 不使用它们。

按 8.3 的实测估算（须在一轮规模负载上确认）：

| Lane | 单 worker 峰值 | 4 GiB 预算下 | 8 GiB 预算下 |
| --- | ---: | ---: | ---: |
| 趋势 | 约 0.35 GiB | 约 8 个（受核数限制） | 8 个（受核数限制） |
| FIRE | 约 0.58 GiB | 约 6 个 | 8 个（受核数限制） |
| EMN | 约 2.3 GiB | 1 个 | 约 3 个 |

EMN 不为并行做内存瘦身（8.10），按 1–2 个进程运行。

**待裁决。** 4 GiB 是当初为了不影响其他工作而定的合同值，不是物理限制；B8 例外只覆盖 2 个进程。第 1 步拿到一轮规模的实测内存后，由用户裁决是否放宽预算、允许多于 2 个进程。裁决之前，调度层按 2 个进程实现。

### 8.7 落地顺序

1. 账户并行推广到 N 个进程，并覆盖 `compute` 与 `evaluate`：所有 lane 受益，只改管道；多于 2 个进程以 8.6 的裁决为准。
2. 趋势引擎收进 `src`，去掉同进程重复审计：趋势的机器占比最大。
3. `cash_account` 与执行历史改为增量（FIRE、EMN，另有国债参考）。
4. EMN 的 prepare 改为数组算法。

每一步的闸门（HOT 清单、相对 oracle 的性能门、准入规则）和回执字段随该步一起落地，不放到最后补。每一步都提交、冻结工程 provider、在固定负载上实测并做 exact 比较；影响金融身份的 lane 随后重新准入。

### 8.8 验收

| 验收 | 判据 |
| --- | --- |
| EP-B1 | 先冻结负载再看结果：L1 为 6.6 的三个 cell；L2 为每条 lane 一轮规模（约 100 个账户以上）的冻结负载，清单在第 1 步看任何结果之前冻结 |
| EP-B2 | 机器部分墙钟在 L2 上不超过旧代码（15f8603c3，性能核）A 的 1/10，越低越好；L1 另列。未达标按 W8 的做法继续优化，不放宽阈值、不换负载 |
| EP-B3 | 全部账户的账表与审计和旧代码 exact，有生产保存账表的也 exact；换股、分红、拆股、取现、退市、空账本 fixture 与 oracle exact |
| EP-B4 | 峰值进程树 RSS 在 8.6 确定的预算内 |
| EP-B5 | 闸门测试通过：重写引擎在 HOT 清单中且 AST 规则通过；各重写引擎相对 oracle 的性能门通过；账户引擎不在 `src` 下的新 provider 准入被拒；`execute_account` 只经账户并行入口调用 |
| EP-B6 | 收尾回执的 overview 包含机器占比、每账户耗时和进程数，有测试覆盖 |
| EP-B7 | 金融身份变化的 lane 经 `research lane-readmit` 重新准入后才用于正式研究；冻结 provider 与历史轮次按原 SHA 复现不变 |

### 8.9 进度

2026-11-08：调研完成，方案经用户采纳；进程数策略同日采纳（8.6）；同日按 8.10 复核简化，用户采纳。同日用户要求全部做完：四步与闸门、回执已实施（bed13ceeb、a1d13c65a），五条 lane 重新准入（FSTA v43、AER v199、EMN v72、趋势 v92、FIRE v64），结果见 8.12。EP-B2 未达标；多于 2 个进程的 B8 裁决与趋势新引擎进入研究，均待用户决定。

### 8.10 过度设计复核（2026-11-08 用户采纳）

用户要求回头检查方案是否过度设计。依据之一是归档轮次中每个进程（一个 campaign 或 trial）新算的账户数：FIRE74 为 16–31 个，趋势61 为 21–24 个，EMN56 为 8–11 个；EMN56 共 290 秒的 prepare 分布在 19 个进程中，最多的每个约 24 秒。复核删去或缩小了以下七处：

| # | 原设计 | 问题 | 改为 |
| --- | --- | --- | --- |
| 1 | prepare 结果序列化为工件存 NAS，跨进程、跨轮次复用 | 只有 EMN 的 prepare 慢；要多维护序列化格式、SHA 核验、失效与存储生命周期 | `stock_actions` 与透视改为数组算法，进程内沿用 `Context._shared`；改完 prepare 仍占大头时再议 |
| 2 | 一轮内跨 trial 合批 | 每个 trial 已够 6–8 个 worker；trial 由 agent 在不同时间冻结，可合的很少，却要改研究控制器的派发 | 只在单个 campaign 或 trial 内并行 |
| 3 | 新建一层"唯一账户执行器"并拒绝串行旁路 | 现有 `AccountWorkers` 与 `compute_accounts_parallel` 已可用，只是写死 2 个进程 | 推广现有机制，在 `compute` 和 `evaluate` 中使用；用一个测试断言 `execute_account` 只有这一处调用点 |
| 4 | 引擎注册表、由注册表生成 AST 清单、每引擎"每账户日"性能门 | 引擎只有约 4 个；绝对秒数的门依赖机器，容易误报 | 直接加入现有 HOT 清单；相对 oracle 的性能门；准入规则"账户引擎代码必须在 `src` 下" |
| 5 | 按 lane 维护基线，退化超阈值自动标出 | 尚未出现退化问题，基线与噪声阈值本身是一套机制 | 只在已有 overview 中加机器占比、每账户耗时和进程数 |
| 6 | 进程数按内容指纹查历史实测，另设软阈值停派发 | 运行开头量一个 worker 只要几秒；按实测预留后软阈值与硬上限重复 | 硬上限、运行内实测一个 worker、Job Object 硬上限 |
| 7 | 为让 EMN 并行而做内存瘦身 | EMN 一轮的账户回放约 116 秒（约占整轮 4%），prepare 有 290 秒 | 不做瘦身；EMN 只做 prepare 提速与 `cash_account` 修正，跑 1–2 个进程 |

保留不变的部分：趋势引擎收进 `src` 并以旧文件作 oracle；`cash_account` 增量记账；去掉同进程重复审计，评估进程的审计保留并提速；账户级 N 进程并行覆盖三条路径；性能核与内存硬上限；与 oracle exact 后重新准入。预期收益基本不变，删去的部分都落在收益很小的地方。

### 8.11 实施（2026-11-08）

用户要求"直接把全部步骤做完，一次性告诉我所有结论"。四步全部实施，闸门与回执随步落地；每处改动都以旧实现为 oracle 做 exact 比较。

| 步骤 | 位置 | 内容 |
| --- | --- | --- |
| 1 账户并行（EP-8） | `runner.py`、`continuity/execution.py`、`adapters/placement.py` | `AccountWorkers` 接受 2–16 个进程；`start=False` 时 worker 在提交首批账户时才产生，进程数在父进程 prepare 之后按 8.6 计算；worker 共享一个 Job Object 内存上限。`compute_accounts_parallel` 按计划进程数派发，并接受"角色→adapter"映射。公开 prepare 在 adapter 上记下 `prepare_spec`，`run_campaign` 对这类 adapter 默认启用 worker；`continuity/execution.compute` 对试验的全部角色账户同样并行。研究路径的允许进程数仍为 2（`ACCOUNT_PROCESSES_ALLOWED`），多于 2 待用户裁决 |
| 2 趋势引擎（EP-2/EP-3） | 新建 `markets/trend_account.py`（登记为整文件身份）；oracle 为 `tools/trend_account.py` | 报价改为按日字典，只转换账户会话与引擎读取的 10 个字段；每日只访问能作用于当日的公司行动，原顺序不变；审计的按日分组改为一次遍历 |
| 3 现金账户（EP-3） | `markets/cash_account.py` | 账本类 `_Books` 维护每个代码的数量合计与正持仓集合，按首次使用顺序给出持仓；清空的批次移出账本；持仓槽位直接计数；公司行动只复制落在账户窗口内的（同 id 仍取最后一行）；执行历史改为增量类 `ExecutionPolicyHistory`。该类放在 `cash_account.py`，使 `execution_policy.py` 保持原字节，AER 的计算身份不变 |
| 4 EMN prepare（EP-3） | `adapters/market_inputs.py` | `stock_actions` 用分组 `nunique`/`first` 一次算出逐组的"不同非缺失值个数"和"首个非缺失值"；七个报价网格按位置填充 |
| 闸门（EP-9） | `tests/test_execution_performance.py`、`tests/test_execution_performance_lanes.py` | HOT 清单加入三处引擎；相对 oracle 的性能门（现金账户 ≥1.5 倍、趋势 ≥3 倍、`stock_actions` ≥3 倍）；`tools` 下不得新增账户引擎（现有 4 个冻结）；`execute_account` 的调用点冻结为 4 处 |
| 回执（EP-10） | `adapters/research_efficiency.py` | overview 增加 `machine_seconds`、`machine_fraction`、`account_seconds`、`seconds_per_new_account`、`account_processes` |

与 8.5–8.8 的偏差（实施时发现，均在看新代码计时结果之前确定）：
- **进程数的内存估计用父进程，不另开试探 worker。** worker 重复的是同一个公开 prepare，父进程 prepare 之后的内存（工作集与提交内存取大）就是每个 worker 的估计，比试探 worker 少一次 prepare 的等待；EMN 这类单进程已近预算的 lane 也不会先多占一份内存。8.6 的"剔除分到的计算量不明显大于其 prepare 的进程"未实现：首个账户算完之前不知道每账户耗时，而 8.3 的探针中每个 worker 只分到一个账户时仍有收益。
- **评估进程（`evaluate`）的重审计仍串行。** 计划中的账户并行只覆盖到 `compute`；`evaluate` 逐账户读回并用固定 Base 审计器重审计，需要另一种 worker 任务，留待后续。
- **"新 provider 的账户引擎必须在 src 下"改为仓库闸门。** 历史 provider 按 SHA 绑定 `tools` 下 4 个引擎文件的 13 个历史版本，在运行时拒绝会使历史重放失败；因此改为测试：`tools` 下不得出现新的账户引擎模块（同时定义 `replay` 与 `audit`）。
- **趋势引擎尚未进入研究路径。** 趋势 lane 的冻结桥接（`tools/trend_provider.py`）和执行准入门按 SHA 绑定 `tools/trend_account.py`，桥接本身也冻结（同一审计每账户跑两次即在桥接中）。新引擎要用于正式研究，须以新引擎作执行准入、发布新的 provider 版本并 revise 该 lane，这改动 lane 的执行绑定，须用户另行决定。本次只在工程计时中替换引擎对象测其收益（8.12 的 S 臂），账户身份仍写冻结引擎，这些账本不作研究证据。
- **L2 未建立。** 现有冻结准备每份只对应一个 cell：趋势的代表 provider 断言 T42-12/cash_start_2022，FIRE 与 EMN 的配置绑定各自的 cell 目录；同一 cell 重复运行会命中内容寻址缓存。8.10 简化后并行只在单个 campaign 内，一个 cell 正是一个 campaign，研究轮是若干 cell 依次运行，所以 L1 的单 cell 比值就是研究轮中账户部分的比值。整轮的推算见 8.12 表 5，属推算而非实测。
- **基线重测。** 计时开始时机器上另一项目（`mxd_yolo3` 环境的 Python 进程）持续占用约 4–5 个核，不受本项目控制，也未干预。为使比较公平，旧代码 A 与当前 main M 在同一批次中与新代码交替重测，两轮顺序相反；6.6 的前一日数字只作参考。

### 8.12 结果（2026-11-08）

**条件。**
- 负载为 L1 的三个 cell，用 [legacy_cell_timing.py](../../tests/engineering/legacy_cell_timing.py) 运行：冷缓存、性能核、严格逐个。各臂在同一批次中交替运行两轮，第二轮倒序。
- 各臂：
  - A 为旧代码 15f8603c3；
  - M 为当前 main cd6979560；
  - F1、F2、F8 为新代码 a1d13c65a，分别允许 1 个、2 个（研究现行上限）和最多 8 个进程，F8 的实际进程数由 8.6 的计划决定；
  - S1、S8 为趋势的工程替换臂，引擎换成 `markets/trend_account.py`。
- 工程根为 `\\FNOS\backtesting_archive\quant_research\tests\legacy-lane-ep2-20261108\run2`。第一批（代码 bed13ceeb）作废：旧代码副本已不在 `D:\cleanup`，EMN 的并行臂因内存估计错误失败（见第 7 节）。
- 整个批次中另一项目持续占用约 4–5 个核，所以今天的绝对耗时高于 6.6（例如 FIRE 的 A 今天 38.9 秒，前一日 23.9 秒）。各臂在同一负载下交替运行，比值可比。

**表 1　主结果（两次均值）**

| Lane | 账户 | A | M | F1 | F2 | F8 | 最好/A | 最好/M | 进程（F2/F8） | 最好臂峰值 RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| FIRE | 21 | 38.85 秒 | 20.06 秒 | 11.57 秒 | 10.62 秒 | 13.94 秒 | 0.274（F2） | 0.530 | 2 / 7 | 1.12 GiB |
| EMN | 10 | 55.00 秒 | 39.35 秒 | 13.18 秒 | 13.70 秒 | 13.74 秒 | 0.240（F1） | 0.335 | 1 / 1（内存所限） | 2.12 GiB |
| 趋势，冻结引擎 | 9 | 52.20 秒 | 39.32 秒 | 38.54 秒 | 30.00 秒 | 27.07 秒 | 0.519（F8） | 0.688 | 2 / 3 | 1.19 GiB |
| 趋势，src 引擎（工程） | 9 | 52.20 秒 | 39.32 秒 | S1 12.93 秒 | — | S8 12.28 秒 | 0.235（S8） | 0.312 | — / 3 | 0.94 GiB |

**表 2　逐步增量。** 正式批次只计了最终代码，没有逐步分别计时。开发中的同日冒烟（不计入结论）中，FIRE 单进程依次为：当前 main 14.1 秒 → 运行合计 12.4 秒 → 账本类 10.9 秒。

**表 3　分段（秒，A → 最好臂）**

| Lane | prepare | 回放与审计 | 写入 | 回读（后台） |
| --- | --- | --- | --- | --- |
| FIRE（F2） | 4.6 → 2.5 | 13.4 → 并行 3.7 | 9.5 → 2.6 | 10.6 → 2.6 |
| EMN（F1） | 31.3 → 5.5 | 14.4 → 5.8 | 3.4 → 1.5 | 3.7 → 6.1 |
| 趋势（F8） | 2.0 → 1.4 | 40.6 → 并行 20.2 | 2.8 → 0.9 | 3.0 → 0.9 |
| 趋势（S8，工程） | 2.0 → 1.3 | 40.6 → 并行 6.1 | 2.8 → 1.0 | 3.0 → 1.0 |

**正确性。**
- 每一臂的每一次运行都与当天旧代码 A 的账表逐表 exact：FIRE 21/21、EMN 10/10、趋势 9/9。
- FIRE 的 21 个账户还与生产保存账表 exact；EMN 与趋势的生产代表各 1 个账户 exact。
- 身份差异只有 `computation_files`（FIRE、EMN）；趋势没有差异。

**表 4　重新准入（证据根 `\\fnos\backtesting_archive\quant_research\maintenance\lane-readmission-20261108-ep2`）**

| Lane | 版本 | 方法 | 结果 |
| --- | --- | --- | --- |
| FSTA | v42 → v43 | replay | Base provider 按原批输入重冻，packet 只差 runtime、source_release 与 specifications 的代码绑定；Base 账户重放与上次代表 exact |
| AER | v198 → v199 | cached | 7 张表 exact，不重放 |
| EMN | v71 → v72 | rerun | 身份只差 `adapters/market_inputs.py`、`markets/cash_account.py`；沿用原 campaign 形成的实施检查；各表与 v71 账表 exact |
| 趋势 | v91 → v92 | cached | 8 张表 exact，不重放 |
| FIRE | v63 → v64 | rerun | 身份只差 `adapters/market_inputs.py`、`markets/cash_account.py`；各表与 v63 账表 exact |

五条 lane 在各自登记环境下预检通过。FIRE79 仍绑定 v62，未续接。为完成这次准入，`lane-readmit` 补了三处机制：连续 replay、连续 rerun，以及 rerun 沿用原 campaign 形成的实施检查（[provider-entry](provider-entry.md)）。

**表 5　研究轮推算（推算，不是实测）。** 假定 agent 的时间不变，归档轮次的机器时间乘以表 1 中研究可用臂的比值：FIRE、EMN 取 F2，趋势取 F2；趋势另列 src 引擎（S8）。

| 轮次 | 原时长 | 原机器时间 | 推算时长 | 整轮比值 |
| --- | ---: | ---: | ---: | ---: |
| FIRE74 | 5506 秒 | 388 秒 | 5224 秒 | 0.949 |
| FIRE78 | 8881 秒 | 536 秒 | 8492 秒 | 0.956 |
| EMN56 | 3165 秒 | 435 秒 | 2838 秒 | 0.897 |
| 趋势60 | 2992 秒 | 1745 秒 | 2250 秒（S8：1657 秒） | 0.752（S8：0.554） |
| 趋势61 | 4101 秒 | 1801 秒 | 3336 秒（S8：2723 秒） | 0.813（S8：0.664） |

**验收。**

| 验收 | 结论 |
| --- | --- |
| EP-B1 | L1 冻结同 6.6；L2 未建立，理由见 8.11 |
| EP-B2 | **未达标。** 按研究现行的 2 进程（F2），机器部分是 A 的 0.274（FIRE）、0.249（EMN）、0.575（趋势），即约 3.6 倍、4.0 倍、1.7 倍。实测最好：EMN 单进程 0.240；趋势 3 进程 0.519，须先裁决多于 2 进程；趋势换 src 引擎为 0.235（约 4.3 倍），尚未进入研究路径 |
| EP-B3 | 通过：全部账户 exact；cash、趋势与 stock_actions 的 fixture 与 oracle exact |
| EP-B4 | 通过：最高峰值 3.85 GiB（FIRE F8，7 个进程），在 4 GiB 内；内存守护在每次并行运行中均为 applied |
| EP-B5 | 通过：HOT 清单与 AST 规则、三处相对性能门、`tools` 引擎冻结、账户回放入口冻结 |
| EP-B6 | 通过：overview 的机器占比等字段有测试 |
| EP-B7 | 通过：五条 lane 重新准入并预检通过；冻结 provider 与历史轮次未改 |

**为什么没到 10 倍，剩下的手段。**
- **每个 cell 的固定开销。** FIRE 的 prepare 2.5–3.3 秒、21 个账户写 NAS 2.6 秒，另有进程启动与退出约 1–2 秒，已占 F2 的大半。多开进程每个都要再 prepare 一次：F8（7 个进程）为 13.9 秒，反而慢于 F2 的 10.6 秒。所以裁决多于 2 个进程，对 FIRE 和 EMN 没有收益，对趋势只有约 10%（F8 0.519 对 F2 0.575）。
- **EMN** 的 prepare 仍有 5.5 秒，峰值 2.1 GiB 使它在 4 GiB 内只能单进程。
- **趋势**的大头在冻结引擎。新引擎已与 oracle exact，单 cell 可到 0.235，但趋势 lane 的执行准入门和冻结桥接按 SHA 绑定旧引擎。要用于研究，须以新引擎作执行准入、发布新 provider 版本并 revise，这须用户决定。
- **研究轮的评估进程（`evaluate`）重审计仍串行**，趋势一轮约 580 秒。
- 再往下的候选：worker 自己写账户，使 NAS 写入并行；prepare 结果在一轮内跨进程复用（8.10 删去的 NAS 工件，实测证明 prepare 已成主要固定开销，可以重新考虑）。

**证据归档。** 四个根都用 `closeout archive-readback` 归档并逐个核对 bytes 与 SHA 回读到 `D:\cleanup\ep2-readback-20261108`：
- 计时根：9159 个文件、185.3 MB，回执 `legacy-lane-ep2-20261108-archive.json`（SHA 074f75b1…）；
- 剖析根：904 个文件，回执 SHA dcac5961…；
- 并行探针根：698 个文件，回执 SHA 292ba0be…；
- 准入根：405 个文件、134.4 MB，回执 `lane-readmission-20261108-ep2-archive.json`（SHA 3f41d7f1…）。

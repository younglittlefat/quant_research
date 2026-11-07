# Round12 实施与同输入A/B结论（2026-10-21）

> **已退役（2026-11-07）**：用户关闭原生480定义／3840格补录。本文只作历史，不授权、也不约束任何新研究或历史策略的重新回测、复盘；这些工作按[AGENTS](../AGENTS.md)走普通 research 或 historical_diagnostic 任务。四个补录任务已在中央标记为 retired，见[收敛记录](research-framework/mainline-convergence-20261106.md)第3.2节。文中仍被现行代码采用的机制（如金融核心与管道身份分离、NAS直存）以现行代码和AGENTS为准。

**实测有提升。** 已落实并测量7项建议中当前可验证的流程优化；正式接入的未验收项列于下表。上述A/B时正式回测暂停。用户现已授权按优化流程继续全部剩余原生任务；先完成中断核查及当前版本接入，原STOP、失败/恢复/基准、金融/科学门及Backtesting/imported75延期保持。进度只读 [唯一状态投影](../reports/native-period-status.json)，本文不复制进度前缀。

正式接续已使用固定cell入口、NAS批目录回读、Root单人复核及当前原生provider。AER已闭合原24305恢复格，并进入24401正常整格试点；来源/Pure与追加绑定的共享准备、失败和修复另存完整计时。跨5组常驻3worker的工程A/B尚未接到正式AER跨格流程，原guard31不能把研究worker列作无关进程放行。因此当前未证明生产维持该复用粒度或整体2.122倍，正常整格首五未齐前不以组件结果扩量。实际账表、原元数据STOP修复及秒数见 [生产接续记录](../reports/native-round12-production-resume-20261021/README.md)。

实际接续发现M/N仍用旧归档函数，已补做相同108件实际N材料A/B：仅batch catalog三对中有一对变慢，拒绝采用；并行复制/立即回读方案虽工程配对中位1.663131倍，真实24402的pre-M路径随后打开失败，原STOP与失败整钟保留。当前改用复制全部关闭后完整枚举、串行逐件SHA回读的v2；原失败15引用加原N108件同123输入AB/BA/AB三对均快，中位1.192989倍、全部字节同，完整9NI/63表有限验证33.798878秒。原N及whole仅经原证据recover续接，计数/首五/基准/日志前缀保留；02须按恢复格闭合，不重开旧钟。这只证明所测归档范围，不外推冷CAS新写入或全流程。24401普通整格2454.633490秒（40.910558分钟）是首个真实正常样本，首五尚未齐。

引用路径属于冻结身份的一部分。相同profile字节的副本不能自动替代首格原路径；请求须复用原引用，或另走已验证的技术版本迁移。Root签名及后续派发直接按JSON传递工具原返回的三键引用，不手工改斜杠或重拼路径。实际输入错误、原Gate失败和有限协议恢复另列，不能计入正常性能样本；过程秒数与原件见生产接续记录。

财务包等元数据工具的控制台输出须显式UTF-8（Windows调用设置`PYTHONIOENCODING=utf-8`），完整stdout/stderr直NAS。若完整结果已保存后仅打印摘要失败，先逐型核验原保存结果并保留原失败，只补输出协议，不重算M/N；该次整格按恢复处理，旧失败钟不重开，不计正常首五。此输出设置不修改已冻结金融worker的运行时合同。

| 同输入实验 | A中位秒 | B中位秒 | 中位耗时减少 | 配对中位A/B |
| --- | ---: | ---: | ---: | ---: |
| 跨5组复用3个worker | 80.420926 | 60.237899 | 25.10% | 1.342624 |
| 同5个真实已闭合FIRE格的机器闭合链 | 347.256364 | 166.532018 | 52.04% | 2.122000 |

两组各按AB/BA/AB完成三对；预先冻结通过条件为配对中位≥1.10倍且三对B均更快，均通过。全部产物/日志/原始秒数直NAS；索引见 [实测报告](../reports/round12-flow-optimization-20261021/README.md) 和 [三键原件引用](../reports/round12-flow-optimization-20261021/evidence.refs.json)。

## 测量口径与正确性

worker实验使用同一冻结FIRE6803候选五情景，5组×每组3任务，A/B都最多3个并发worker。A每次原Pool.run重建/关闭池；B同一个batch跨5次run复用池。B每臂3个实际PID各做5任务；A每臂15个PID各做1任务。每臂75账户槽，原5完整NI/原审计/manifest/全部10表exact，工程复制不算5个新策略或新完成格。A/B p90分别为81.447736/60.731021秒。

机器链选择同5个**不同、实际已闭合的FIRE比较**，冻结完整session和原输入；每臂124账户槽、1240表、452824行。A逐格做两次完整session物化、原写后读盘算SHA、原账回读/财务包及逐格归档；B批内两次物化（沿用原operation边界、stat/深拷贝保护）、内存序列化算SHA、同样全量回读/财务包、一次批归档。完整NI、原审计字段、全账表dtype/值/NULL及PUBLIC完整财务载荷exact；没有账户交易重放、Base重算、正式研究PUBLIC或新增正常基准样本。实际NAS/MySQL档案目录写入及异目录逐件SHA回读包含在钟内。

| 顺序 | A秒 | B秒 | A/B |
| --- | ---: | ---: | ---: |
| 1 / AB | 353.380988 | 166.532018 | 2.122000 |
| 2 / BA | 346.305571 | 168.263173 | 2.058119 |
| 3 / AB | 347.256364 | 162.628251 | 2.135277 |

机器链A/B p90为352.156063/167.916942秒。这里p90仅为3个已观察臂的线性分位数，不是长期分布估计。该链**不包含新M计算、Root等待或正式PUBLIC事务实际写入**，不能宣称正式整格提速2.122倍，也不能直接外推所有lane或剩余工期。两组倍率不能相乘。

完整财务载荷SHA为5c501a6ae9989ece3265e70b9ae27e59a618f6223ca90a8f498727f4b937a12d，完整session语义SHA为30d05b7520fa2460eaaeb5bfc39b6c21e64809dc6071bfaa5cf215559649a9f0，六臂相同。

## 阶段归因：不要把连接数当耗时收益

| 阶段（3臂中位） | A秒 | B秒 | 耗时减少 |
| --- | ---: | ---: | ---: |
| NAS归档及异目录回读 | 56.009778 | 56.142936 | -0.24% |
| 完整NI/原审计字段、原账写入及回读 | 111.168263 | 78.417568 | 29.46% |
| 完整session物化 | 174.796629 | 23.886264 | 86.33% |
| 完整财务包、异常及经济载荷复核 | 7.192718 | 7.172950 | 0.27% |

主要收益来自消除相同冻结session的重复物化，以及避免每张表写后再读一遍算SHA。批归档本身未显示明确墙钟改善。归档连接30→1有资源收益，但连接建立只占A约0.3秒，不能据此解释总体约181秒的节省；全部原件、路径别名及异目录副本仍核SHA。

## 七项建议逐项落地边界

| 项目 | 本次实际工作 | 验收/边界 |
| --- | --- | --- |
| R12-1 固定入口 | src新增cell_spec/cell_pipeline，CLI cells preflight/run/resume；严格三键输入、阶段成功才落盘、显式接续、Python六位UTC，原handler仍作原授权/Gate检查 | 已用5个真实保存归档回执作CLI实机preflight/run/resume，只新增一份spec；保存证据模式通过。**新资金Source/Pure→M→N→正式PUBLIC整链与5个新正常格尚未验收**，不冒称生产完成 |
| R12-2 跨格复用 | ProviderPool.batch，逐run原授权、逐job Gate不改；记录实际PID及batch关闭时钟 | 上述三对实测通过；未拿旧14任务2.4倍套本轮 |
| R12-3 I/O | 仍直NAS；BytesIO序列化时计算实际待写字节SHA，消除写后算SHA的一次读；每账户全表回读仍保留 | 1240表/452824行每臂exact；用户已明确选择全部直存NAS、仅优化NAS读写；不启用C/D磁盘scratch、不延后单账户核验 |
| R12-4 批治理/复盘包 | 完整numeric和manifest财务包、NULL/partial/税/未知/目标与实仓异常；同批一次原operation验证和一次归档；PUBLIC财务载荷按原build_review/verify_review | 六臂财务载荷exact；**没有**向中央重复写正式PUBLIC来制造A/B，正式多格批签署/写入仍待原模型验收 |
| R12-5 环境/连接 | 精确当前process tuple校验模块，未知子进程/回收PID反例；CentralStore.batch_connections保留每次原commit/rollback，嵌套事务不借同连接 | 单元故障例及实际归档1连接通过；未改旧guard31/未知进程STOP，未擅自创建VM/专用用户或忽略其他项目 |
| R12-6 上下文 | AGENTS及当前需求/计划/接手精简，状态唯一JSON，旧全文Git/NAS按SHA可取 | AGENTS188673→6675B、需求226116→3630B、计划70881→1580B、接手104913→1102B；工作契约在文件开头且≤16KiB。只报告文本量，不宣称LLM时间倍率 |
| R12-7 新研究层 | 按原稿限定下一轮新研究 | 当前480/3840补测保持原生引擎，本轮没有引入近似引擎、重写信号或筛掉固定待办 |

本机config未显式设置project_doc_max_bytes；实际运行时上限未推断。原全文见 [Git/NAS历史索引](history/pre-round12.references.json)。

## 最终代码、失败与接入门

58项相关测试通过、14项旧可选spawn测试跳过；实际多进程生命周期由上述六臂实测补证。补齐NAS写入异常不发布manifest、不掩盖原OSError；连接关闭故障释放owner；相等数值但NI类型不同仍拒绝。最终账户/复盘代码在同5格完整做一次有限B回读，162.967020秒，财务载荷仍exact，低于原B中位×1.2；不是正常样本或新基准。

共同开发/准备单列，不能藏入倍率：原五格输入准备60.333816秒；首次worker runtime版本在派发前STOP；首次归档误把archive_evidence计数字典当tree摘要而KeyError，原日志/产物保留且失败耗时未单独保存，保持未知。修复使用仓库已有archive_exact_batch_catalog_v1.archive，不删源路径/编号/CAS/receipt核验。旧完整A/B harness已按原SHA恢复并另存NAS，后增有限验证模式的版本关系有三键证明。

补充接续保护：某阶段开始后若没有接受的成功回执，resume即STOP并保留原件，不能再次调用该阶段。须先按原模型显式恢复，再用新的冻结spec引用成功回执；新增故障测试证实副作用只执行一次。该保护不在上述机器链计时路径内，不以它声称额外提速。

38个金融runner/markets/lanes/core源码与修改前SHA相同；原performance_gate.py及旧guard31未修改。工程计算Gate在明确的fixture目录，原生产失败/恢复/基准不清零。新基础设施改变完整runtime身份，正式恢复前仍需原技术续接、模型准入和版本漂移/有限验证/recover；普通整格首五仍未齐。只有通过的执行模型才能扩量，股票whole dailyBase、趋势Gap/prelisting等原STOP不因本实验通过而解除。

以下保留原需求稿全文。原稿“未改代码/另需授权”描述其首次交付时点，本节是用户最新授权后的实际结论。

---

# Round12：压缩研究闭合中的非计算耗时（需求稿）

状态：2026-10-21 需求稿，由 Claude 只读调研仓库现有计时、代码与报告后整理。本次只新增本文件；未改代码、AGENTS.md、docs/README.md、中央合同或生产 Gate，未运行回测，未做 NAS/MySQL proposal 归档。实施须用户另行授权，且不打断正在进行的[主 Agent 原生完整闭合试点](../reports/native-solo-fullflow-pilot-20261021/README.md)。编号沿用工程优化轮次：Round11 之后各 lane 十轮研究均声明“不是工程 Round12”。

## 1. 背景

用户的痛点是研究一个策略耗时很长，并提出两个方向：写一个高性能回测服务统一处理回测、提取整个研究流程；写一个高性能信号生成框架统一产生各 lane 信号。

只读调研的结论：

- 计算只占一格完整闭合墙钟的约 3%–7%，信号生成更少。按 Amdahl 定律，即使计算耗时降为 0，单格也只缩短这一比例。
- 主要耗时在：逐格手写的衔接脚本及其返工、每格完整走一遍的治理与对账、逐账户直写 NAS 的 I/O、机器上无关进程触发的 STOP，以及 agent 每次读取的超长文档。
- 因此本轮目标是“统一”而不是“高性能”：一个固定的批量执行入口、一个声明式信号层和一个快速探索层；正式结论仍由现有原生引擎和原门产生。

与已有工作的关系：[原生执行方案](native-research-parallel-execution-plan.md)已提出“固定执行流程，避免逐格造脚本”“一次归档核验复用 receipt”，并认为未证明需要独立回测服务；`tools/measure_native_fullflow.py` 已提供整格外钟；试点中已出现参数化的通用 Root M 读取脚本。本文件把这些方向整理成可验收的工程需求，并补充 I/O、运行环境、文档上下文和新研究探索层。

保持不变：原金融、来源、资本、真实 Base、必要控制、PIT、周期、功效、多重检验、科学与生产门；已有 STOP、失败、恢复计数、性能基准和历史原件不重置、不改写；Backtesting/imported75 仍延后。

## 2. 时间去向（实测）

| 样本 | 计算 | 外层/整格墙钟 | 计算占比 | 来源 |
|---|---:|---:|---:|---|
| AER24302，正常 M 起至最终独立采用 | Pool 143.81 秒 | 4569.77 秒（76.2 分钟） | 3.1% | [原生续接 README](../reports/native-research-resume-20261020/README.md) |
| AER24303，M 外层（含 Root 等待） | Pool 71.68 秒 | 1019.67 秒 | 7.0% | [效率对照](../reports/native-research-resume-20261020/efficiency-comparison-20261021.md) |
| FIRE6804，M 启动至 PUBLIC 退出 | Pool 67.65 秒 | 1852.41 秒 | 3.7% | [周期覆盖需求](all-lane-period-coverage-requirements.md) 2026-10-21 FIRE6804 段 |
| 固定 AER 工程任务 36 账户（before） | 信号 5.89 秒＋账户 86.0 秒 | agent 全生命周期 2332.5 秒（含建驱动与 5 次尝试） | 3.9% | [before 基线](../reports/research-efficiency-before-v1/README.md) |
| AER243 五个 2024 格 Source | Source 函数 20.64 秒 | 该阶段外钟 474.38 秒 | 4.4% | [周期覆盖需求](all-lane-period-coverage-requirements.md) AER243 Source 段 |

补充事实：

- 账户执行的墙钟远大于 CPU：before 86.0 秒墙钟/12.5 秒 CPU，after 85.9/19.5 秒；审计读回 25.1/1.8 秒和 24.6/7.0 秒（[after](../reports/research-efficiency-after-v1/README.md)）。差额不是 Python 在计算。
- 当前剩余 1739 格（AER432/FIRE1243/趋势28/股票36/FSTA0）。若按 FIRE6804 与 AER24302 两个整格样本（30.9–76.2 分钟）粗算约 895–2208 小时，其中计算池部分约 33–69 小时。只有两个样本且含失败，不作为工期估计，只说明两者的量级差。

## 3. 问题、证据与优化

### R12-1 逐格手写衔接脚本（优先级最高）

**证据**

| 范围 | 文件数 | 代码行 |
|---|---:|---:|
| 框架 `src/` | — | 19,119 |
| `tools/` 顶层 .py | — | 95,867 |
| `tools/research/` 全部 .py | 9,137 | 843,275 |
| 其中 `tools/research/all-lane-period-coverage-20261006/` | 6,509 .py＋730 .ps1＋857 .json | 635,884（.py） |

- 上述目录中 1,279 个 .py 是 `_v2/_v3…` 重写版。按文件名前缀，read 912、prepare 483、check 420、Root 243、adopt 222、audit 206、archive 197、finish 175、seal 159、close 153、bind 141；真正执行计算的 execute 221＋run 192 只占约 6.3%。
- 典型脚本以硬编码 SHA 断言、门、时钟和归档为主，例如 `execute_c627_stock_cached_tail.py`。进程 guard 已演进到 v31，`tools/research/` 下名称含 guard 的 .py 共 63 个。
- 2026-10-20/21 记录的失败几乎都是衔接或环境问题，没有一次是金融计算错误或算得慢：

| 失败 | 外钟（秒） |
|---|---:|
| AER24303 PUBLIC：Root CP 时间七位小数，`datetime.fromisoformat` ValueError | 230.10 |
| AER24303 PUBLIC owner52504：其他项目 mxd 进程触发 guard31 | 192.00 |
| AER24303 N：未知 Python 83980 触发 guard31 | 132.15 |
| AER24302 PUBLIC：末 guard 遇新 UVicorn 87352（失败阶段） | 868.31 |
| AER24302 PUBLIC：缺失尾部补齐 | 127.14 |
| AER24301 PUBLIC：MySQL WinError 10048 | 476.64 |
| AER24301 N：缺 NAS 父目录在归档时 STOP | 143.66 |
| AER24301 M：缓存 Path 与冻结 str 不等（含 Root 等待） | 756.77 |
| AER24201 三任务 A/B：`current_request['environment']` KeyError | 306.44 |
| AER243 Pure 72880：漏填 guard_ref | 46.91 |
| Source183→184 零账户修复：Base 准备态 runtime 元数据 STOP | 125.98 |

  单列相加约 3406 秒，同期 AER24301–03 三格计算池合计 295.5 秒。另有缺 `role_account_ids`、未定义 W、回执路径、UNC 转义、`numpy.bool_` 序列化、私有状态断言等返工。来源：[原生续接 README](../reports/native-research-resume-20261020/README.md)、[效率对照](../reports/native-research-resume-20261020/efficiency-comparison-20261021.md)、[Agent/solo A/B](../reports/native-research-resume-20261020/agent-vs-solo-AB-20261021.md)、[周期覆盖需求](all-lane-period-coverage-requirements.md) 2026-10-21 各段。

**优化方案**

1. **格规格（cell spec）。** 每批一个 typed JSON，逐格列出 lane、执行模型（PeriodAER/PeriodFIRE/StockCommon15/…）、定义、cohort、角色与情景、provider 三键引用、真实 Base lineage、资本/费用/延迟。由一个函数做 schema 校验。
2. **单一批量入口。** `quant-research cells run --spec <ref>` 依序执行 Source/Pure → M → N → 复盘包 → PUBLIC → 归档 → 闭合，按阶段落盘状态。失败从最后一个成功阶段续接，复用已保存 M/N，不重放成功账户。
3. **资金前统一预检。** 一次性检查历史出过错的各类问题：request 字段完整（含 environment）、角色→账户 ID 映射、NAS 父目录存在、路径类型统一规范化、UTC 字符串统一由 Python 生成六位微秒、所有值经 `storage.json_value` 可序列化、guard/CP 引用齐全。以已保存的真实失败作为反例 fixture。
4. **公共件收归 src 并按版本演进。** 进程 guard、UTC 生成、归档 receipt、Root 读取/采用模板进入 `src/quant_research/continuity/`。`tools/research/<batch>/` 只放 spec 与小回执，不再逐格新增 .py/.ps1。新入口按原 Gate 版本漂移 STOP/recover 接续，不新建 key 清零基准。

**改哪里**

- 新增 `src/quant_research/continuity/cell_spec.py`、`cell_pipeline.py`、`process_guard.py`，在 `continuity/cli.py` 增加子命令。
- `process_guard.py` 取代 `tools/research/all-lane-period-coverage-20261006/native-guard31-exact-receipt-transient-mxd-exit-wait-CODEPREP-20261018/Root_exact_process_guard_v31_request_bound_receipt_wait_unapproved_mxd_exit_20261018.py`；UTC 生成取代 `Root_protocol_utc.ps1`。
- 复用现有 `provider_pool.ProviderPool`、`provider_binding.py`、`delivery.inspect_accounts/build_review/verify_review`、`session.record_deliveries`、`adapters/central.CentralStore.archive_evidence/resolve_many` 和 `tools/measure_native_fullflow.py`，不复制其逻辑。

**验收**

- 先做 PeriodFIRE（剩余 1243/1739，占 71.5%），再做 PeriodAER。
- 同模型连续不少于 5 格只新增 spec，不新增 .py/.ps1。
- 与现有入口同输入：完整 NI、原审计、全部账表 exact，PUBLIC 写入内容 typed 相同。
- 历史失败 fixture 全部在资金前被拒绝。
- 用 `measure_native_fullflow.py` 记录整格外钟，按原首五基准规则与现有入口比较 median/p90 和失败率。

### R12-2 计算池跨格复用

**证据**

- Original42 计算 A/B：串行新进程 245.26 秒 → 3 个持久 worker 101.69 秒，配对 2.41 倍；B 臂 3 个 PID 分担 4/5/5 个 job。
- 当前生产每格 3 个 PID 各跑 1 个 job 后退出。原因是 `continuity/provider_pool.py` 中 `ProviderPool.run` 每次调用都新建并关闭 `ProcessPoolExecutor`（约第 1082、1093 行）。
- 三任务 A/B 中位 21.54 → 11.41 秒（1.90 倍），仅为组件证据。

**优化方案**

Pool 生命周期改为一个批次；同一批同模型的就绪格向同一个 Pool 派发；逐 job Gate、worker ≤3 和单 writer 不变。由于计算占比小，本项对整格的收益有上限，但改动小，与 R12-1 一起做。

**改哪里**

`continuity/provider_pool.py` 的 `ProviderPool.run`（增加批次入口或可上下文管理的 executor）；`adapters/performance_gate.py` 中 job 组身份不变，只在观测里增加批次 ID。

**验收**

按原 A/B 协议 AB/BA/AB，全表 exact，实际采集每个 PID 处理的 job 数。

### R12-3 账户 I/O：逐账户直写 NAS、哈希、读回、复制

**证据**

- 墙钟与 CPU 的差额见第 2 节；NAS freeze 76.0 → 16.8 秒，回读 35.7/33.9 秒。
- `provider_pool.py` 要求 Pool 输出必须是 NAS UNC（约第 308、626 行）。
- `runner.execute_account` 对每个账户：写全部账表（ETF 7 张、股票 9 张）→ `RunStore.save_account` 写后再读文件算 SHA → `load_account` 再读、再哈希、`assert_frame_equal` → `copy_account_from` 发布共享缓存时再次哈希。

**优化方案**

1. 计算阶段写本机 scratch，写入时直接由内存字节计算 SHA，避免写后读回再哈希。
2. 读回比较保留，但移出每账户关键路径，改为批末一次完成。
3. 批末一次性 NAS 归档并异目录回读，沿用 `resolve_many` 批量 catalog（AER24301 实测连接 150→6、归档中位 9.17→6.90 秒）。只有 NAS 回读通过才算闭合，NAS 仍为权威。
4. NAS 回读通过后，scratch 按白名单清理。

**需用户决定**

本项与现行“大件直 NAS、无 D 回退”冲突，须明确 scratch 位置、容量上限和清理授权。

**改哪里**

`runner.execute_account`；`adapters/storage.RunStore.save_account/load_account/copy_account_from/verify_account_files`；`continuity/provider_pool.py` 的 NAS 输出检查；`adapters/central.CentralStore.archive_evidence`。

**验收**

同输入全表 exact；逐账户记录墙钟/CPU，比值显著下降；NAS 回读失败时不得闭合。

### R12-4 治理与对账按批而不是按格

**证据**

- Root 每格 typed 核同节点数：AER24301 66,641、AER24302 203,577、AER24303 25,313。
- AER24302 的 PUBLIC 静态至少 9 次全任务物化；AER24303 的 wrapper 6 次 `require_session`，加 binder 2 次、API 1 次。
- 同状态 session 复用的组件 A/B：133.86 → 103.92 秒（−22.37%），尚未生产采用。
- `record_deliveries`：84.59 → 109.57 秒；AER24301 PUBLIC 阶段 584.56 秒。

**优化方案**

1. 复盘包由机器生成：完整 typed 财务字段、与原件的逐字段差异，以及异常清单（NULL、partial、未知分类、目标与实仓差异等）。Root 审读异常清单和经济摘要；全量 typed 核同由机器完成并留证。
2. 同一批同模型的格合并为一次 Root 签署。每格六字段仍各自生成、逐格登记；PUBLIC `record_deliveries` 每批调用一次。
3. 一次批操作内只物化一次 session，即在生产验证后采纳上述 22.37% 组件。

**需用户决定**

Root 是否接受按批签署和以异常清单为主的审读。科学门与每格经济结论不变。

**改哪里**

- `continuity/session.py`：`require_session`、`materialize_session_body`、`_workload_operation`、`record_deliveries`。
- `continuity/delivery.py`：`build_review`、`verify_review`。
- 现有逐格 adopt_*/bind_* 脚本收敛为 `continuity/review_pack.py`。

**验收**

同一批的 PUBLIC 内容与逐格方式 typed 相同；比较每批 PUBLIC 耗时与逐格合计；人为注入的异常必须出现在异常清单中。

### R12-5 运行环境干扰

**证据**

R12-1 表中的 mxd、未知 Python 83980、UVicorn 87352 三次 guard STOP 和 MySQL WinError 10048，单列合计约 1797 秒（含补尾）；guard 已演进到 v31。

**优化方案**

1. 正式研究放在专用环境（独立 Windows 用户会话、虚拟机或专用机器），只运行研究进程树和登记过的服务。
2. guard 的作用域限定为本任务进程树和已声明服务；作用域内出现未知进程时仍按原语义 STOP。
3. MySQL 连接在批内复用，避免临时端口耗尽。

**需用户决定**

运行环境的具体形态。

**改哪里**

`continuity/process_guard.py`（见 R12-1）；`adapters/central.CentralStore.connection`；在 docs 中说明运行环境。

**验收**

正式批次中外部桌面进程不再触发 STOP；向作用域内注入未知进程仍然 STOP。

### R12-6 Agent 上下文与文档

**证据**

- `AGENTS.md` 共 187,502 字节，“# Quant Research 工作契约”从第 146,305 字节才开始，前面是约 42 段“以下…原字节保留”的状态前缀。
- Codex 默认只加载 32 KiB 指令文件，超出部分不加载（[OpenAI 文档](https://learn.chatgpt.com/docs/agent-configuration/agents-md)）。若未调大 `project_doc_max_bytes`，agent 每次只看到最新的状态日志，看不到工作契约。
- `docs/all-lane-period-coverage-requirements.md` 224,874 字节（约 45 段前缀），`docs/native-research-parallel-execution-plan.md` 69,710 字节（约 21 段），`docs/agent-handoff.md` 104,913 字节；进度数字（如 2100/3840）在各前缀中反复复制。

**优化方案**

1. `AGENTS.md` 控制在 16 KiB 以内，只放稳定工作契约（现“工作契约/接手/科学与执行约束/存储与交付”四节），置于文件开头，不再写状态前缀。
2. 进度只在一个机器可读处维护（中央 `research handoff --compact` 或单个 status JSON），文档链接它而不复制数字。
3. 需求文档从“前缀追加”改为“当前版本＋历史归档”：旧全文移入 `docs/history/` 或 NAS；Git 已保存原字节，可按 SHA 取回。
4. 核对 Codex 实际的 `project_doc_max_bytes` 配置。

**改哪里**

`AGENTS.md`、`docs/README.md`、`docs/all-lane-period-coverage-requirements.md`、`docs/native-research-parallel-execution-plan.md`、`docs/agent-handoff.md`、`.agents/skills/continuous-lane-research/SKILL.md`。

**验收**

`AGENTS.md` ≤16 KiB 且工作契约完整；旧字节可从 Git/NAS 按 SHA 取回；用一次实际接手验证新会话不读历史前缀也能正确接手。

### R12-7 新策略研究：统一信号层＋快速探索层

适用于新研究轮，不适用于当前 480 定义/3840 格补测。

**证据**

- 六批十轮研究（AER225–254、FIRE49–78）共 300 个完整候选，正式替代 0；Round10 的 15 个候选替代 0；已发布 75 项部署晋级 0（见 [docs/README.md](README.md) 与仓库 README）。绝大多数想法失败，但每个都付了完整正式流程的成本。
- Round10 每 lane 5 个候选的 agent 总钟：趋势58 3445.44 秒、FIRE45 3318.84 秒、AER221 2318.38 秒（[Round10](research-efficiency-round10-requirements.md)）。
- 信号计算本身便宜：5.89 秒（36 账户 4 角色）；AER243 Source 函数 20.64 秒。
- 各 lane 截面信号结构相同：时点对齐特征面板 → 标准化/行业残差 → 带族群/行业上限的 top-N → 固定节奏目标权重。见 `lanes/etf.py::targets`、`lanes/stocks.py::targets/residual_score`；新候选每轮手写 provider，如 `tools/research/research-b6082933c3a34069906a2dc5988c3ced/provider_v2.py`。

**方案 A：统一信号层**

1. spec 字段：可交易集合与资格、特征表达式（基于时点对齐面板）、标准化/残差化、选择规则（top-N、族群/行业上限）、权重与风险覆盖、调仓节奏、方向/matched 控制生成。
2. 特征面板按快照 SHA＋决策时钟缓存。
3. 输出现有 targets 格式，原生引擎不变。
4. 不覆盖：趋势部署函数、FIRE 储备/提款等依赖账户状态的策略、FSTA 权利/权重模型，这些照原样接入。

**方案 B：快速探索层**

1. numba 近似引擎：模拟整手、最低佣金、印花税、T+1、涨跌停/停牌阻断和现金拖累；不含逐笔税基和分红登记细节。
2. 内存运行，不写 NAS、不进入 PUBLIC，不构成证据。
3. 每次运行登记为 exploration trial（参数、窗口、结果摘要），计入历史曝光与多重比较。
4. 筛选门槛在看收益前登记；只有通过者进入正式流程，并保留原全部门。

**前置：只读标定实验**

从已完成格中选取各 lane、各执行模型的代表账户，用快速层对同一份冻结 targets 重算，比较年化收益、最大回撤、换手和现金比例的误差分布。误差阈值事先登记；按 lane 和资本决定是否可用，5 万元股票账户的整手影响需单独评估。

**改哪里**

- 新增 `src/quant_research/signals/`（`spec.py`、`features.py`、`select.py`）、`src/quant_research/explore/`（`fast_sim.py`、`calibration.py`）和 `tools/explore_calibration.py`。
- trial 登记沿用 `continuity/ledger.py`、`continuity/session.py`。
- `.agents/skills/continuous-lane-research/SKILL.md` 增加两档流程。

**验收**

- 标定误差达到事先登记的阈值。
- 至少 3 个历史候选能只用 spec 复现原 provider 的 targets（exact）。
- 探索 trial 计数可在中央查询。

## 4. 明确不做

- **不重写原生账户引擎，不建常驻回测服务。** 理由：
  - 计算占比只有 3%–7%。
  - 验收要求与原账逐表 exact：重写须逐位复现整手、最低佣金、FIFO 税、分红登记/除息/到账、partial、提款补储备，且每次引擎变更都要走技术续接、代表七步、Gate 版本漂移与 recover。
  - 趋势真实 Base 按账户状态逐日调用部署函数，放进向量化引擎即不再是真实部署 Base。
  - 常驻服务会增加状态、传输与恢复验证成本。
- **重新评估条件：** R12-1 至 R12-5 实施后，若计算池在某执行模型整格外钟中位数中的占比超过 30%，再评估引擎加速（numba/Rust）。
- **不放宽任何门**，不重置 STOP、失败、恢复和性能基准，不改写历史原件。

## 5. 实施顺序与总体指标

1. R12-6 与 R12-7 的标定实验（只读、低风险）。
2. R12-1＋R12-2，先做 PeriodFIRE。
3. R12-3。
4. R12-4、R12-5（待用户决定后）。
5. R12-7 的信号层和探索层，用于下一新研究轮。

总体指标按执行模型分组：

- 整格外钟 median/p90；
- 计算占比；
- 每格新增 .py/.ps1 数（目标 0）；
- STOP 按衔接/环境/金融/数据四类计数。

单个样本不外推全量工期。

## 6. 需要用户决定

1. 本机 scratch 与清理规则，是否取代“大件直 NAS、无 D 回退”（R12-3）。
2. Root 是否按批签署，并以机器生成的异常清单为主审读（R12-4）。
3. 正式研究的专用运行环境（R12-5）。
4. 两档研究是否写入研究合同，以及探索 trial 如何计入历史曝光与多重比较（R12-7）。

## 7. 本稿交付记录

2026-10-21 新增本文件。只读调研，未修改其他文件，未运行回测或任何 Python 计算进程，未做 NAS/MySQL 归档；不改变正在进行的试点、STOP 与 Gate 状态。所有数字均摘自所引原报告与文档。

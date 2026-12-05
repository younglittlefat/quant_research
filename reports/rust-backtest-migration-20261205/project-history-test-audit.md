# 全项目历史与可执行测试审查清单

## 主开发落实与核验

下文保留 OpenCode 在开发中的独立审查原文及其检查点。主仓随后将各类失效落实到以下入口。

| 历史失效 | 直接执行的防回退检查 |
| --- | --- |
| 四线接口只验证旧账直送，缺原收集器；角色重复遮盖缺格 | 正常入口重新形成并提交四份冻结定义，复核 113 格、929 张账表及独立金融评价。R85 另从工程签名重验八周期。读取器拒绝重复角色、冲突表名、同 SHA 不同长度和仅空表元数据变化。[四线驱动](../../tests/engineering/four_lane_order_regression.py) · [消费反例](../../tests/test_four_lane_order_regression.py) · [R85 运行清单](r85-runs.json) |
| 跨账户重复读行情或串用现金、仓位、决策 | 原历史 Base 的两个账户互换次序、改变市场／日期／配置并检查实际准备与扫描次数。Rust 正常 worker 的候选和空仓 Base 共享输入，各自原样重放；反向提交所得账表摘要逐格相同。变更报价、费用、起止窗、延迟、本金、解码方式、字节长度、缓存容量和独立审核阶段均有反例。[Python 历史 Base](../../tests/test_trend_deployed.py) · [Rust worker](../../rust/backtest-service/src/worker_orders.rs) |
| 缓存回退未被旧用例捕获；旧测试矩阵运行中断 | 修正背景配置，实际跑到 signal 与 market 两种缓存，并断言改评分参数只重算市场统计。批量经济复盘覆盖一批一次读、下批重新认证。旧工程 provider pool 用独立临时 store 走真实 spawn、原评价及别名读回，固定子进程实际 hash seed；生产 NAS 路径拒绝测试单独运行。[缓存与批量复盘](../../tests/test_machine_performance_evolution.py) · [派发与原评价](../../tests/test_provider_binding.py) |
| 大会话正文被用来排序、重复发出或错误复用 | 离线断言按转义后的 lane 范围先只取一项 key/revision，再只取一个指定版本正文。工程 MySQL 另测真实查询、批量 CAS、事务冲突回滚与对象回读工作量。[中央存储测试](../../tests/test_central_storage.py) |
| 签名索引发布失败、伪审核证明、过期 owner 更新或重复提交 | 故障注入验证索引发布失败前后，已提交签名包及压力评价完整。Rust 默认用例改 run、request、build、审核文件、owner 和签名公钥，验证真实审核签名拒绝。隔离 MySQL 同键四路争用仅创建一个 run，旧版本更新失败，审核及签发失败均无法领取结果；独立 NAS 实跑核成员与签发围栏。[发布原子性](../../tests/test_sealed_historical_books.py) · [Rust 队列](../../rust/backtest-service/src/worker.rs) · [签名检查](../../rust/backtest-service/src/worker_signing.rs) |
| 重试丢时、核时误当整轮、未观测阶段填零 | 客户端记录形成、登记、提交、等待和验签的互斥阶段；失败仍保留已花时间。worker 阶段读取持久事件，核事件序号、摘要、空值及失败耗时。旧成功作业不能通过新执行的速度门。输出区分金融账户日与订单行。[计时和伪成功反例](../../tests/test_four_lane_order_regression.py) · [固定工作量实测](r85-wall.md) |

独立 MySQL/NAS 合成签发用例的运行 ID 为 `73a604d256444d35bee22625f9ba7bfe`，命名空间 `qr_bt_eng_rust_s_7ce693532c92_`，签名包 `ae2557d4b253d18a40889aa785cac556da8d5ee68f3e89170e7723d668f2671a`。这项测试覆盖实际事务与归档；生产计算、审核、签发的权限隔离和停写切换仍属于部署验收。[运行入口](../../tests/engineering/README.md#四条研究线的-rust-通用订单回归)

### 非 Rust 路径定向补查

OpenCode 另沿看板刷新、数据加载、批量派发、结案和中央查询的旧提交检查了生产函数及已有断言。

| 提交与失效模式 | 对应回归 |
| --- | --- |
| `28fe1a5a` 看板重复生成整份快照 | 新测试用可控时钟和执行器调用真实 `DashboardService.refresh`。首次可在启动时立即提交，同时请求和未完成任务合并，15 秒边界可精确重试，读取失败后可继续刷新。还修复了刚开机时第一次刷新被限流、执行器拒绝提交后一直显示 pending 的问题。[看板刷新测试](../../tests/test_observatory_app.py) |
| `37ba20f8` 已登记、未完成的批量任务错误派发 | 新增三个 pending 反例，分别变更公式、数据来源和 provider 代码。调用 `workflow.run_batch` 后，身份错误必须先于 worker／账户派发发生；原 comparison、delivery、结果文件、cache 和输出目录保持原状。[批量派发测试](../../tests/test_signal_workflow.py) |
| `28fe1a5a`、`cb0c546b` 数据版本与前序查询 | 版本探测只取 head 和最新 event 指纹，清单内容变化失效，本地路径内容变化按 SHA 回读。旧无前缀会话 key 和损坏的版本摘要均有独立用例。[看板数据](../../tests/test_observatory_data.py) · [基准清单](../../tests/test_observatory_benchmarks.py) · [版本与归档](../../tests/test_round8_storage.py) |
| `f2a96ce7` 结案中重复归档、错误扩大并发范围 | 既有测试覆盖仅对指定签名趋势模式使用 4 路 IO、串行与并行逐对象一致、临时失败和最终回读损坏、关闭账号目录与归档引用的先后关系。[结案派发](../../tests/test_research_session.py) · [存储](../../tests/test_round8_storage.py) · [信号结案](../../tests/test_signal_closeout.py) |

审查日期：2026-12-06。目标是检查 D:/git/quant-research 自 Git 可达历史与现行代码中，跨 lane 的性能/修复失效机制及其测试覆盖，供 Rust 回测迁移 Root 直接安排工程回归。本文只提出可执行测试与审查结论；没有运行金融作业，也没有改动测试代码。

## 搜索范围、数量与边界

- 时间跨度：本地可达提交最早 `2026-09-10`，最新 `2026-12-06`（当前检查点）；当前研究/工程提交集中在 2026-09 至 12 月。Git 没有从更早时期可达的项目提交，不能把该范围称为完整项目生命周期。
- refs：`git for-each-ref refs` 返回 195 个 refs：130 个本地 heads、0 个 remotes、4 个 tags、56 个 `refs/t3` 检查点及 5 个其他 refs。对所有 refs 去重后 `git rev-list --all` 为 6,288 个提交对象。未取得远端 refs，故远端独有或已经删除且不可达的历史不在审查范围。
- 检索量：`rg --files` 对 AGENTS、README、docs、reports、src、tests、benches、ops 类路径返回约 30,632 个文件；目录模式及历史查找也覆盖 rust。Git 变更文件范围 `rust src tests ops docs reports` 的日志查询触达 5,843 个不同提交对象。按大小写不敏感的 `perf|fix|修复|提速|缓存|重复|IO|性能|优化|慢|耗时|并发` 对提交标题/正文、变更路径作线索检索（包括命中线索的 3,280 条提交日志记录和 35,763 条路径/日志记录；这是匹配行量，非唯一提交数），并补查无关键词的 Rust 迁移、回放、发布、中央存储与测试入口提交。
- 查阅重点：根 [AGENTS.md](../../AGENTS.md)、[机器性能演进需求](../../docs/research-framework/machine-performance-evolution-20261116.md)、[执行性能记录](../../docs/research-framework/execution-performance-20261107.md)、[三 lane 性能诊断](../../docs/research-framework/three-lane-performance-20261118.md)、[研究时钟报告](../research-clock-20261119/README.md)、[观测台性能报告](../../docs/research-framework/observatory-performance-20261113.md)、[历史回测墙钟复测](../../docs/research-framework/historical-backtest-wallclock-20261204.md)、[趋势服务性能验收](../../docs/research-framework/trend-service-efficiency-20261203.md)、[Rust 服务需求](../../docs/research-framework/rust-backtest-service-requirements-20261205.md)、[Rust 服务说明](../../rust/backtest-service/README.md)及所列测试/工程驱动。
- 边界：这是基于 Git 可达提交、当前仓库静态检索、文档与测试源码的审查，不是对所有 6,288 个提交逐项阅读每一行，也没有重跑 Python 全量套件、Cargo 全量套件、工程服务、MySQL/NAS 验收或实盘浏览器流程。部分档案记录了 NAS 上的签名验证与运行结果；本次未连接 NAS 独立复验。现行工作树 7 项用户未提交文件不作为历史代码或测试结果的证据。

## 结论摘要

已建立的强项：Python 侧已具备多条针对性精确 oracle、身份/缓存边界、历史资料防伪、时钟守恒、归档读回和签名复用拒绝测试。诸如 `beb6fc0` 撤回负收益账户复用、`309b52b` 修复路径缓存回退等历史已经转成明确记录。Rust 已有多个 lane 的数值 oracle、Parquet/账本篡改与代表账户工程夹具，且 Rust README 明示大量历史合同和正式权限尚未完成。

优先缺口：

1. **P0：新 Rust 通用订单主路径尚无一项在仓库内可重复执行的四 lane 对照驱动。** `tests/engineering/four_lane_order_regression.py` 当前未跟踪，报告称其面向隔离服务，但未核定为正式可维护入口；Rust 的许多 `*_real.rs` / `*_fixture.py` 依赖 NAS、Windows 环境变量或既有签名工件。应把冻结输入驱动、四 lane 测试矩阵和签名/逐表审计接入正式工程验收清单，并分清可本机合成测试与受信环境验收。
2. **P0：跨账户共享市场准备与账户状态隔离必须有真实缓存命中/失效测试。** `2201735` 把原趋势行情工作复用于资金回放并新增 Rust native replay；已记录趋势长周期对照，但变更不应只凭旧订单流水相等推断所有情景状态独立。缺少可审阅的普通 CI 夹具，证明候选/Base/控制及普通/压力/延迟账户共用只读行情，但订单、现金、持仓、缓存均按账户隔离，并对行情、形成序列、构建和合同变化失效。
3. **P1：新 Rust 服务正常路径的故障原子性、幂等/竞争与结果签名边界在仓库可执行测试中的覆盖难以确认。** README 记录工程 MySQL/CAS 已验收，但当前 Rust Cargo 配置没有独立测试依赖或明显的 Cargo integration test harness；现有大量集成用例按环境变量读取外部冻结资料。建议增加 deterministic fake storage/queue 层的边界测试，再将真实 MySQL/NAS 作为显式准入验收，避免拿 fixture 冒充。
4. **P1：持续性能比较的门槛已存在文档和历史实验，但当前 Rust 主路径没有同负载预算型回归。** 测量应从公共订单输入/冻结计划一路到独立核账及签发，分离冷算、已验证复用、准备、回放、审核、封存；不能只测核或单账户、也不能把 Rust 文本解析的微秒级计时表述为整轮提升。

## 按共同失效机制聚类的案例与测试清单

### A. 金融精确性、运算顺序与序列化漂移

**已知案例与证据**

- `c23e3626`（2026-11-07，EP 标准与首批精确提速）：以改动前 Git 对象作 oracle；锁定估值、公司行动、目标执行覆盖、现金与审计均逐表 exact。`tests/test_execution_performance.py` 与 `tests/test_execution_performance_lanes.py` 是可执行入口。
- `fcdaa41d`（2026-11-13，保留数组内存顺序和空归档）、`531e5484`（解码格式/dtype）、`0755efb9`（有界收集复用）、`beb6fc0`（两次性能对照负向后撤回账户复用）：显示 ndarray C/F order、dtype、空表 schema、缓存返回副本和“快但不可用”均属于正确性合同。
- `300c845b`（2026-12-04，趋势服务复盘/登记提速）：首版路径解析优化发生真实性能回退，修订后路径解析次数从 2,955 降至 1,155；账、审计和输出哈希仍 exact。对应 `tests/test_publish_trend_round.py`、`tests/test_trend_deployed.py`；验收文档有逐轮配对记录。
- Rust 迁移无关键词变更案例：`e139d05f`（趋势签名账本 Rust 重建）、`4d1baae6`（共用形成及账户），以及 `22017353`。`rust/backtest-service/tests` 有 `trend_signal_*_native.rs`、`aer_*_native.rs`、`stock_cash_*_native.rs`、`parquet_output_native.rs` 等点测；Python 旧账户 oracle 驱动见 `tests/engineering/four_lane_order_regression.py`（当前未跟踪）。Rust 迁移记录明确保留 AER NumPy/OpenBLAS 归约顺序、Rust FIRE 浮点输出格式、Arrow/Pandas 物理类型及索引对齐修复。

**现有覆盖判断**：Python EP 和局部 Rust 核有较强精确检查；但微观信号/账本 oracle 不自动证明通用订单服务的全角色、全情景端到端等价。Rust 方案仍明确工程/迁移边界，不能把已签旧订单执行相等等同于所有原策略信号移植。

**建议最小断言 / 优先级**

- **P0**：每 lane 至少一个冻结普通账户：从相同冻结输入与定义产生委托，经 Rust 正常 `submit-orders`/runner、独立审核及验签读回；逐字段比较订单原始请求、成交、现金、持仓、NAV、费用、公司行动/税、评价及适用压力结果；比较列顺序、dtype、索引、空值和空表 schema。趋势、FIRE、AER、红利各独立用例；失败时报告差异字段，不允许只比较摘要指标。
- **P1**：用 AER 固定 BLAS golden 值、趋势多标的目标、FIRE 现金事件边界、红利税/除权/换股边界作为各自独立 oracle；针对浮点再归约、Parquet 空表和跨语言日期归一化给出最小反例。
- **可直接实施**：将四 lane 冻结矩阵比较入口纳入 `tests/engineering/README.md` 的“当前工程核验”列表并新增 pytest 只读/合成 smoke 包装；冻结证据采用已承认的签名结果，不生成新金融任务。

### B. 缓存键、缓存作用域与账户隔离

**已知案例与证据**

- `0755efb9`、`531e5484`、`a5bfc047`（仅重复经济身份允许账户读取复用）、`beb6fc0`（账户复用负比较后整体撤回）形成一组缓存正反例。
- `da706a2f`（2026-11-16）要求特征复用绑定内容、参数、日期、实现和窗口，按操作有界并返回正确结果；不可缓存账户目标/订单/资格。`tests/test_machine_performance_evolution.py::test_reuse_binds_content_parameters_date_implementation_and_not_portfolio`、`test_batch_reviews_authenticate_once_and_do_not_reuse_next_operation` 和 `tests/test_execution_performance.py::test_content_keyed_results_are_copies_and_follow_content` 已覆盖类似机制。
- `9e920c58`（2026-12-04）启用完整身份绑定的已签账户复用，并在回放前做原始账审计预检；`tests/test_historical_replay_inventory.py::test_fsta_original_audit_preflight_checks_each_book_before_any_replay` 确认一个角色原审计坏时，不创建回放目录。`tests/test_sealed_historical_books.py` 对构建、环境、计划、账户、签名、归档成员与损坏分别拒绝。
- `22017353` 共用趋势行情工作跨场景复用，并加入本地 Rust 账户回放；同文档的 2026-12-05 长周期 A/B 对照涵盖一个趋势连续样本、1,664 日复核及逐字节输出，但并未覆盖四 lane 缓存失效矩阵。

**现有覆盖判断**：Python 的通用缓存身份/作用域测试具体且可运行；受信旧账户复用有严格签名约束。对于新 Rust 订单/回放入口，尚未找到等价、普通可运行的跨账户只读缓存隔离/失效矩阵测试。

**建议最小断言 / 优先级**

- **P0**：以两个账户故意使用相同行情、不同起始资金/订单/仓位状态执行：行情准备计数只增加一次；订单与成交按各自输入不同；先后次序交换后每个账户账表保持相同；绝不共享现金、仓位或 order cursor。
- **P0**：逐一改变行情字节、日期/窗口、费用/延迟、形成目标字节、lane 执行合同、构建身份；精确命中数为零并重新准备。缓存结果为只读或返回副本，调用者修改后不能污染下一账户。
- **P1**：重复同一输入同构建同 worker 时可命中；换新 worker 按设计冷启动；回放 cache 与独立核验 cache 分离；缓存容量达到上限后的淘汰不得导致错账。
- **可直接实施**：在 Rust service 的纯回放/行情准备函数旁以计数器注入缓存接口，对两账户与单字段变异做单测；避免引入跨进程或全局共享缓存，只测本轮已有共享逻辑。

### C. 阶段计时、重复计算与性能结论适用范围

**已知案例与证据**

- `d366c61a`（2026-11-15）保留 EMN 终端事件，`354edc20`（2026-11-19）与 `79509b91`（时钟/复用诊断）强调机器阶段与任务墙钟分开；`tests/test_cell_clock.py` 和 `tests/test_research_performance_clock.py` 覆盖嵌套区间、未知、不完整 span、失败/返工重叠及后置时段。
- `768a3b49`、`fec7d57d`（2026-12-03）修复研究发布前重复 freeze 的时间遗漏；`tests/test_machine_performance_evolution.py` 检测缓存命中计数、复盘只读重复认证以及机器操作区间。
- `309b52b3`（减少重复账户路径解析）最终 ABBA 输入/输出 SHA 完全相同，但登记首成功 CPU 降、墙钟反增 14.6%；`300c845b` 保留修订；文档把失败登记/重试另列。该案例说明 CPU、墙钟、阶段计数及失败次数不能互相替代。
- `9e920c58` 历史回测预检优化：230 个工作项和跨格重复数是理论机会，实际同构身份、队列回执及签名才决定复用。`22017353` 趋势长周期测得回放与独立核验各约下降 42%/45%，但文档清楚标注单格、无峰值树和无全批结论。
- `docs/research-framework/machine-performance-evolution-20261116.md` 与 `trend-service-efficiency-20261203.md` 对固定输入、ABBA、全账 exact、RSS、阶段拆分和采用边界有可操作规范。

**现有覆盖判断**：Python 时钟语义有足够的确定性单测；性能报告多处主动拒绝推广局部测量。Rust 新路径当前可见计时偏单次命令/局部函数，未发现固定工作负载的 Rust 主路径预算回归。

**建议最小断言 / 优先级**

- **P1**：相同冻结输入重复运行两次，检查阶段和 `wall_total` 守恒，嵌套子阶段不重复相加；未观测阶段为 null/unknown 而不是 0；失败和重试仍计入总成本；服务/客户端读回或封存时间不得漏在金融服务 wall boundary 外。
- **P1**：性能结果按冷缓存、新进程；热/复用、同 worker；各阶段 wall 与 CPU、账户数/日数/订单数、峰值 RSS 分列，签名结果与评价 exact。门槛只适用于明确固定工作量；不可使用多策略不同账户数跨轮比例作门。
- **P2**：对现有历史签账做完全只读基准可作快速诊断，但需标“verified-book replay/ledger check”，不得和从信号形成起的 full runner 比较。
- **可直接实施**：在 `tests/engineering/four_lane_order_regression.py` 成功与失败退出点写出 run-level stage counters 的 schema 检查；无需运行金融任务即可单测投影中的 null/overlap/失败计时。

### D. 预检、失败原子性、幂等、续跑与并发隔离

**已知案例与证据**

- `9e920c58` 将已知原账审计放到昂贵重放之前；Rust 迁移需求/README 又明确禁止恢复/续作/重试演练，服务保留正常领取、单 owner、CAS、归档和签发路径。
- Rust 当前有 `main.rs` 配置身份测试、`worker_trend62.rs` 注册身份/source 失败测试、各 `*_audit_negative.py` 篡改测试；README 记录 MySQL 命名锁/CAS 历史联调，但未见通用 Rust worker 的可自包含 fake-queue 测试矩阵。
- Python 邻接测试 `tests/test_sealed_historical_books.py` 已覆盖成功提交前不可发布复用索引、签名归档后才允许缓存、发布失败时保留成功结果、未经授权安装拒绝、各类 locator/proof 篡改；`tests/test_central_storage.py` 覆盖 CAS 冲突、归档字节损坏、原子性与只读 MySQL。

**现有覆盖判断**：历史 Python 服务/中心账本不少失败边界已有实测/隔离夹具，Rust 迁移路径文档记录某些 MySQL/NAS 结果但难以靠纯本地构建复现。对未经授权的 Rust 续跑/恢复不要加覆盖或行为假设；只测当前受支持的正常路径。

**建议最小断言 / 优先级**

- **P1**：执行前拒绝错版本/错定义/错账户清单/原始审计失败，且没有创建任何账户输出、签名材料、队列状态变更。
- **P1**：固定 idempotency key 重复提交得到同 run/result；同身份并发两个请求至多一个 owner、CAS revision 单调，仅一套签发对象；另一个请求明确拒绝或取得既有回执，不生成重复账户。
- **P1**：回放、独立审核、seal 任一阶段错误，状态与文件只允许合同规定的原子状态；sealed artifact 所有成员 SHA/byte size 完整核验后才返回，破坏任一成员必须 fail closed。
- **P2**：若当前产品明确不支持恢复，构造未终态任务应拒绝并保留原状态，不因加测试而实现恢复入口。
- **可直接实施**：用内存 fake repository/queue 注入每个正常状态跃迁故障；给 Rust `worker_orders`/队列操作断言输出文件数量、状态序列和签名只在完整核验后发布。真实 MySQL 竞态维持独立 opt-in 工程验收。

### E. 历史范围、签名账本、读回与旧数据兼容

**已知案例与证据**

- `65c78d6e`、`d8caf931`、`a46dcd11`（2026-12-04 历史候选/归档重用）、`9e920c58` 均要求由当前 central delivery、真实签名与完整身份决定可重放对象；旧本地目录或同名策略不能成为当前证据。
- `tests/test_historical_replay_inventory.py` 检查窗口、本金、完整角色、冻结输入 SHA、只读 admitted catalog、污染拒绝及 FSTA 原审计预检；`tests/test_sealed_historical_books.py` 对旧缓存引用、错角色/建置/来源及恢复证明做 fail-closed。
- `tests/test_central_storage.py` 在 opt-in MySQL 测试覆盖 lane 限定查询、旧 body hash、引用恢复、CAS、归档只读和重复 closeout。`docs/research-framework/trend-service-efficiency-20261203.md` 记录曾遇到 132 个任务正文全量筛排造成 10 秒查询超时，修正为限定 lane 后先排序 key/revision，再事务内读唯一正文并核 SHA。
- Rust README/迁移规范确认：签名只认证提交的输入订单与账务一致，不能认证源行情、订单形成或生产采用；大量选样仍用旧签目标，整体服务未正式切换。

**现有覆盖判断**：历史消费/中心存储的 Python 入口测试较强；Rust 迁移 README 有大量差异范围披露。历史结果正式引用必须仍由外部可信安装验签，单纯 JSON 自校验不能证明服务回执。

**建议最小断言 / 优先级**

- **P1**：同名但 comparison/trial/definition/cohort/role/scenario/资金/费用任一不同的签名账都不命中复用；老 schema 缺新字段按合同解释，不能把字段缺失静默当零或成功。
- **P1**：签名、目录、每个账表成员 byte size/SHA、Arrow schema/索引或角色矩阵有一项错误时，客户端 `verify --tables` 不返回可被研究收集器使用的路径。
- **P2**：账户 alias 与物理账户一对多保持同一原始物理证据，但角色映射完整、不得去掉逻辑角色；旧未完成/失败/被替换引用须保留身份链。
- **可直接实施**：为四 lane 通用订单服务增加 Python client consumer 契约测试：伪造重复 role、缺 account、身份互换、签名错和一个归档成员损坏；所有检查均在读取账表/发布指标前失败。

### F. 测试入口与“已覆盖”陈述的范围错配

**已知案例与证据**

- `tests/engineering/README.md` 分类了当前验收与历史工具；Python 面大量测试文件和历史 `tests/engineering/*` 脚本，不等于所有脚本仍对应当前接口。
- Rust 当前 `Cargo.toml` 有运行时依赖和 Cargo.lock，目录 `rust/backtest-service/tests/` 包含大量 integration tests；部分明确由环境变量绑定 NAS 冻结文件/Windows/`QR_*` 路径。Rust README 的基本命令只示例一个趋势 signal 测试，未列出完整默认 cargo 测试命令、必需 fixture 与 opt-in 边界。
- 当前 `tests/engineering/four_lane_order_regression.py` 不是 Git 跟踪文件，因此不能由主干 commit/历史证明已经受版本控制；它只读比较已签参考或在 isolated service 上重放。报告中使用它为测试入口时应明确先提交/登记其冻结样本、用途与运行前提。

**建议最小断言 / 优先级**

- **P0**：公开一个验证分层：`cargo test --locked` 默认纯合成测试必须离线、无需 NAS/MySQL；`cargo test --locked --test <fixture>` 若需要冻结工件必须通过显式环境变量并在缺配置时以清晰 skip/blocker 标记；真实工程验收命令列全并绑定安装/计划/回执 SHA。
- **P1**：建立 commit 清单，确保已采纳金融核心文件有对应 Rust/Python oracle 测试；测试声明“输入合同覆盖”的具体 cohort/角色/情景/权益功能，而不是仅按文件名说 lane 已测。
- **P2**：每项从失败修复形成的测试都指向原历史 commit/报告、失效边界与修复版本，以免测试退化后仍然“通过”错误代码路径。

## 代表历史提交速查

| SHA（短） | 主题 / 关联失效机制 | 相关可执行路径 |
| --- | --- | --- |
| `c23e3626` | EP 基准、精确核对及冻结前版本 oracle | `tests/test_execution_performance.py`、`tests/test_execution_performance_lanes.py` |
| `fcdaa41d` | 数组顺序与空归档兼容 | `tests/test_execution_performance.py`、Parquet tests |
| `0755efb9` / `531e5484` | 操作内输入复用、dtype/格式保持 | `tests/test_machine_performance_evolution.py` |
| `beb6fc0d` / `a5bfc047` | 账户缓存负收益撤回、身份限定 | `tests/test_execution_performance.py`、`tests/test_historical_replay_inventory.py` |
| `da706a2f` | 信号组件缓存和批量复盘认证 | `tests/test_machine_performance_evolution.py` |
| `354edc20` / `79509b91` | 三 lane 回放、任务时钟/复用诊断 | `tests/test_execution_performance_lanes.py`、`tests/test_research_performance_clock.py` |
| `300c845b` | 发布路径解析缓存修订、保持签名输出 | `tests/test_publish_trend_round.py` |
| `309b52b3` / `7249392a` / `41e61b3c` | 趋势签账复用、bounded parallel IO、最终收益按阶段实测 | `tests/test_publish_trend_round.py`、`tests/test_central_storage.py` |
| `9e920c58` | 历史重放审计前置及已签账户严格复用 | `tests/test_historical_replay_inventory.py`、`tests/test_sealed_historical_books.py` |
| `22017353` | 趋势只读行情复用和 Rust 本地资金回放；真实范围仍限代表样本 | Rust native tests、历史冻结账户对照；缺跨账户缓存负向矩阵 |
| `e139d05f` / `4d1baae6` / `2e4fba0d` | Rust 签账复核、通用形成/账户、冻结研究定义接口 | `rust/backtest-service/tests/*`，并应补齐 P0 四 lane 正常入口回归 |

## 可直接交给 Root 的实施顺序

1. **P0：先确认并固定已被用于审查的 `tests/engineering/four_lane_order_regression.py` 到版本控制或改用已跟踪驱动。** 当前工作树中它未跟踪，必须先确认冻结 input/reference IDs、隔离服务版本与预期格数都对应文档，不把当前混合改动当成基线。然后为四 lane 各选择一个真实已签代表格和最小普通合成 fixture，做客户端→Rust runner→独立核验→验签读表的正常入口矩阵；通过时逐字段/类型比较，金融运行仅在已经批准的工程服务计划与独立根执行。
2. **P0：为 `22017353` 新增的共享行情工作做缓存键与账户隔离合成测试。** 固定两个账户和缓存调用计数，覆盖账户状态不同、执行情景差异、行情/窗口/费用/版本变更、重排运行顺序与缓存内容修改；工作量是小型确定性测试，不需要回放研究账户。
3. **P1：给 Rust worker/order normal path 增加 fake repository 故障矩阵。** 验证预检拒绝不产物、幂等提交、owner/CAS 冲突、账本审核失败不签名、seal 成员破坏拒绝。只覆盖当前允许的正常路径，不实现禁用的恢复/续跑。
4. **P1：将 Rust 全链性能计时接到既有工程报告 schema。** 记录 workload（候选角色/周期/情景/账户日/订单量）、冷/热缓存、回放/独立核验/seal/verify 墙钟及 CPU、RSS、exact 比对状态。用固定小样本建立诊断基线，若未有授权的 A/B 基准不要加硬性速度 gate。
5. **P2：把上述各测试映射到根 `AGENTS.md` 性能/执行合同和 Rust README 的验收入口。** README 准确区分默认本机测试、外部工件测试、NAS/MySQL 正式工程验收，以及签名的实际保证范围。

## 工作树保护与审查记录

检查开始时 `git status --short --branch` 显示以下 7 项既有未提交改动：`ops/backtest_service/submit_orders.py`、`rust/backtest-service/src/aer_evaluation.rs`、`rust/backtest-service/src/worker_orders.rs`、`src/quant_research_backtest_service/cli.py`、`tests/test_formed_research_orders.py`、`tests/test_submit_orders_client.py` 和 `tests/engineering/four_lane_order_regression.py`（未跟踪）。本报告不将这些当前修改用于历史结论，也没有执行 Git 清理、金融任务、测试运行或子代理工作。

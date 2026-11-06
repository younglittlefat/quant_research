# 《可组合研究信号层与多 cohort 回测执行层建设需求》审阅意见

日期：2026-10-31。性质：外部只读审阅意见。本文不是需求，也不是授权；不改变暂停状态，不授权实现、安装、重算、PUBLIC或生产恢复。是否采纳由Root按现行规则判断；标注“需用户决定”的事项必须取得用户明确答复，执行者不能自行选择。

审阅对象：[research-signal-and-cohort-execution-requirements.md](research-signal-and-cohort-execution-requirements.md)，分支 codex/signal-cohort-requirements，提交 ee7d09084248864c65791d9ef7535bd00f96b10a，文件SHA256 d187f017c675b5fbc9502bc72655297e13ed2ce6285e682dd951c3e1283a88d7。代码调查基线：main 的 f5774d81edc395c29f0fadf8669a46aff9192386。

文中数字是2026-10-31在上述基线的只读统计或对已有文档的摘录，统计方法见第5节。它们是修订需求的线索，不是验收回执；采用前应按第5节复核。

## 0 结论与处理方式

原文在正确性边界、恢复与验收口径上较完整，“不能做什么”基本没有遗漏。主要缺口有三类：

1. 一个现有身份机制会直接阻断实施（R-01），原文没有涉及。
2. 范围与优先级没有使用项目内已有的成本数据，主攻部分只占一轮研究手写量的一小部分（R-04、R-05）。
3. 若干能从现有代码直接取得证据的工程要点没有写入（R-06至R-15）。

需用户决定的事项：

| 编号 | 决策 | 关联 |
| --- | --- | --- |
| D1 | 信号代码进入全局金融身份（方案A），还是按候选钉住依赖、不进全局身份（方案B） | R-01、R-02 |
| D2 | 本项目各阶段的工程预算额度，以及与“每项≤2小时、合计≤8小时”的关系 | R-03 |
| D3 | 前置筛查拦下的候选是否计入“每轮至少5个不同候选”，以及记录方式 | R-14 |
| D4 | “同一不可变CAS对象在进程内只哈希一次”归为管道还是金融核心 | R-12 |

其余事项建议由执行者直接修订需求文档，修订对照见第4节；修订本身仍属纯文档变更。

## 1 阻塞项

### R-01 新信号模块会改变全部lane的冻结运行时身份（阻塞，需D1）

事实：

- [financial_identity.py](../src/quant_research/continuity/financial_identity.py) 第48–61行：`financial_runtime()` 要求 src/quant_research 下每个 .py 都属于 [financial_core_scope.json](../src/quant_research/continuity/financial_core_scope.json) 的 whole_files、checked_modules 或 pipeline_modules 之一，否则抛出 “unclassified or missing runtime modules”。
- 返回值包含全部 whole_files 的字节哈希和 checked_modules 的检查表达式哈希；`contracts.runtime_identity()` 直接返回这份字典。
- [ledger.py](../src/quant_research/continuity/ledger.py) 第452–457行 `_preflight` 逐键比较当前字典与冻结 `version['runtime']`，新增键或哈希变化都会报 “frozen evaluator/runtime changed”。ledger.py 第494行、[execution.py](../src/quant_research/continuity/execution.py) 第204、285、359、475行有同类的整字典相等检查。
- financial38 已包含 lanes/adapters.py 和 core/nas_paths.py。原文第4节表格中的“adapters内信号provider适配”没有区分 src/quant_research/adapters/ 与 lanes/adapters.py。

后果：signals 等新模块若作为金融文件进入 src/quant_research，所有lane已冻结的version都会预检失败，需要重新冻结或技术续接；此后每改一次共享算子，再重复一次。若把它们登记为 pipeline_modules，则违反“计算目标的代码属金融核心”的现行分类。

两种方案，建议写入原文第3.2节和第4节，并在P0先定：

- 方案A：纳入全局金融身份。代价是每次增改算子都会改变全部lane的运行时身份，并触发相应续接。
- 方案B：复用现有provider依赖绑定，即 `verify_provider` 的 dependencies/dependency_modules、`execution.provider_dependencies` 的严格模式，以及 execution.py 第141行的 `_dependency_receipt.economic_modules`。算子库由每个SignalSpec按SHA声明并钉住，放在 `financial_runtime` 扫描根之外，不进入全局runtime。这样算子升级只影响新spec，旧spec从CAS取回原字节，也自然满足R-02。还需另行设计：G4的code_files一致性如何覆盖这些依赖，以及import边界检查如何作用于CAS依赖。

两种方案都改变“身份如何绑定”，按Round13第44节属于金融核心，须由用户决定，并按原路径执行。

### R-02 共享算子只增不改（建议写入SIG-04）

- 已被任何冻结spec引用的算子版本不得原地修改。修复以新版本出现，spec显式钉住版本。
- 原因：抽成共享实现后，一个缺陷的影响面会从单个provider扩大到全部调用方。只增不改能让旧证据保持可复现，也让B7可以如实统计“活动实现份数”。
- 方案B天然满足这一点；若选方案A，需要在文档中另立规则。

### R-03 工程预算与安装窗口没有落地（需D2）

- AGENTS 2026-10-29 条规定：一次性工程每项≤2小时、合计≤8小时。2026-10-31 条规定：continuous剩余期间冻结管道，年度切换时集中安装并空跑。
- 原文第3.2节只写了“不能由本需求隐含增加工程预算”，P0–P4都没有预算数，按现行规则无法合法开工。建议每个阶段写明预算上限、计时口径和超时处理，并标为待用户批准。
- 建议写明第一个生产使用方。[native-3840-handoff.md](native-3840-handoff.md) 记录，FIRE047之后未开始的新M共818格，其中continuous 36格、年度782格。年度782格是最大的剩余负载，也对应年度切换集中安装的窗口，适合作为B3在P0冻结的主负载。恢复生产仍需用户另行指令。

## 2 范围与优先级

### R-04 信号层只覆盖一轮研究手写代码的小部分，B1分母需调整

统计方法见5.1：

- tools/research/research-* 共91个研究轮目录。每轮中位16个 .py、1,214有效行（P25为834行，P75为1,625行）。
- 文件名含provider的共85个、9,325有效行，平均每轮约102行，约占一轮的8%。tools下全部227个provider文件，中位87行。
- 按文件名启发式分类，结果只看量级：

| 类别（按5.1的匹配顺序） | 文件 | 有效行 | 占比 |
| --- | ---: | ---: | ---: |
| provider、目标、公式、policy | 169 | 15,521 | 12.9% |
| 来源探查与审计 | 339 | 15,892 | 13.2% |
| 返工（repair、correction、_vN、before-、draft） | 253 | 15,364 | 12.8% |
| 复盘、经济摘要、机制解释 | 230 | 17,150 | 14.2% |
| 结案、交付、封存、归档 | 204 | 10,867 | 9.0% |
| 历史与盘点 | 105 | 2,651 | 2.2% |
| study、冻结、合同 | 107 | 14,454 | 12.0% |
| 编排 | 105 | 2,853 | 2.4% |
| 其他（representative、bootstrap、analyze、计数等） | 606 | 25,733 | 21.4% |

- [Round12](research-efficiency-round12-requirements.md) 第2节已实测：计算只占单格闭合墙钟的3%–7%，信号生成占比更小。

推论：

1. 即使B1做到provider代码中位减少50%，一轮手写量也只减少约4%–6.5%。建议把B1的分母改为“一轮研究的全部手写代码（含私有helper）”，provider口径保留为子指标。
2. 存在规则冲突。B1和AGENTS都禁止新增tools/research脚本，而一轮研究目前仍依赖每轮新写bootstrap、source_audit、study、review、finalize等脚本；仅bootstrap*.py就有40份，内容两两不同。新研究恢复时，只有信号层和执行层仍无法在不写脚本的前提下跑完一轮。原文需要二选一：增加“研究轮生命周期固定命令”建设线（建议作为独立需求，复用现有research task/continue），或在第2.3节明确写出这一缺口及其对B1的影响。

### R-05 编译后端（P4）改为带触发条件的默认不做

- FIRE047已知各阶段（[部分时钟](../reports/round13-production-integration-20261021/pause-20261031/FIRE047-partial-timings.json)）：准备480.862秒、M调用和3,179.534秒、完整N 1,789.416秒、PUBLIC 871.354秒，合计约6,321秒；其中计算池2,072.939秒，约占33%。即使池耗时降为0，上述总时最多快约1.49倍，而池内还包含非回放工作。
- Round12第2节：账户执行墙钟86.0秒，CPU只有12.5秒；审计读回墙钟25.1秒，CPU 1.8秒。两者都是IO受限。
- B3要求B/A≤0.80，即快1.25倍。若只靠内核提速k倍，纯回放CPU占工作包墙钟的比例s需满足 1/(1−s(1−1/k))≥1.25。k=10时，s至少约22%。
- 建议P0实测s（取CPU而非墙钟，新算、混合、全缓存三类分别测）。低于按实测k重算的阈值时，P4不启动；第12节的P4改为“触发条件满足才开”。第9节同时给出B3、B4阈值的推导，而不只是列出数值。

### R-06 P1纵向切片建议选AER叠加家族

tools下227个provider（方法见5.2）：91个经aer_actual.prepare（约40%），13个以exec方式加载TrendAccount bridge，FIRE类约45个，股票类约36个。高频写法集中在AER家族：

- 含 `tail(63)` 的96个，含 `.cov()` 的96个
- `min(1., …)` 风险缩放67个
- 含 `available_at` 的29个
- `%20` 调仓23个

原文第5.10节用趋势做示例可以保留，但P1纵向切片以及B1、B7的首个证明，建议选AER叠加家族（Base权重 → 机制调整 → 共同风险上限 → 每20会话形成）。

## 3 技术补充

### R-07 算子按“语义＋数值写法”定义

“不超过Base风险”在provider中至少有三种写法：

- `min(1., base_vol/vol)`，阈值 vol>1e-14
- `min(1., np.sqrt(ceiling/v))`，阈值 v>1e-28 或 TINY
- `.045/risk` 绝对目标（趋势）

前两种数学等价，但浮点结果不同；合并成一个实现会令frozen_targets的exact比较失败。建议：

- 算子身份由语义和数值写法共同决定，后者包括运算顺序、阈值、ddof和年化位置。
- 历史写法登记为具名变体，只供兼容适配层使用；新候选只用一个规范写法。
- P0做AST和写法普查，只抽取有两个以上调用方的写法。这与原文“两个以上实际调用方”一致，但按写法而不是按数学含义计数。

### R-08 SIG-03需要统一的vintage结构和可见性算子

29个provider各自实现可见性判断：`available_at <= cutoff` 之后取tail(1)、tail(2)或tail(3)；有的按month排序，有的不排序；过期窗口有21天、62天、`days*86400`等。建议：

- 规定vintage表的标准列：观察期、发布标识、available_at（带时区）、修订号、值、来源引用。
- 提供公共算子 `visible_asof(table, cutoff, max_age, n_latest, order_by)`，把过期规则和取几期作为spec的显式参数；缺少available_at或时区时直接拒绝。
- 这样，SIG-03中“不把报告期当可得日”就能由机器检查，不必依赖人工审阅。

### R-09 动态bridge的迁移路径

30个provider用 `exec(compile(...))` 按SHA加载bridge，例如 [trend_crossasset_momentum.py](../tools/trend_crossasset_momentum.py)。SIG-01禁止按字符串任意import，但没有规定这批代码怎么处理。建议在SIG-08中写明：新候选只能通过已登记的适配器；旧写法只存在于兼容层并绑定原引用；兼容层不对新候选开放。

### R-10 金样直接取自保存账户

[lanes/adapters.py](../src/quant_research/lanes/adapters.py) 中，ETF（第43行起）和股票（第98行起）的account_tables已包含frozen_targets和formation_receipt。P0的代表金样建议直接从已闭合格的保存账户抽取，不在原环境中重跑旧provider。抽取前需先抽查各执行模型（含period_aer和period_fire）的保存账户确实存有这两张表以及decisions。

### R-11 执行层先合并src内已有的两套管道

continuity/models 下，period_aer*.py约5,560行，period_fire*.py约3,610行，两者有12个同名阶段函数：_read_dependency、compute_batch、install_runtime_binding、pending_read_input、prepare_contract、prepare_pool、prepare_runtime_binding、publish_batch、read_json_compat、technical_continue、validate_saved_delivery、verify_closed_batch。交接页记录趋势8格、股票36格新M都需要新的执行模型。建议BT-01以这两套的共同骨架为起点（同名不等于同语义，必须逐个比对），B7同时统计src内的重复；否则恢复生产后很可能出现第三、第四份管道。

### R-12 NAS元数据IO作为PERF的首要目标（含D4）

- native-3840-handoff记录：FIRE039插桩单格351.24秒中，自身IO为路径解析61.10秒/56,667次、stat 57.57秒/44,862次、read 10.54秒、open 9.65秒，合计约139秒，约占四成。插桩会放大耗时，这个比例只作量级参考。
- [core/nas_paths.py](../src/quant_research/core/nas_paths.py) 的 `resolved_nas_unc` 每次调用都执行 `Path.resolve()`（第14行），且位于financial38，不能改。可做的是在管道层减少调用：先测调用中有多少个不同路径，再决定是否按路径做进程内缓存。它本身是防符号链接和别名的检查，缓存时必须界定失效条件和检查后被替换（TOCTOU）的边界。
- 清单和目录盘点优先用 `os.scandir`：Windows枚举目录时已返回文件属性，DirEntry.stat() 除符号链接外不需要额外系统调用（见[PEP 471](https://peps.python.org/pep-0471/)）。
- `verify_ref` → [adapters/central.py](../src/quant_research/adapters/central.py) 第604行 `resolve_evidence` 每次都对整个文件计算sha256（`storage.file_hash`，按1MiB分块读取），没有缓存。建议P0统计一批内重复哈希的字节量。若采用“同一不可变CAS对象在进程内只哈希一次”，改变的是何时检查而不是检查什么；但central.py属于checked_modules，分类需由用户决定（D4）。

### R-13 跨批流水线作为B3子指标

- 047中M 3,179.534秒、N 1,789.416秒、PUBLIC 871.354秒，串行相加约5,840秒，最长单段约3,180秒。若做到下一批M、本批N、上一批PUBLIC同时运行，理论吞吐上限约1.8倍。
- AGENTS 2026-10-27条已允许PUBLIC修复期间继续已准入的后批M/N，中央写入仍串行。
- 但047最低可用内存为16.74%，接近15%的停派发线，owner峰值约5.35GiB，实际很可能受内存公式限制。
- 建议B3同时报告关键路径耗时和各段之和，并在P0实测重叠是否可行。

### R-14 派发M前加一道只看信号、不看收益的筛查（需D3）

- Round12 R12-7记录：AER225–254、FIRE49–78共300个完整候选，正式替代0个。
- 现有不看收益的检查：[aer_target_checks.py](../src/quant_research/lanes/aer_target_checks.py) 第5行的 `activity`（active_days等），以及 [adapters/admission.py](../src/quant_research/adapters/admission.py) 第12行的return-blind判断。
- 建议在SignalBundle生成后、派发M前运行：活动日与形成次数、换手、与Base及历史候选frozen_targets的重合度（目标路径指纹）。几乎没有动作或几乎复制历史候选的，在付出M/N/PUBLIC成本之前拦下。
- 全程不读收益，不产生曝光，与第2.3节排除的近似回测是两回事。需用户决定：被拦候选是否计入“每轮至少5个不同候选”，以及如何记录（D3）。

### R-15 降低文档阅读成本

第0节要求先读的材料合计约99KB：AGENTS.md 19,868字节（Round12曾定AGENTS≤16KiB）、native-3840-handoff.md 16,515字节、Round13第46节约3,120字节、本需求59,420字节。建议：

- 把SIG、BT、GOV、G、A编号做成机器可读的需求登记（编号、类别、对应测试、状态）；A01–A18用pytest marker绑定，状态由测试结果生成。
- 人读部分增加一页执行卡，论证移到附录。这符合原文“文档警告不能代替回执”的原则。

## 4 建议修订对照

| 原文位置 | 建议修改 | 关联 |
| --- | --- | --- |
| 第0节第4条 | P0冻结内容增加D1–D4的决策状态、P4触发阈值和B1新分母 | R-01、R-03、R-04、R-05、R-14 |
| 第1.2节 | 增加每轮手写代码构成和Round12“计算占3%–7%”的结论 | R-04 |
| 第1.3节 | 增加047分段耗时与上限推算、039自身IO | R-05、R-12、R-13 |
| 第2.3节 | 写明研究轮生命周期缺口，或新增对应建设线 | R-04 |
| 第3.2节 | 增加financial_core_scope.json分类及其对runtime身份的影响 | R-01 |
| 第4节表格 | 明确新模块位置与分类，消除adapters歧义 | R-01 |
| 第5.3节 SIG-03 | vintage标准列与visible_asof | R-08 |
| 第5.4节 SIG-04 | 数值写法变体；只增不改 | R-02、R-07 |
| 第5.8节 SIG-08 | exec bridge的迁移路径 | R-09 |
| 第6.1节 BT-01 | 以period_aer/period_fire的共同骨架起步 | R-11 |
| 第7节 PERF | NAS元数据、重复哈希、P4触发条件 | R-05、R-12 |
| 第9.1节 | B1分母；B3关键路径子指标；阈值推导；B7计入src | R-04、R-05、R-11、R-13 |
| 第10.1节 | P1选AER叠加家族；金样取自保存账户；首个生产负载为FIRE年度cohort | R-03、R-06、R-10 |
| 第12节 | P4改为条件阶段；各阶段预算 | R-03、R-05 |
| 新增 | 只看信号的前置筛查（或列为后续增量） | R-14 |
| 第0节、第13节 | 一页执行卡；需求登记机器可读 | R-15 |

## 5 统计方法

以下统计在main f5774d8只读执行（Linux下用find、grep和Python），接手者可在Windows上用等价的Python复核。不要为复核新建tools/research脚本。

5.1 每轮代码：对 tools/research/research-*/ 下全部 .py，统计“非空且不以#开头”的行数；按轮求和后取中位数和分位数。分类按文件名小写依次匹配下列正则，先匹配先归类：

1. provider：`provider|signal|target|formula|feature|alloc|policy`
2. 来源：`source|probe|fetch|download|vintage|pit|tushare|capture|snapshot|panel`
3. 返工：`repair|correct|recover|diagnos|fix|before-|draft|_v\d|retry`
4. 复盘：`review|econom|digest|summary|mechanism|interpret|report|direction`
5. 结案：`final|closeout|deliver|seal|archive|register|complet|publish|close|adopt|package|bundle`
6. 历史：`histor|inventor|inspect|search|read|novel`
7. study：`study|freeze|contract|plan|spec|setup|design|prereg`
8. 编排：`run|entry|start|stage|wait|parent|continue|execute|launch|driver|common|paths|util|helper`
9. 其余归为other

这是启发式分类，只表示量级。

5.2 provider：tools下文件名含provider的 .py 共227个。家族按文件内容判定：含aer_actual记为AER；否则含 `exec(compile(` 记为bridge（再按TrendAccount等类名细分）；否则含fire或bank记为FIRE类，含stock或ts_code记为股票类。各写法的计数为“含该字面量的文件数”。

5.3 period_aer*、period_fire* 的行数为 wc -l（含空行）；同名函数为两组模块顶层def名的交集。

5.4 时间与资源数字均摘自native-3840-handoff.md及其引用的原件、Round12第2节，本审阅未重新测量。

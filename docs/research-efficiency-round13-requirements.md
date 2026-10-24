# Round13：把 Round12 真正落到生产（分段计时、阶段函数收进 src、单格内去重）

状态：2026-10-21 需求稿，由 Claude 在只读复核 Round12 生产接续（截至 `7490844fc`）后整理，用户已要求按本文执行并做效率 A/B。本文件只描述 R13-1、R13-2、R13-3 三项；其余事项见第 7 节，未经用户另行决定不做。前置背景见 [Round12](research-efficiency-round12-requirements.md)。

2026-10-22 用户执行授权补充：持续推进原生480定义/3840格；证据充分的阻塞格保留分母、不计完成。先合并桥字段修复、N和PUBLIC迁入src，完成保存格全部字段（含非金融字段）比较、全部下游到写入前屏障及A/B，再一次技术续接，仅续接AER244-04成功M的保存尾部，不重算M、不计正常样本。其后两个正常格阶段表→归因→R13-3；推进AER并建立/标定FIRE，每模型先满5正常样本再扩量；趋势和股票来源修复独立推进。

常设授权：金融源码SHA不变、门/基准/计数/历史原件不改、保存格exact且A/B通过、不涉及第7节时，顺序/兼容/效率调整自行决定、事后报告。仅违反这些条件、要改经济/科学门、实施第7节或需要付费/权限/改范围时询问。guarded owner运行期间不另启pytest或Python；同类错误第二次出现纳入预检/src机制。状态JSON是唯一进度来源，每里程碑提交；每10格或每日简报。归因完成后以实测写第7节流水化、批签署、守卫/环境的节省及风险建议，用户决定是否实施。本补充覆盖第8节所需最小顺序调整，其余原文和验收门槛保持。

## 0. 为什么要有 Round13

Round12 的工程部分做了，A/B 也测出了提升，但三处没有进入生产：

| 现象 | 证据 |
|---|---|
| 仍在逐阶段写脚本、整文件复制 `_vN` | `10b4fc6f3..7490844fc` 期间只闭合 3 格，`tools/research` 新增 40 个脚本、8,785 行，`src` 只增 475 行。`read_original_AER_current_runtime_saved_books` 到 v5，`execute_original_AER_current_runtime_solo` 到 v4，`bind_original_AER_current_runtime_solo_review` 到 v3，三个 `prepare_*_spec*.ps1` 到 v2/v3。v4→v5 只把 `archive_..._parallel_io_v1` 换成 `_v2`（2 行），却复制了 539 行。根因是脚本里硬编码了其他代码文件的路径和 SHA，底层一改就要连锁复制上层 |
| `cell_pipeline` 只是外壳 | `cell_pipeline.run_cells` 按 spec 依次 `exec_module` 冻结的 `tools/research` 脚本，阶段逻辑仍在脚本里，不在 `src` |
| 整格 42% 时间无人知道花在哪 | AER244-01 正常整格 2454.63 秒：Pool 76.38（3.1%），M 调用 519.00（含 Pool），N 至归档 153.10，PUBLIC 全外钟 751.58（含 Root 等待 81.03），其余 1030.95 秒（42.0%）没有分段计时。`tools/measure_native_fullflow.py` 只记开始和结束 |
| 已验证的去重没用在生产 | 机器链 A/B 里"完整 session 物化"一项 174.80→23.89 秒（5 格），写入回读 111.17→78.42 秒；生产 PUBLIC 阶段仍为 589.92（AER244-01）、487.29（AER244-02）、621.88 秒（AER243-05），与固定基准 584.56 秒持平。已知单格 PUBLIC 至少 9 次全任务物化（AER24303：wrapper 6 次 `require_session`＋binder 2 次＋API 1 次）；同一 operation 内复用的组件 A/B 已有 133.86→103.92 秒（−22.37%）的证据 |

## 1. 不变的约束（任何一项需要改变都先 STOP 问用户）

- Round12 实施节记录的 38 个金融源码（runner/markets/lanes/core）SHA 不变；经济规则、资本、费用、真实 Base、必要控制、PIT、周期、功效、科学与生产门不变。
- 原 Gate、首五基准、失败/恢复计数、journal/index 前缀和全部历史原件不重置、不改写；版本变化走原技术续接、代表七步、版本漂移 STOP 与 recover。
- 全部大产物直存 NAS，无本地 scratch 或回退；Root 单人、无 subagent；单 Pool、最多 3 个 Python worker；一个 main 工作区；Backtesting/imported75 延后。
- 每格仍逐格闭合：Root 逐格签署、逐格 PUBLIC。跨格批签署、流水化、守卫作用域和专用环境都不在本轮（第 7 节）。

## 2. R13-1 整格分段计时

**目标：** 每个正常整格都有完整的阶段时间表，能回答"时间花在哪"。

**做法：**

1. 在 `src/quant_research/continuity/` 新增 `cell_clock.py`，提供 `span(cell_id, name, **counters)` 上下文管理器和对应 CLI：`quant-research cells clock --cell ID --span NAME --start|--end`，供 PowerShell 侧的 Root 步骤调用。所有 span 追加写入该格现有整格时钟目录（NAS），只追加、不改写。`tools/measure_native_fullflow.py` 的开始/结束语义保持，改为调用同一模块。
2. 顶层 span 依次为：
   - `prep`：spec 冻结、M 前完整 NI 读取、M 前归档；
   - `root_m_sign`：鲜 CP、本人读取与签名；
   - `m`：其下嵌套 `m.pool`、`m.ni_read`、`m.audit`、`m.archive`；
   - `n`：其下嵌套 `n.numeric`、`n.archive`；
   - `root_review`：读复盘包、写六字段、typed 采用；
   - `public`：其下嵌套 `public.context`（鲜 CP/hour/guard）、`public.session_materialize`（每次一个子 span，并计数）、`public.binder_read`、`public.record_deliveries`、`public.archive`、`public.readback`；
   - `final_closure`：六包、编号与 CAS 回读、本人最终采用；
   - `bookkeeping`：状态 JSON、文档、Git 提交。
3. 相邻顶层 span 之间没有被任何 span 覆盖的时间，自动记为 `root_turn`，即 agent 思考和往返时间，单独列出，不并入任何阶段。
4. 每个 span 记录墙钟、CPU、可用的计数（物化次数、读写文件数和字节数、SQL 调用数）。span 写入本身计时，总开销必须低于整格墙钟的 1%。
5. 闭合时生成该格的阶段表，摘要写入 `reports/native-period-status.json` 的 `last_completed_cell.stage_table`。

**验收：**

- 之后 2 个正常整格：顶层 span＋`root_turn` 之和等于整格墙钟（误差 <1 秒）；`root_turn` 单独报告；PUBLIC 至少拆出上述 6 个子项，并给出物化次数。
- 计时开销 <1%；38 个金融源码 SHA 不变。
- 不改变任何 Gate 判定，只增加观测。

## 3. R13-2 阶段函数收进 src，依赖经 spec 注入

**目标：** 跑新格、改实现都不再新增或复制 `tools/research` 脚本。

**第 0 步：导出实际调用链。** 从 AER244-03 的 M/N/PUBLIC spec（`entrypoint_ref`、`request_ref`）和各脚本的 import、`load()`、硬编码 `GUARD`/`archive_path` 出发，列出当前生产一格实际调用的全部文件及版本，提交到 `reports/round13-*/call-graph.json`。以下仅为预期，实际以清单为准：`prepare_current_original_AER.py`、`execute_original_AER_current_runtime_solo_v4.py`、`read_original_AER_current_runtime_saved_books_v5.py`、`bind_original_AER_current_runtime_solo_review_v3.py`、`close_saved_AER_solo_financial_cell.py`、`close_current_AER_native_append_tail.py`、`adopt_*`、`validate_*`、`admit_current_AER_archive_transport_v2.py`、`prepare_current_AER_*_spec*.ps1`、`Root_sign_*.ps1`、`archive_exact_batch_catalog_parallel_io_v2.py`、guard31。

**做法：**

1. 新增 `src/quant_research/continuity/models/period_aer.py`。每个阶段一个函数，签名统一为 `stage(ctx, request) -> result`：`prepare`、`execute_m`、`read_saved_books`、`run_n`、`build_review`、`bind_public`、`close`。逻辑从上面清单的最新版本迁移，行为逐项不变。
2. 新增 `continuity/stage_context.py`。`ctx` 由 `cell_pipeline` 按 spec 构造，持有已校验 SHA 的依赖：`archive`、`guard`、`validator`、`numeric`、`clock` 等。阶段函数**禁止**写死其他代码文件的路径或 SHA，只能通过 `ctx` 取依赖。
3. spec 升级为 `research_cell_batch_v2`：
   - 每个阶段用 `function_ref = {module, function, stage_version}` 指向 `src` 中的函数，由 pipeline 校验该模块文件 SHA；
   - 新增 `dependencies = {name: {module_ref: 三键引用, function}}`；
   - v1 spec 继续可读，旧格可原样复现。
4. **版本演进规则：** 阶段逻辑修改时，改 `src` 里的函数，并提高该模块的 `STAGE_VERSION`，由 Git 提交与模块 SHA 共同标识；不复制文件、不新增 `_vN`。只更换依赖实现时（例如归档 v2→v3）只改 spec，不改任何阶段文件。
5. 现有 PowerShell 步骤改为 Python CLI：`quant-research cells spec --model period_aer --cell ID`、`cells sign --cell ID --stage NAME`。引用一律以工具原返回的 JSON 三键对象传递，不手工改写路径或斜杠。
6. **预检补齐 Round12 之后出现的失败类别，并为每类加真实失败 fixture：**
   - profile 副本路径与首格原路径不同；
   - 引用被手工转成斜杠路径；
   - spawn 缺固定 hashseed 等环境字段；
   - N 接受证书的 `reader_ref` 指向旧读取器；
   - 严格读取器收到两字段引用；
   - 阶段名配置错误；
   - 写入后的比较不对称。
7. 旧 `tools/research` 脚本保持原字节作为历史，不修改、不删除，但不再新增。
8. 迁移按原技术续接进行：对至少 2 个已闭合格（AER244-01、AER244-02）用 saved-result 模式，以新 `src` 函数复现原输出——完整 NI、全部 63 表的 dtype/值/NULL、复盘与 PUBLIC 财务载荷 SHA 必须 exact，新增资金重放为 0。然后才用于新格。
9. AER 完成后，FIRE 先按同样结构写 `models/period_fire.py`，再开始 FIRE 标定。

**过渡期规则：** 迁移完成前可以继续用现有冻结脚本跑格，但**不得**新增或复制任何 `tools/research` 脚本。若某阶段需要修改，先把该阶段迁入 `src` 再改；做不到就 STOP 问用户。

**验收：**

- 迁移完成后，同一模型连续 ≥5 个正常格，`git diff --name-status <round13_base>..HEAD -- tools/research` 不出现新增或修改的 `.py`/`.ps1`。
- 依赖替换测试：用 fixture 把 `archive` 换成另一实现，只改 spec 即可运行，阶段文件 SHA 不变。
- `src/quant_research/continuity/models/` 中不出现用于断言其他代码文件的 64 位十六进制 SHA 字面量（测试 fixture 除外）。
- 2 个已闭合格 exact 复现；速度 A/B（第 5 节）配对中位 B/A ≤1.05，即不得明显变慢。

## 4. R13-3 单格内去重（以 R13-1 的数据为准）

**范围：** 只在单格之内去掉重复工作，不跨格合批，不改变逐格签署和逐格 PUBLIC。

**做法：**

1. 先用 R13-1 在 2 个正常格上测出 PUBLIC 与 M 各子项的时间和物化次数，在 `reports/round13-*/attribution.md` 写明耗时最多的两个非 Root 子项。只优化有数据支撑的子项。
2. **session 物化去重：** 把已验证的 operation 内复用从 `_workload_operation` 扩到一个阶段的 wrapper＋binder 读取（同一 operation 边界，保留 stat 签名和 deepcopy 保护）。
   - 不跨 Root 等待、不跨归档、不跨 API 事务；
   - 写入 API 前最后一次检查仍为鲜读；
   - 目标：单格 PUBLIC 物化从 ≥9 次降到 ≤3 次（前置读取 1、写入前鲜读 1、API 自身 1）。
3. **内存算 SHA：** 核实当前生产 runtime（Source185）的 M/N 账户写入是否已走 Round12 的 BytesIO 内存 SHA 路径；没有则按原技术续接接入。每账户全表回读保持不变。
4. 其他候选优化（例如 `record_deliveries` 内部）必须先有 R13-1 的归因数据，再另开 A/B。

**验收：** 第 5 节 A/B 通过；物化次数按 R13-1 计数确实下降；财务载荷 exact。

## 5. A/B 协议（R13-2、R13-3 共用）

1. **同输入：** 用已闭合格的保存结果（至少 AER244-01、AER244-02），在工程 fixture 的中央账本或只读模式下运行，不向正式中央重复写 PUBLIC，不新增完成格。
2. **A 是当前生产入口，B 是新实现。** 每臂新进程，Python 环境、hashseed、数值线程固定；顺序 AB/BA/AB 至少三对，方差大时增至五对；只报告实际运行，不挑样本。
3. **记录：** 每臂墙钟、CPU、R13-1 全部 span、物化次数；报告各臂原始秒数、配对比值、中位数和各子项中位数。
4. **正确性：** 完整 NI、原审计字段、全部表 dtype/值/NULL、复盘与 PUBLIC 财务载荷 SHA 全部 exact；任何差异即 STOP，不采用。
5. **事前门槛：**
   - R13-3 目标子项：配对中位 ≥1.10 倍且每对 B 都更快；
   - R13-2：配对中位 B/A ≤1.05；
   - 不通过就保留失败记录，不采用。
6. **生产观察：** 采用后，同模型前 5 个正常整格各附阶段表，报告整格中位数与 AER244-01（2454.63 秒）的差异。这只是观察，不称 A/B 倍率；不外推剩余工期。
7. **成本单列：** 开发、准备、失败和返工耗时单独记录，不藏进倍率。

## 6. 合规检查（验收依据，Claude 会只读复核）

`round13_base` 为本文件所在提交；`round13_migration_commit` 为 R13-2 迁移完成的提交，写入状态 JSON。

| 编号 | 检查 | 通过条件 |
|---|---|---|
| C1 | `git diff --name-status <round13_base>..HEAD -- tools/research` | 不出现新增的 `.py`/`.ps1`（A）。`round13_migration_commit` 之后连修改（M）也不得出现 |
| C2 | 全仓新增文件名 | 不出现 `_v[0-9]+\.(py\|ps1)$` |
| C3 | `src/quant_research/continuity/models/` | 无用于断言其他代码文件的 64 位 SHA 字面量 |
| C4 | `reports/native-period-status.json` | R13-1 之后每个正常格都有 `stage_table`，各项之和等于整格墙钟，`root_turn` 单列 |
| C5 | 38 个金融源码 | SHA 与 Round12 实施节记录相同 |
| C6 | `reports/round13-*/` | 每个 A/B 有至少三对原始秒数、exact 校验结果和事前门槛判定 |
| C7 | `AGENTS.md` | ≤16 KiB，无进度前缀 |

## 7. 本轮不做（需要用户另行决定）

- 跨格流水化：审阅第 k 格时后台计算第 k+1 格。
- 跨格批签署和批量 PUBLIC。
- 守卫作用域收窄到本任务进程树、专用运行环境、生产跨格常驻 worker。
- "路径属于冻结身份"规则的调整。
- 近似探索层和统一信号层（Round12 R12-7）。

## 8. 执行顺序与汇报

1. **R13-1：** 实现并在接下来 2 个正常格上产出阶段表，提交 `attribution.md`。
2. **R13-2（AER）：** 调用链清单 → 迁移 → 2 个已闭合格 exact → A/B → 技术续接 → 用新入口跑格。
3. **R13-3：** 按归因数据去重 → A/B → 技术续接。
4. **R13-2（FIRE）：** 完成后开始 FIRE 标定。

每个里程碑单独提交，并在 `reports/round13-*/README.md` 追加一张表：做了什么、A/B 原始数字与门槛判定、exact 结果、`tools/research` 新增脚本数、已闭合格的阶段表、失败。只报告实测范围，不外推。

## 9. 本稿交付记录

2026-10-21 新增本文件；未修改其他文件，未运行回测或任何计算进程。

## 10. 2026-10-22 用户纠偏：以闭合格为主线

本节为用户最新执行指令，优先于上文及旧协议中冲突的计时、扩样、顺序和汇报要求；旧证据保留，不继续执行被本节取消的配对。

新 goal：持续执行 quant-research 原生480定义/3840格，直到全部闭合；无法闭合的格以证据归为阻塞、保留分母、不算完成。主线是闭合格；工程改动只为提高闭合速度服务，每项要有实测的节省目标和时间上限，超时就回到主线。

顺序：244-04 → 剩余 AER → FIRE（先建 period_fire）→ 其余 lane。

正确性硬门不变：38 金融源码 SHA、经济规则、全部门/基准/计数/历史原件不变；迁入 src 的阶段须在保存格上全字段 exact，并跑通下游到写前屏障。计时按改动性质分级。

大产物直存 NAS；Root 单人、无 subagent、最多3个 worker、一个 main 工作区；tools/research 不增不改、不建 _vN；第7节不实施。状态 JSON 是唯一进度来源；里程碑提交；每10格或每日简报。Backtesting/imported75 继续延后。

1. **计时分级，取代原来“所有改动都 AB/BA/AB”的规则。** 纯迁移或兼容修复（目的不是提速）：全字段 exact 是硬门；计时只做每阶段每格1对回归检查，B/A ≤1.10 即通过，超过才补做 AB/BA/AB。以提速为目的的改动：AB/BA/AB 三对，配对中位 ≥1.10 且每对 B 都更快才采用。不再因比值波动自动扩到五对，也不做确认组，除非测量期间确实发生了已知干扰。
2. **现有证据已足够。** 两格 N、244-01 的 PUBLIC 五对、244-02 的 PUBLIC 一对，都全字段 exact 且没有退化。停止剩余的计时配对，只补完尚缺的正确性检查（真实 src 入口、准备、签署分支），然后做一次技术续接，补完244-04的保存尾部，转入正式格。244-04成功 M 不重算，恢复格不计正常样本。
3. **R13-3 不用等两个正常格。** 保存格夹具已测出 PUBLIC 每臂约390秒、10次 session 物化、10368次目录查询，这就是去重目标：把物化降到 ≤3次，同一只读操作内复用连接。按提速规则做 A/B 后采用。正常格的阶段表照常记录，用来看 Root 回合等真实开销。
4. **工程夹具必须从结构上写不到生产路径。** 夹具的所有输出根指向独立的 NAS 测试目录，生产状态对夹具只读，不再靠拦截别名来防误写。
5. **降低 MySQL 连接和查询量。** 本机还在跑实盘交易调度，端口耗尽（Windows 10048）会影响整台机器。生产读路径同样用连接复用；实盘调度运行期间（含 A 股交易时段）不做重度工程测量。
6. **汇报减负。** 一个里程碑提交一次；README 每个里程碑写一两行，加原件引用即可，不必每完成一对配对就提交。旧详细记录保留。
7. **节奏。** 技术续接完成后，每格用固定入口连续推进，下一格提前备好。任何工程项连续2小时既没让闭合变快、也没闭合新格，就停下来写一段诊断（卡在哪、还要多久、建议怎么做），然后回到闭合格。正确性硬门仍不得绕过；遇硬门无法继续时保全证据、如实记录阻塞。

## 11. 2026-10-22 用户定点授权：AER243-01 历史计划引用

用户答复“授权这一项定点引用更正”。范围仅为已注册 AER243-01 的 `campaign/plan.json` 与原零账户续接回执中的 `AER243-01-plan-preview.json` 这一关系：两份原文件 SHA 和字节完全相同，差异早于 Source187。保留两份计划、原回执和全部历史；通过原技术续接及现有 session CAS，向独立 `logical_reference_corrections` 字段追加更正引用，原 provider 绑定修复列表完整保持，验证器只识别已钉定的这一份授权证据。

本项是第7节路径身份规则的单项授权例外；通用 `_same_ref` 的路径＋SHA 校验不改，其他关联和第7节其余事项仍不实施。金融源码、经济/科学门、全部基准、计数、旧失败和已完成账户不变；不重放资金，不重复 PUBLIC，不新增完成格。按第10节兼容修复计时分级，以保存格全字段 exact、其他路径仍 STOP 和原技术续接后的真实进度检查为门。独立工程更正链只作测试，不能登记到生产。

本项目标是解除已有进度 STOP，无提速主张；设两小时时限。原件、事前协议、回归 A/B、字段核验、技术续接和追加登记结果见 `reports/round13-production-integration-20261021/authorized-reference-correction.json`。未通过验证前保持 STOP，授权不扩大为同 SHA 任意换路径。

执行中在追加登记前发现旧 provider 绑定修复列表有未按 schema 过滤的消费者，因此中止自己的 owner。中央核对 Source188 已登记，引用更正未写、比较和交付未变；按原 API 补完其续接尾部，不回滚历史。修正位置后以 Source188 为实际 A 入口补做一对兼容回归，16 项检查覆盖独立字段、幂等登记及拒绝工程链进入生产；后续 Source189 仍走原技术续接。原中止、恢复和返工开销单列，均不计正常样本或新增闭合格。

## 12. 2026-10-22 复核后指示：连续正常格与上线前整链检查

本节优先于第10节中冲突的工程顺序。主线为完成全局进度只读核验后，按已准备的 AER 队列逐格执行 M→N→经济复盘→PUBLIC→闭合，提前准备下一格。先取得两个正常格的完整阶段表；在此之前，只有实际阻塞主线的修复可以作为新工程项。

任何会写真实中央账本的操作（技术续接、版本登记、更正追加、PUBLIC），上线前必须先在独立夹具中央执行同一条完整链，覆盖所有下游读取方。夹具结构性隔离和生产只读要求不变。Source188 中途停止、版本已登记而更正尚未写入的返工单列，不以局部检查代替整链检查。

src 改动攒批；除非阻塞主线，不为单项改动做技术续接。待上线改动（包括通过验证的 R13-3）合并为一次续接。状态投影的 research_state、round13.production_adopted、migration_commit 以实际生产入口为准：244-04 已使用 src N/PUBLIC，登记其 Source187 上线提交，自该提交严格检查 C1；M 仍为冻结旧入口，不能标为全部迁移完成。

记录全局核验的实际耗时；若每批必跑且超过10分钟，将其列入阶段表和工程候选。两个正常格后按实测归因选择下一项：root_turn 占比大时做“一格一个命令”（一个 owner 内 M 到闭合，Root 仅在两个必须签名点介入）；PUBLIC 机器时间大时做 R13-3 去重。提速仍须原 AB/BA/AB 门，验证后同其他待上线项合并续接；不实施第7节其余事项。

两小时规则从244-04实际闭合时间起算：两小时内没有新增闭合格就写诊断，包括卡点、已知与未知耗时、尚需工作及建议。README 每个里程碑一两行附原件引用；工程准备、失败和未知等待如实分列，不充当正常格或全局验收。

## 13. 2026-10-22 用户决定：保持全部字段 exact，保留当前阻塞

用户答复“保持全部字段 exact，保留当前阻塞”。不批准“原追加＋原恢复尾部”与 src 修复之间8个非金融回执字段的比较例外；NI、账表、财务、业务字段及非金融字段全部 exact 的硬门继续有效。原提案、失败原件和已验证的状态效果完整保留，不以状态效果 exact 代替成功回执及全链验收。

当前追加 A/B 未准入，src 修复仍未上线；生产保持 Source189，未登记生产 Source190，不恢复工程、回测或生产中央写入。目标保持 blocked，原生480定义/3840格分母及已核验闭合数不变；阻塞不算完成，也不将所有剩余格笼统归为阻塞。决定及改前文档已归档 NAS，引用见 `reports/native-period-status.json` 的 `goal_execution_block.decision_ref` 和 `reports/round13-production-integration-20261021/append-blocker-diagnosis.json`。

## 14. 2026-10-22 用户定点授权：追加链回执兼容例外

用户随后答复“好，授权你例外，继续你的目标”。本节仅替代第13节对此项例外的拒绝，旧决定及原件保留。A 为冻结的原追加脚本加原恢复尾部，B 为 src 追加修复；限于保存 AER244 四格迁移比较及同一修复的后续准入。仅成功回执顶层的 schema、original_request_ref、original_postwrite_failure_ref、same_original_append_only_verified、original_postwrite_failure_preserved、original_nonprovider_body_hash_exact、wall_seconds、human_seconds 共8项允许逐项记录差异，不删除原件或省略相应核验义务。其他全部字段，包括 NI、账表、财务及业务载荷，仍须 exact；不是通用非金融字段豁免。

按兼容修复规则先做同输入1对，B/A ≤1.10；超限才补原 AB/BA/AB。所有真实中央写入先在结构隔离的 NAS 夹具跑通完整同链和下游，验收后合并一次原技术续接，回到连续正常格。不得以本授权放宽金融38 SHA、门、基准、计数、历史或第7节边界；无 subagent。工程项限时2小时，未通过则保存诊断，不自动重试错误或直接上线。授权原件、事前协议及后续结果见 `reports/round13-production-integration-20261021/append-receipt-exception.json`。

## 15. 2026-10-23 用户定点授权：两格 N 工程引用的极小存储例外

用户答复“允许这两格的极小存储例外（推荐）”。仅限保存格 AER244-01、AER244-02 的真实 src N 有限验证：每格各新增一份不超过 2 KiB 的本地 JSON，仅含 NAS 结果、归档和时钟引用；并允许原 NAS 工作目录下对应的专用测试子目录。其他工程产物仍直存独立 NAS 测试目录，生产中央只读；不授权资金重放、正式 PUBLIC、改路径身份、改守卫范围或其他第7节事项，金融38 SHA、门、基准、计数和历史原件保持。

首格验证启动时原守卫发现新出现的未授权 Python 进程；之后 owner 已不在进程清单且工具句柄丢失，准确退出时间和退出码未知。没有阶段结果或新增本地引用文件，不计验证成功、正常样本或完成格。不自动重试同错；保持原 STOP，待核实外部进程状态变化后再续，期间推进独立原生历史 NAS 回读对账。授权、原日志、进程证据和改前文档见 reports/round13-production-integration-20261021/N-authorized-storage-and-guard-STOP.json。

## 16. 2026-10-23 执行纠偏：沿用原守卫的精确实例人工检查

原 guard31 已有 Root 实际读取当前完整 CIM tuple 与父进程、生成新不可变回执并由请求绑定的机制；这不是更改守卫代码、允许角色或第7节守卫范围。此前把重启实例的回执更新也当作必须等待的边界，过于保守。本次 API77324 的原始命令 SHA 与已批准 API2188 完全相同，实际父命令明确进入 D:/git/backtesting，其他 Python 已退出；Root 完成实际检查后只登记这一出生时间/PID/父进程/可执行文件/命令 SHA。旧回执不改、未来或未知实例仍 STOP，不新增项目、研究 worker 或进程族豁免。

完整 CIM、父进程及验证原件直存 NAS。既有守卫要求旧根目录下的1541字节运行前进程摘要，此为必要操作输入，不是账户、财务数值、日志或本地 scratch；两格 N 的输出指针例外仍使用0份。原守卫当前精确扫描已通过，但不代表 N 有限验证、资金准入或正常样本通过；交易调度/A股时段不启动重度工程测量，继续历史格闭合。证据及改前文档见 reports/round13-production-integration-20261021/current-API-exact-instance-reinspection.json。

## 17. 2026-10-23 复核后调整：精简投影、50格增量补证与恢复新格

用户要求立即精简唯一状态 `reports/native-period-status.json`，只保留当前摘要及批次/NAS引用，UTF-8小于10,000字节。顶层confirmed、remaining及lanes与machine_verified_closure保持一致；尚未机器核验的全局/其他lane为null，不以历史关联数填充。旧完整状态及旧关联数归档NAS，不删除批次原件。每次写状态前检查大小与计数一致。

历史补证每批50格（最后不足50按实际），原账户NI、全部账表、原有效复盘及原生成员/周期仍逐格机器检查；Root每批抽1—2格完整核对。每批末仅核本批新增格，累计每10批或AER结束再做全量；NAS恢复阶段结束也做一次全量交接检查。既有成功回读直接复用，不重算金融、不重复PUBLIC；不足、失败、未知不计闭合。旧十格批68的10份成功原件纳入首个50格批，不重复加数。

对剩余770格逐格分类：NAS可恢复、尚无对应注册比较而需新M、原生范围外、有原失败证据的阻塞，分类和时间估算写状态并引用原件。原生分母内范围外应为0；范围外历史产物另列，不缩分母。NAS已完成交付记录只是可恢复线索，须通过完整回读才闭合；无注册不等于数据或新格准入已通过。估算区分NAS回读机器时间、新M完整周期和未知阻塞，列样本范围，不把旧年度9NI速度当连续/特殊模型的实测速度。

可恢复格完成后，合并R13-3 PUBLIC物化10→3、N修复与新格入口准入问题，一次原技术续接；原金融38SHA、科学门、首五基准、计数、历史及写前完整夹具链保持，然后恢复新正常格。之后先建period_fire，再核验FIRE原进度及NAS可恢复数量。工程测试不增加正式闭合或正常样本。

所有报告区分闭合与科学合格；目前9个原实现要求未通过、仅允许描述性补证的闭合格单列。其余闭合格也不默认合格，科学活动、功效、风险收益及正式替代门沿原回执；新增科学晋升为0。此调整不授权第7节其余事项、批签署、流水化或放宽守卫。证据入口：reports/round13-production-integration-20261021/status-slimming-and-AER-classification.json。

## 18. 2026-10-23 复核后调整：全lane廉价格优先与五格流水化试点

本节为用户新指示，优先于第7、10、12、17节中冲突的执行顺序、收尾频率与流水化限制；其他正确性、原STOP、存储、身份和守卫约束保持。Root单人，无subagent，最多三个Python worker、一个main工作区，Backtesting/imported75继续延后。用户所称剩余247格为此前快照，实际数量以唯一状态投影为准；已通过的历史补证不重做、不重复计数。

1. AER剩余NAS可恢复格做完后，先对FIRE、趋势、股票各运行一次原进度核验，分别计数NAS可恢复、需新M、原生范围外、有证据阻塞四类。有效NAS格先批量恢复，再进入新M阶段；原生分母内范围外不用于减分母，来源缺口、原失败和不完整回执保留。全lane工作量和工期估计区分已实测恢复速度、适用模型的新M速度和未知项，不用旧关联数冒充闭合数，不以AER年度9NI速度外推所有执行模型。FSTA的全局进度也须以原机器检查为依据。
2. 新M是剩余工期主体。合并续接上线R13-3、N修复和新格入口准入后，先跑五个正常格、补齐适用模型原首五基准；旧样本、原key和计数保持，不清零重建。将AER245-03约387秒准备阶段细分到实际子阶段，分别记录机器时间、Root等待和整格外钟。新M阶段每五格更新状态、README并提交；中央每格原登记、原签署和失败原件的及时保全不延后，批内详细计时留NAS。
3. **用户授权第7节跨格流水化的有界五格试点。** Root审阅第k格时，后台只运行第k+1格M/N；中央账本写入仍由Root串行执行。后台worker须登记在原守卫中，不能放过未知进程、缩窄守卫范围或绕过原准入。如果第k格复盘发现影响同模型的实现错误，第k+1格结果作废并保留为失败，修复后按原机制重算，不沿用受影响产物。先试五格，用整格外钟及每小时闭合格数对比，再依据结果决定是否扩量；未完成试点不得写成已扩量或已提速。
4. 批签署、批量PUBLIC、专用环境、一般守卫范围变更和路径身份规则变更仍未授权（第11节已有定点引用更正除外）。工程速度变更按第10节三对AB/BA/AB、exact及事前门槛验证；试点另记录真实并发、Root审阅与失效重算成本。原38金融SHA、经济规则、全部门/基准/计数、历史原件和下游写前屏障保持，重度工程测量仍避开实盘调度时段。

本次修改前文档、工作契约、状态及执行元数据已保全NAS并回读SHA，见 reports/round13-production-integration-20261021/all-lane-NAS-first-and-pipeline-authorization.json。当前仅登记顺序和五格试点授权，不宣称流水化实现或性能验收完成；状态计数仍由实际批次验收更新。

## 19. 2026-10-24 用户授权：一次90分钟新M续验

用户允许一次90分钟续验。本次窗口自2026-10-24 07:37:01至09:07:01（Asia/Shanghai），只用已备好的执行前NAS夹具补M全字段A/B及真实src准备、签署分支的写前检查，不新增功能或框架；全部正确性硬门、原STOP、守卫及生产未采用状态保持。未通过不得恢复正式新M，达到窗口上限则保全诊断。原文档保全及授权原件见NAS source191-new-M-admission-20261024-attempt01/authorized-90-minute-continuation/authorization.json。
## 20. 2026-10-24 用户复核纠偏：新M准入即主线

用户明确：当前已无可继续的NAS恢复主线，新M准入本身就是主线。第10节工程连续两小时停止规则仅适用于还有其他主线可做的情形；本次不再因两小时或第19节90分钟窗口而停止准入，改为每两小时写一次实际进度诊断并持续推进。所有正确性、原STOP、存储、单Root无subagent及最多三个worker等硬门保持。

顺序为AER的M全字段A/B和12NI准入，然后建立period_fire。准入后将R13-3、每五格提交一次、准备阶段细分归因及有界五格流水化试点合并为一次原技术续接；先取得五个正常格，保留原首五基准和计数，再报告实测单格分解及1704个需新M格的工期估计。未实测模型单列未知，不以AER年度9NI速度代替。

129个阻塞格按真实原因分类，列各类格数、原证据及是否需要用户决定；路径和SHA相同但引用顺序不同等差异单列，不自行放行。核查股票58个已闭合格是否受whole dailyBase未准入限制；受影响的格单列限制、保留分母，不报告为无保留闭合或策略合格。原文档已先保全NAS authorized-90-minute-continuation/round13-before-admission-mainline-correction.md。
## 21. 2026-10-24 用户定点授权：独立 Base 模型准入与第二次协调

用户答复“授权独立 Base 定点准入”。范围仅为只读原准备实际导出的 AER2024_true_Base3_054ad8556b 合同；新增明确授权的模型准入分支，原普通追加和纯 runtime 修复分支保持。旧模型、原门槛/首五基准/成功失败未知计数和历史全部保留，新模型按原规则标定。保存格含非金融字段全字段 exact、分级 A/B、真实 src 准备/签署与全部下游写前屏障、隔离 NAS 夹具中央同一完整链及原技术续接仍为上线硬门；未通过前生产 STOP。不授权字段豁免、通用路径或守卫规则变化。

用户另答复“允许再协调一次 30 分钟”：仅可向现有任务「优化 Lie Detector 仿真器」发送一次协调，请其及子任务在当前测试完成后暂缓新的 Python 验证30分钟；不终止进程、不改守卫、不让其参与回测。此授权尚未发送，待夹具与 A/B 可立即启动再用。授权、改前文档与原提案直存 NAS authorized-90-minute-continuation 下 true-Base-model-admission-user-authorization.json、second-thirty-minute-coordination-user-authorization.json；实现及采用状态单独记录。
## 22. 2026-10-24 用户纠偏：普通格立即推进，M迁移及独立Base穿插

本节优先于第20节中让M迁移与12账户Base准入阻塞全部新M的顺序。先核对AER剩余420个新M格中普通9账户格数量，能沿用AER245-01至03原生产链（冻结旧M与已准入src N/PUBLIC）的格立即连续执行，补齐适用模型原首五基准。不能直接执行时，逐项给出实际阻挡的门和最小必需步骤，不把全部剩余格等同于12账户模型。M迁入src与独立Base准入为穿插工程，不阻塞已可执行的普通格；未上线候选与实际生产入口明确分列。

M全字段比较沿用N/PUBLIC迁移口径：生产者时钟与真实外钟分开，派生字段按原定义映射后完整比较；不因同类时钟或派生引用差异盲目重复测量，不豁免业务、金融或其他非金融字段。原38金融源码、经济/科学门、全部基准/计数/历史和技术续接规则保持。

守卫因外部进程STOP后，先核实相应外部进程（含子进程）已退出，再按原机制续跑。同一比较被外部进程打断超过两次时，保留诊断并交用户处理环境，不改守卫、不自行扩权或反复协调。每两小时诊断列明本时段新增闭合数、普通格是否实际在跑、尚欠工程步骤。仍无subagent、大产物直存NAS、一个main工作区、最多三个Python worker。修改前文档和状态保全于NAS ordinary9-priority-20261024，计数以状态JSON为准。

## 23. 2026-10-24 用户授权：十格批处理、批签署及流程门只记录

本节取代此前与之冲突的逐格准备/签署、首五才扩量及流程停机要求；目标仍为完成1704个新M格，129个证据阻塞留在3840分母、不算闭合。按lane＋执行模型＋cohort分组，每批10格，尾批按实际余数。Source/Pure、追加登记、运行时绑定和必要技术续接整批一次，不重复逐格准备。批内M/N由最多3个Python worker计算，每格机器核验完整NI、全部账表、审计、来源和PIT。不一致的格按原STOP保全、隔离，其他格继续；不得重算成功账户。

用户已授权批签署：每格生成真实经济摘要与异常清单；Root审阅全部摘要、处理全部异常，并完整复核1–2格。全批一次签署、一次record_deliveries、一次归档及回读，每格仍有独立经济结论，闭合与合格分列。中央登记保持Root串行、原CAS与并发保护；夹具中央须先走同链至所有下游，工程测试不写正式PUBLIC或获得进度。

门分类：正确性门继续阻断，包括来源准入、PIT、NI和全部账表字段一致、中央并发/CAS、不重算成功账户。速度与流程类门只记录、不停机：单格性能退化、1小时复盘停机、工程2小时时限、首五样本扩量条件；原基准、成功/失败/未知计数及历史不清零、不改写。原38金融源码、经济与科学门、路径身份规则和历史原件不变。迁入src的正确性验收、提速A/B要求仍按改动性质执行，不把工程成果记为金融闭合。

执行顺序：先补齐AER准备最齐的连续期普通组Source/Pure（结构分类157格，尚不等同于全部准入），跑通首批并报告实际每格平均外钟；然后period_fire为唯一工程重点，一次建立并推进FIRE批处理；股票和趋势最后，独立Base12等特殊格在大批后处理。外部进程触发原守卫，确认退出后自动从已成功阶段续跑，不整项重来；同批超过两次打断报告环境问题，不与其他agent对话协调或争抢测试资源。Root单人、单main、无subagent、NAS直存及tools/research零新增零修改继续执行。

每完成一批仅一行汇报：本批闭合格数、实际用时、累计闭合/剩余、异常数；每批提交里程碑，状态JSON只保留当前状态及原件引用且小于10KB。授权前文档、状态及普通格诊断已保全于NAS batch-pipeline-20261024/before-batch-*；不反写历史报告。

# Round5优化需求：全lane统一交付至少5个候选与100%经济复盘

状态：**开发与105项相关测试已完成，五lane独立实机验收进行中。** 最新授权要求每条lane各自开启subagent验收，研究结果及收益风险/复盘登记本文；不符合预期的事实与整改方案另写round6。此授权覆盖下文需求阶段“只做两lane完整研究”和“待审阅”的旧安排。每条lane每轮至少5个不同候选各完成同cohort比较，不能跨lane、控制组、费用/延迟情景或重复运行凑数。需求阶段原版已按SHA保全。

2026-09-19补充：用户明确方法论须覆盖全部lane。本版已检查注册表、公共入口、三类适配器和五条中央账本，将实际接入缺口并入本轮开发范围，并收窄重复文档、通用抽象和验证矩阵；不是只给AER、趋势加规则。新增核查与方案仍未等同于开发完成。

## 1. 背景与目标

期望使用方式仍是一句：“继续进行一轮xxx lane研究，寻找替代每日策略或最佳Base”。agent应自行接手、查历史、选题、预注册、回测、经济复盘和归档，并在一个候选失败后继续寻找方向，直到满足本轮交付要求。

round4解决了源码身份、旧方向约束误用、停止理由缺实际证据和入口过长等问题，却允许agent把一轮自行缩成“回答一个候选能否进入回测”。现有closeout只要求有范围、试验交付及反思，没有可比较回测数量和经济复盘覆盖率检查。因此，**遵守旧流程、归档成功，不等于满足用户的研究交付目标。**

本轮优化目标：

1. 每轮至少完成**5个不同候选策略**的可比较回测；这是交付下限，不是尝试上限、独立新机制配额或资源预算。
2. **所有已回测候选的经济复盘覆盖率100%**；不只复盘赚钱、通过门槛或用来凑5个的候选。
3. 未达到数量或复盘要求，agent继续本轮研究；不能以第一个候选失败、写完报告或完成归档结束任务。
4. 结果可以全部不具备替代资格；不降低科学门槛、不调参挽救旧失败、不改生产信号。
5. 报告、候选方案、代码、账户、日志和归档回执有清楚的归属与入口，中心仍可按lane/run/candidate找到原件。
6. 上述要求默认适用于`lanes/adapters.py::REGISTRY`内全部5条lane，正式trial及标准campaign均受同一任务交付检查。未来新增lane沿用该检查；各lane只保留资金、Base、交易模型、必要场景及科学资格差异，不复制5套工作流。

## 2. Round4重新评估：两条lane均未满足新明确的交付标准

| 任务 | 不同候选策略 | 可比较回测完成 | 经济复盘 | 本轮数量要求 | 判断 |
| --- | ---: | ---: | --- | --- | --- |
| AER217，下跌共振防御选择 | 1；另有必要控制和已有Base | 0 | 0个收益风险复盘；有1份目标门失败/停止原因复盘，不能代替经济复盘 | 0/5 | 不合格 |
| 趋势55，债券加入九资产绝对趋势 | 1；另有去趋势、父策略、现金控制及Base | 1；5角色×3路径形成15账户，不是15个候选 | 该候选已完成经济复盘，已回测覆盖率1/1 | 1/5 | 不合格，仍缺至少4个不同候选的完整比较 |

AER原代码根据实际24/4次目标干预停止，符合当时冻结规则，但没有收益账户；趋势完整比较后控制和功效失败，属于有效研究结果，但不能用其控制组或三压力路径凑数量。round4“R1—R4通过”只保留原工程验收含义，不再作为本轮交付充分的证据。原报告、错误、账户、账本及结束钟不改写；若后续补研究，应使用关联的新计划/任务，不重置旧任务。

依据：[round4逐策略与cohort补充](research-efficiency-round4-requirements.md)、[AER结果](../reports/research-5c3a1e2f406d49839becacaadd14c7f8/result.json)、[趋势复盘](../reports/research-86ca5b1d72634cc3b567c7958e6806ef/review.json)。

### 2.1 全lane覆盖核查：公共代码已接入，不等于都能完整接手

证据：[本次五lane代码与中心核查](../reports/research-efficiency-round5/audits/all-lanes-coverage.json)，绑定代码SHA和中心事件链。round1—round4公共计时、历史、session、归档和源码身份检查面向注册lane；最近完整自主研究验收实际只有AER、趋势。不能据此声称另外三条也已完成整轮验证。

| lane | 已有能力/现状 | 本轮必须补齐 |
| --- | --- | --- |
| 自适应ETF `adaptive_etf_rotation` | ETF适配器；中心active146，暂停，无pending/lease；有整轮实机证据 | 公共5候选/全复盘门，以及AER账户生成受资格门阻断的问题 |
| 趋势 `trend_following` | ETF适配器；中心active46，暂停，无pending/lease；有整轮实机证据 | 公共5候选/全复盘门；不因该lane现有完整账户就豁免数量要求 |
| 银行FIRE `bank_fire_cashflow` | 股票现金账户适配器、历史回测与提款复盘已有；中央持续账本0事件 | 基于既有证据接入正式合同/历史；同Base比较覆盖合同要求的提款、成本等路径，保留提款缺口、被迫卖出、准备金不足指标 |
| 股票 `equity_market_neutral` | 股票现金账户适配器、历史研究已有；中央持续账本0事件 | 接入合同/历史，核实真实Base；旧报告明确未认证同合同部署组合，不能将匹配控制改称部署Base，也不能按lane名称自行增设做空模型 |
| 非银金融配置 `financial_sector_tactical_allocation`（FSTA） | 独立权重账户、历史15项研究与复盘已有；中央持续账本0事件 | 接入原研究Base及历史；保留1亿元历史合同、原生账表/审计、14个账户角色与既定费用情景，不套ETF的5万元或固定账表名字 |

三条空账本**不等于没有历史**：中心published memory分别已有15条决策，原报告和回测仍在。初始化须继承真实旧记录及曝光，不能从“0次研究”重新起算。这里只证明未接入当前持续账本，未证明旧Base/数据已满足新轮全部执行条件；首次接入仍须核对原件。

还发现三处跨lane缺口：

- `runner._run_campaign`同样在目标干预少于12时直接中止、未生成账户，故回测/资格分离不能只改AER脚本。FSTA的来源覆盖、必要持仓等检查属于另一类数据/执行条件，不能一起移除。
- 标准campaign已有`plan/results/delivery-summary`与耗时事件，但未把候选结果接到session交付；`close_session`只追新trial，可能漏掉campaign候选。且campaign的`control`不天然等于真实Base。
- 持续执行`account_request/compute`固定`withdrawal=False`、只有普通/成本/延迟三情景；标准FIRE已有提款账户、FSTA已有更多角色。直接统一为三情景会漏掉lane必要结果，必须复用各自既有执行能力与清单。

## 3. 先固定计数与复盘口径

### 3.1 什么算一次可比较回测

一个**事前冻结、具有明确经济差异的候选策略**，完成本轮预登记的同cohort比较，并有可核验账户、Base/必要控制、指标和证据引用，计1次。至少满足：

- 数据和信息时间顺序通过适用历史研究准入；不能使用未来信息或把缺失行情填零。已准入的保留版本须标明其历史首发/部署限制。
- 候选、真实Base及必要控制使用同cohort、同资金/空仓起点及匹配执行条件；同轮优先统一主cohort，确需不同数据边界应在看结果前解释并冻结，不能事后截短到好看的区间。
- 预登记普通、成本及延迟等必要情景全部完成；AER目前仅normal/cost的开发账户不能冒称交付了T+2。若本次合同要求多个cohort，也须全部交付，但该候选仍只计1次。
- 适用交易模型的原生订单、持仓、现金、NAV及审计齐全，账户身份、日历、资金、输入来源匹配，指标能从冻结账户核对。按现有adapter的审计和字段语义核对；FSTA的`holdings/trade_ledger/daily_equity`不为迎合ETF表名而改造。
- 原资格判断分别保留，收益为负、落后Base、功效不足不妨碍它成为一个真实比较结果；数据/执行失败或必要部位未被实际实现则不能包装成有效比较。

**明确不计数**：Base、控制组、代表工程账户、费用/延迟情景、同一策略的更多cohort、重复运行、修复重试、只做目标检查、来源补录、单纯改名或无经济差异的参数邻域。旧账户的恢复/复用不自动成为新研究交付；仅允许在本轮同一预登记候选的中断恢复中按原身份续算，严格相同的Base可以复用。

“不同候选”不强制等于“全新独立机制”。有实质经济差异的variant可计数，但需引用父定义并说明差异。同一个核心定义跨重试、路径、名称只计一次；机器检查身份重复，经济差异由研究者说明并接受复核，不建设自动新颖性裁判。

### 3.2 什么算完成经济复盘

每个已回测候选应有一份可直接阅读、绑定实际账户和cohort的复盘，至少包括：

1. 策略名称、机制/父系、cohort、资金、角色、执行路径及实际完成范围。
2. 扣费收益、年化收益/波动、最大回撤、Sharpe及相对同路径Base和必要控制的差异。
3. 赚钱/亏钱的主要资产或信号贡献、持仓/现金/风险暴露、换手和费用；未实现必要部位或无成交时明确原因。
4. 表现好/差的阶段、最差窗口与风险集中；年度/滚动切片不能冒充独立重启cohort或样本外。
5. 对照是否支持经济假设，原干预/功效/风险及其他资格门的实际结论，数据/首发/容量等尚缺证据。
6. 保留/拒绝/继续的判断、确切失败边界和后续可行动作。无法计算的统计量必须给实际原因，不能整段用“N/A”代替已有账户的经济分析。

以上是全lane共同内容。FIRE按原合同增加提款履约/缺口、被迫卖出与现金储备分析；FSTA保留既有费用梯度、容量和集中度等适用分析；股票保留真实持仓、交易单位和风险暴露边界。各自复用已有字段，不把AER专用干预函数或ETF特定报告格式强加给其他lane。

复盘应沿用已有`financial_review`、趋势归因及固定评价结果，不要求新建统一报告系统。文件存在、几个非空字符串或“已归档”不能当作复盘通过。

### 3.3 成功结案条件

在现有session/result中派生以下计数，不维护第二份手填账本：

- `N`：不同候选中，已完成全部必要比较且证据核验通过的数量。
- `M`：本轮所有已形成回测经济结果的不同候选数量，含资格失败或最终未计入N者。
- `R`：上述M个候选中已完成经济复盘且证据齐全的数量。

**成功结案必须同时满足：N≥5、M>0、R=M，并且无待执行/lease/漏反思、全部结果归档回读通过。** 0/0不算100%；做了6个却只复盘5个仍失败。提出/筛掉/执行失败的候选另外列出，原记录不删、不事后移出清单美化完成率。

## 4. 优化方案与落点

### R5-1：把交付下限写入入口和closeout，禁止提前宣布完成

**现状问题**：`AGENTS.md`及公共skill允许agent自定一轮停止条件；`session.close_session`只检查有delivery和trial已对应交付。`tests/test_research_session.py`目前甚至验证“只有blocked筛查项也能成功closeout”。

**改哪里**：`AGENTS.md`、`.agents/skills/continuous-lane-research/SKILL.md`、趋势专用skill、`docs/research-efficiency-usage.md`；`src/quant_research/continuity/session.py`的`prepare_session/record_delivery/close_session`，必要的CLI参数传递与`tests/test_research_session.py`。

全lane接入还涉及`continuity/cli.py`、`central_ledger.py`及现有`ResearchLedger.create/import-history`调用处；标准批次涉及`src/quant_research/cli.py`、`runner.py::run_campaign`和`session.guard_campaign`。`lanes/adapters.py::REGISTRY`继续是唯一lane名单，不新增另一份能力注册表。

**具体怎么改**：

- 新普通研究session冻结用户要求的完成条件：至少5个不同候选、经济复盘全覆盖；`round_scope`负责选题/范围，不能降低这两个条件。
- 对全部注册lane执行同一默认条件，不用AER/趋势白名单；权威检查在session，AGENTS/skill只说明操作，lane skill只写差异。
- 对三个未初始化lane，沿用已有`research init`和历史导入：从中心目录、原合同/报告恢复Base角色、资金、执行和资格原件，核验后登记；参考现有`tools/trend_initialise.py`的流程，专用接入脚本放本轮工具目录，不复制它的趋势经济参数。初始化前先区分空账本、网络故障和权限错误，已有账本只能接手/修订，不能重建覆盖。没有证据的Base或资格字段列为明确缺口，不能用默认值伪造合同；恢复充分后才算该lane接入通过。
- 标准campaign运行前将既有冻结计划ref绑定本任务，结束/恢复时从该计划、`workload/delivery/result`及真实账户生成同一delivery引用。结案同时检查trial与campaign计划，漏报的失败/已回测候选都不能从分母消失；批次进程的`completed`仅表示该批执行完毕，不能代替研究session完成。机制控制未证明与合同Base等价时，必须补真实Base同cohort比较，才计入N。
- 复用已有delivery/result引用，关联稳定候选身份、正式trial、预登记cohort/角色/情景、账户manifest、指标和经济复盘引用。派生N/M/R并在交付及handoff摘要显示进度；不能只信调用者填写的数量、布尔值或Markdown标题。
- `close_session`先核对实际trial状态、计划与所有必要账户、审计和复盘证据，再核对N/M/R；不足时返回明确缺口，保持本轮可continue，不能写`completed`或结束任务钟。
- 不足5个时，失败候选按原定义结案，agent通过现有`converge/decide`回到选题，查历史、找其他数据可用方向、预注册并继续。不能围绕失败参数微调凑数，也不能让agent将当前研究自行改成`historical_diagnostic`来绕过要求。
- 已有5个但缺复盘时优先补已有账户分析，不重跑账户；有6个就复盘全部6个。
- 若中心/数据源等真实外部阻塞暂时无法继续，保存已归档进度及确切恢复条件，标明本轮未完成，不把阻塞归档包装成成功；恢复沿用同一任务。用户主动终止则记录未达标，不伪造5个结果。
- 兼容已有结束任务的历史回读；新规则适用于新协议下的研究，不重算或篡改round4旧完成事件。明确工程修复/只读历史整理任务不受经济交付配额约束，但不得由agent自行降级研究目标。

**验收**：0—4个不同候选拒绝成功结案；5个及以上且全复盘通过。重复、控制、压力、多cohort、修复重试不加数；遗漏任何已回测候选复盘均拒绝；跨任务恢复不清零。AER0/5和趋势1/5作为反例，不能再被相同逻辑判成功。五个lane名均走公共检查；campaign不能遗漏、重复登记不能加数。三个空账本的首次接入必须保留旧历史/曝光，Base不明、错误资金或未初始化不允许冒称“可完整研究”。

### R5-2：分开描述性回测完成与科学资格，保留原门槛

**现状问题**：`tools/aer_development_evaluation.py::evaluate`用`target_interventions_passed`决定是否生成账户，且经济指标/复盘也嵌在部分资格条件内部。AER217由此停在4次目标干预，既无描述性收益，也无经济复盘。标准campaign也有12次目标干预前置停止；持续执行路径则先完成账户，再评价资格，交付语义不一致。

**改哪里**：`tools/aer_development_evaluation.py`的`evaluate/financial_review`及其现有调用段、`runner.py::_run_campaign`的活动检查和结果；`src/quant_research/continuity/workflow.py`的研究分类/计数、必要的lane结果映射，`continuity/execution.py`沿用已有账户与比较接口；`tests/test_aer_development_gate.py`及受影响账户审计测试。不新建回测引擎。

**具体怎么改**：

- 为后续新计划明确冻结“描述性比较交付”协议，沿用原ledger登记、claim、账户审计及publication；不把账户执行伪装成工程fixture，也不借旧历史诊断白名单逃避研究登记。
- 将数据/信息时间顺序、账户合法性、资金和必要部位可实施性作为能否有效执行的前置检查；保留失败记录，不允许用非法账户凑数。
- 在上述条件可执行时，目标活动不足作为原资格结果保留，仍按新预登记协议完成固定cohort的描述性比较；指标与经济复盘在账户有效后生成，不再被功效是否通过挡住。
- AER复用`variants(execution)`和现有runner完成本轮声明的全部路径，不能把normal/cost两条写成含T+2。压力账户数量不是候选数量。
- 标准campaign也依据新冻结协议把活动不足记为资格失败，并在数据/执行准入后生成描述性账户和复盘；旧计划仍按原版本解释。全lane共同的是两类判断的边界，不是统一成“都要求12次”。
- FIRE及FSTA优先复用已有`account_jobs`、现金流/权重账户runner和审计，让公共session核对其冻结清单与交付结果；不能要求它们先改造成仅有三情景的ETF式provider。只有实际采用持续执行入口且出现遗漏时，才对该入口补最小场景/提款参数传递；提款标志必须进入账户身份，不能复用成无提款账户。资金从适用合同传入，FSTA原1亿元不改；不为此重写资本配置框架。
- **12次干预、功效、收益风险、时点、容量、未来确认及生产替代条件保持原值和含义**。描述性比较完成不等于通过开发准入或获得未来确认资格；功效不可估也必须如实报告。
- 旧plan/旧协议继续按原冻结身份解释，不能原地重跑AER217后覆盖原失败。实现获批后需要补验时，另立关联计划，保留原曝光并明确“事后描述性补验”。

**验收**：同样4次干预的合规可执行fixture能交付描述性账户/复盘，但资格仍失败；缺数据、泄漏、非法资本或审计失败仍不计入有效结果。确认次数不增、生产不变。完成回测后的收益为负或功效失败不阻止经济复盘和正确计数。

### R5-3：经济复盘与结果表成为硬交付，而非归档附言

**现状问题**：`workflow.reflection_pending`主要看observed/explanation/next_action等非空；这些足以描述一次筛查失败，却不能证明做过经济复盘。round4主文档还需用户追问才补逐策略/cohort表现。

**改哪里**：`session.record_delivery/close_session`、`workflow.py`相关派生计数、公共skill步骤7—8、现有AER `financial_review`、`tools/trend_review.py`、`tools/fsta_review.py`及`runner.py`已有household/比较结果的报告收尾段；相应session/工作流测试。只接现有结果和缺失引用，不重写各lane已有效的复盘公式。

**具体怎么改**：

- 保留现有trial反思，另外在同一result绑定经济复盘引用及对应账户/比较身份；前者不自动充当后者。
- 按第3.2节核查既有结果字段、真实证据引用和覆盖范围；只对已执行账户要求经济复盘，对未回测失败保留原因但不充数。内容质量由执行者核对和实机验收阅读，不建设自动经济评分模型。
- 每个候选报告包含同路径Base/控制比较表；本轮README汇总候选、cohort、路径完成、收益风险、资格、经济复盘及归档引用，直接展示N/5与R/M。
- 统计口径区分新回放、严格同条件Base复用、恢复和代表工程账户；不能把保存账户事件当成新策略数。只补实际决策需要的字段，不重写旧计时器或给过去日志补造时间。

**验收**：5个真实回测但只有4份经济复盘拒绝closeout；5份只有停止说明/空模板/错误账户引用也拒绝。完整复盘可依赖已归档账户生成，无需再次执行策略。普通、成本、延迟对比与原metrics逐项一致。

### R5-4：减少重复流程错误，用现有接口完成接手与收尾

**现状问题**：AER在direction后才发现冻结runtime不符，plan失败后又执行run；收尾误把session封装当正文。直接调用Python ledger还多次保存含整条lane历史的返回值。

**改哪里**：公共skill执行顺序、`continuity/cli.py`和`session.py`现有入口/返回摘要、未来研究driver的登记/运行/收尾段；已有preflight/session测试。

**具体怎么改**：选题计算/经济登记前使用既有preflight，发现版本差异先核对并在适用授权下走revise，不能自动接受。正式plan成功且可读取登记trial后才run；使用`load_session`取正文，复用delivery/closeout和返回ref。优先现有CLI的紧凑返回；确需Python调用时只保存必要trial/版本/引用，完整lane快照仅基线保留一次。冻结经济数据/provider身份仍按原SHA验证。

**验收**：错误发生前置且不产生依赖run的连锁KeyError；归档尾部失败复用已冻结账户恢复；默认输出简短，必要原证据没有丢失。不引入新SDK、通用重试器或另一状态机。

### R5-5：产物按任务和候选归属，清理与NAS归档分开验收

**实查范围**：round4父任务、两个子任务报告目录与cleanup保留目录，现有Git路径、中心登记及NAS包。见[目录与归档核查原件](../reports/research-efficiency-round5/audits/round4-layout.json)。本次未搬动历史产物。

| 位置/事实 | 核查结论 | round5处理 |
| --- | --- | --- |
| `reports/research-5c3…/`10文件；`reports/research-86ca…/`8文件，均有README和独立run归属 | 两研究没有混在一个目录；基本位置正确 | 保留原件。新轮有至少5个候选，需要候选子目录，避免全部plan/result并排 |
| `reports/research-efficiency-round4/`19个顶层文件，主要是JSON回执和旧AGENTS | 已归档，但缺该目录自身的阅读入口，需跳回docs找说明 | 未来工程报告根提供README，回执归receipts；round4只增导航/分类索引，冻结文件先原位保留 |
| 趋势工作证据分在`artifacts/round4-trend/`和`artifacts/research-sessions/<run>/`；AER大多在session目录 | 归属可恢复，但新接手者需知道专用别名 | 新操作性产物统一在已有session根；正式trial账户保留既有`continuous-research/<lane>/runs/...`，以ref关联，不复制一份账户树 |
| 本轮4个专用脚本（driver/provider/review）放在`tools/`根；Git现有696个tools文件全部平铺 | 可执行代码已合Git/NAS，但专用脚本和共享工具混杂；当前不宜继续平铺 | 新的一次研究脚本放`tools/research/<run_id>/`；有真实共享调用方的工具保持原共享位置。旧冻结脚本先保留入口索引，后续迁移单独验证引用 |
| AER session产物213文件、约132.3MB；`runtime-revision.json`约24.3MB并在支持包/回读目录各有副本，另有约23.7MB登记返回和23.4MB基线 | 多次保存完整历史账本造成体积与阅读负担；支持包/恢复副本本身有验证用途，并非都属于垃圾 | 后续只保留一份必要基线、版本/事件引用和trial摘要；恢复验收副本放readback区域，过关后按清理回执保留或撤销。原已冻结失败/快照不删改 |
| 趋势report内`review.json`约374.5KB，包含详细归因与账户引用 | 证据完整，但机器明细与人读报告混放；文件大小本身不是违规 | 新报告保留简洁summary/metrics与精确ref，详细机器复盘入artifacts；需要Git审阅的有限JSON可留候选目录，不设置武断大小阈值 |
| 本次重新核对7个NAS包、221个包成员全部SHA一致；两个task原Markdown各2个唯一文档可从中心找到 | 已做可靠归档；归档通过不能推出研究交付达标 | 沿用NAS内容寻址及MySQL目录，不把NAS对象改成按日期/名字的另一套存储 |
| 两round4 worktree已撤销登记，完整目录在D盘cleanup保留，main接手验证已有回执；旧round3仍被Base引用 | 本轮worktree清理有证据，但cleanup是保留区，不是最新报告入口 | 新轮沿用“归档回读→Git合入→引用检查→撤销登记→main接手核验”；实际仍依赖的旧目录不得直接删 |

上述体积是本地目录统计；NAS按SHA寻址，相同字节可复用，不能把本地副本合计当作新增NAS存储量。

**新产物目录约定（只创建实际用到的目录）**：

```text
docs/research-efficiency-round5-requirements.md   # 需求、实施进展和验收结论
reports/<run_id>/README.md                      # 本轮入口与N/5、R/M汇总
reports/<run_id>/candidates/<candidate_id>/
    plan.md                                    # 或引用已有冻结plan.json，不强制双份
    review.md                                  # 人读经济复盘、同cohort比较
    result.json                                # 仅缺少现成结果索引时创建，CSV按需
reports/<run_id>/receipts/                      # task结案、归档回读、清理等回执
tools/research/<run_id>/                        # 此轮专用driver/provider/review脚本
artifacts/research-sessions/<run_id>/           # 现有session、时钟与操作性产物
    history/                                   # 查询及必要原文引用
    candidates/<candidate_id>/                  # 输入核查、目标、机器复盘等
    readback/                                  # 临时恢复验证，与最终产物分开
artifacts/continuous-research/<lane>/runs/<trial>/<attempt>/
                                               # 沿用现有正式账户位置；报告仅引用
```

**改哪里/怎么改**：公共skill、`docs/research-efficiency-usage.md`、`docs/README.md`的目录约定；`session`返回已有task根和report根供driver使用；`continuity/documents.py::collect_documents`继续递归收集任务Markdown，并在结案核对本任务产物清单，不做全仓扫描。新脚本显式使用workspace/传入引用，不能依赖固定`__file__.parents`层数；冻结provider依赖继续用已有映射。JSON/CSV/代码/机器复盘通过现有result/evidence_refs进入bundle，不能误以为自动收集Markdown就包含所有代码和账户。

单次计划与单次报告有各自冻结身份；同一个候选目录也不能覆盖旧attempt。迁移旧文件前先列引用并验SHA，新增位置与旧身份关联；有活跃依赖时保留兼容入口或经过同字节投影核验。**本轮不批量搬迁696个tools文件，不重命名冻结报告，不重建NAS布局。** 最少先给round4补阅读索引，round5新文件按规则落地。

**验收**：从本轮README可到每个候选及全部回执；从中心lane/run及候选引用可取得同一原件；不依赖被撤销worktree读取代码/账户。新研究不在docs堆逐步方案，不在tools根新增一次性脚本，不把临时readback混作最终证据。

## 5. 实施顺序与相称验证（已按最新授权更新）

1. 冻结新完成条件、候选身份及可比较结果协议；更新与“任意小范围即可结案”冲突的入口说明，保留旧版本。
2. 先实现全lane session计数与closeout硬检查、campaign结果接入，再补三个空账本的合同/历史接入和AER/标准campaign的描述性比较；复用既有runner、对照和归档，不开第二套管线。Base证据缺口单列解决，不以默认合同冒充完成。
3. 落地新目录和报告入口，补round4导航。历史文件只有有明确收益且引用安全时才局部整理，禁止借整理做全仓重构。
4. 针对性测试：不足5个拒绝；重复/控制/情景/cohort不加数；第五个仅部分路径完成不加数；有6个只复盘5个拒绝；伪复盘/错账户引用拒绝；资格失败但合规描述性账户与复盘可交付；非法数据/执行失败不计数；归档尾部恢复不重复回放；旧回执只读兼容。保留/更新旧AER零干预测试以区分旧协议与新描述性协议，不能简单删除旧失败。
5. 全lane验证分两层：同一组轻量session门槛测试用注册表5个lane参数化；复杂失败组合只在公共逻辑测一次，不做“5 lane×全部失败×全部情景”的笛卡尔积。另对股票/FIRE/FSTA逐条核验首次接手、历史/Base/资金和必要账户清单，并各做一份原生模型的代表交付（回放/复用、审计、复盘、归档、恢复）；FIRE覆盖提款、FSTA覆盖自身账表和角色。优先复用仍有效的冻结证据，只补被本次修改影响的回放。工程代表不计入新研究的5个候选。
6. 按2026-09-19最新授权，5条lane各由subagent按研究目标开启**新完整轮次**，不给候选或答案，各至少5个不同候选、全部经济复盘。这至少是25个候选比较，不是25个账户。普通日常研究仍单agent；本次5lane实机验收是用户明确要求，取代原两lane验收建议。受共享中央状态约束，同一lane只保留一个研究执行者。
7. 主任务逐项检查预注册、同cohort比较、数量去重、复盘内容、资格边界、NAS/MySQL回读与目录归属；可修复的工程问题修复后续做，不能将候选失败当整轮结束。只有公共检查、三条接入与代表交付、五lane真实整轮交付均达标，且归档/合入/清理完成，才能宣布全部通过。真实输入或Base证据缺口导致未达标时，准确保留研究产物、计数和恢复条件，纳入Round6整改文档，不能冒充成功。

## 6. 不做的扩展与审阅要点

不新增数据库、调度器、自动策略评分器、强制多agent复核或通用归档框架；不以候选数量要求恢复资源上限，不预设只能尝试5个；不把工程测试数、账户数、归档数或“没有漏反思”替代研究交付；不改生产。

### 6.1 适度工程复核：保留必要缺口，收窄做法

| 容易扩大工程量的做法 | 本版决定 |
| --- | --- |
| 给5条lane各复制一套规则、skill或配置，另造能力注册表 | session维护一套完成条件，REGISTRY沿用；专用规则只保留真实差异，公共skill引用一次。三个缺失合同按现有机制接入，不另建自动初始化框架 |
| 为统一交付重写各lane回测、账表和报告 | session读既有冻结计划、账户审计和结果ref；只补缺失的Base/必要场景/复盘引用，沿用FIRE/FSTA原生执行和分析 |
| 自动理解经济文字，判定策略新颖性或复盘是否高质量 | 程序核对身份、数值、必填内容及证据覆盖；研究者解释机制与盈亏，实机验收阅读内容。不训练/调用另一评分agent |
| 每个候选强制生成plan.md、plan.json、多份result和CSV | 已有正式计划/结果直接引用，只补一份易读复盘；目录按实际产物创建，不为空模板建文件 |
| 为全lane覆盖重跑全部历史或复制完整测试矩阵 | 公共逻辑一次充分测试＋5lane轻量接入＋不同执行模型代表验证；本次按用户最新明确要求增加为5lane真实研究subagent，日常流程不强制多agent |
| 趁机搬迁全部旧脚本、重建NAS或增加后台续跑服务 | 新产物归位、旧产物补导航；沿用现有continue/恢复。真实阻塞保存未完成进度，不新增调度器 |

5候选检查、100%复盘、三条缺失接入、真实Base/资金/提款/账户审计、归档恢复属于已证实的交付正确性要求，不能以“避免过度工程”为由省略。每项新增层次/文件必须对应上述现有缺口；能复用已验证结果的地方不新增一次计算。

本次请审阅四个设计决定：

- **已确认要求的落地**：至少5个不同候选，每个完整比较；所有已回测候选经济复盘100%，不足就继续找方向。
- **回测与资格分离的方案**：适用研究数据和执行检查通过后可交付描述性回测；原12次干预、功效等仍限制晋级。旧冻结计划不追认，不因为必须凑5个而伪造证据。
- **归档整理范围**：round5新产物按任务/候选归类，round4先补导航；旧冻结原件/绝对路径依赖按实证处理，不做全仓搬迁。
- **全lane覆盖**：公共交付规则对5条lane统一；补三条中央合同/历史接入及campaign、FIRE/FSTA实际差异。执行与资格按各自证据保留，验证按共享规则和原生模型分层，不靠多跑研究堆覆盖率。

## 7. 本次需求阶段进展

| 阶段 | 已完成 | 未执行 |
| --- | --- | --- |
| 用户需求澄清 | 明确5个不同候选，Base/控制/压力/重复不计数；100%经济复盘 | 尚未修改运行时完成条件 |
| 代码核对 | 定位session closeout数量缺口、浅层reflection检查、AER目标门前置及指标/复盘条件耦合 | 未改公共实现/冻结科学合同 |
| 目录与归档核对 | 六处报告/产物位置、tools平铺、重复大快照及7包221成员回读；审计原件独立保存 | 未搬迁/删除历史目录、未重跑账户 |
| 方案交付 | 本文给出背景、目标、口径、逐项文件改法及验收；以proposal身份归档 | 等待用户审阅后另行授权开发/实机验收 |
| 全lane及适度工程补查 | 实查5条注册lane、3类适配器、中心账本/历史；补入3条空账本、campaign计数/真实Base、活动前置门、FIRE提款和FSTA角色/资金缺口；收窄重复文件与测试矩阵 | 本次未初始化lane、改运行代码、运行新回测或派发agent；补充项进入round5开发及验收范围 |

需求版本、入口旧字节、目录审计及NAS/MySQL回读见[需求阶段归档回执](../reports/research-efficiency-round5/receipts/proposal-archive.json)。这是方案交付回执，不是round5实现或经济研究验收通过的回执。

全lane补充版及上一版原字节保全见[补充版归档回执](../reports/research-efficiency-round5/receipts/all-lanes-proposal-archive.json)。初版归档回执保持原样；本版代码覆盖核查不等于已完成五lane研究验证。

## 8. 已授权实施与五lane验收进展

2026-09-19最新授权：按Round5开发、测试，**5条lane各自独立subagent真实研究验收**；每轮达到5候选/100%复盘才算合格。外部证据或执行条件导致不能完成时，保留全部已执行结果与准确缺口，不伪造完成；未达项写Round6整改文档。普通后续研究仍默认单agent。本次不更改生产或放宽原科学资格。

| 阶段 | 已观察事实 | 下一步/未完成 |
| --- | --- | --- |
| 开始与保全 | 起点23dfd4f，6份当前规范/需求原字节保全，见[入口回执](../reports/research-efficiency-round5/receipts/implementation-entry.json)；新研究尚未运行 | 实现共享交付与lane差异 |
| AER局部实现 | 合入a08627e；正式冻结描述协议与工具依赖，低活动合规fixture完成9账户及6组比较，原功效资格失败；20项针对性测试通过，首次4项失败及修复保留于[开发报告](../reports/research-efficiency-round5-aer-implementation/README.md) | 与公共比较登记及人读经济复盘联测 |
| 公共交付开发 | 新任务冻结5候选/全复盘条件；真实账户在执行前登记，经济复盘绑定账户/指标/报告；旧“筛查项可完成”的测试按新要求改为拒绝结案 | 完成campaign原生交付及恢复，组合验证后才能派发真实验收 |
| 独立代码审查 | 发现多cohort按任一成功计数、交叉身份归属、campaign未接通、账户完整性和NAS路径问题；已修多cohort聚合、冲突拒绝、原评价manifest绑定和Markdown哈希路径识别 | 补对应反例测试、完成原生campaign及异目录恢复；未声称审查已全通过 |
| 三lane接入准备 | FIRE/股票/FSTA中央仍0事件，旧研究各15决策；FIRE存在旧部署Base，FSTA为修复研究Base，股票旧控制不等于Base。接入子任务正核对精确原件与草案，未写中央合同 | 核实provider/准入/资格与执行边界，保留缺口 |
| 公共/AER联测 | 公共session与真实账户测试24项通过；新增AER公共登记联测通过，低活动得到N=1/M=1，补人读复盘后R=1，资格仍失败。联测曾因fixture合同修订使旧方向失效而失败，改为新方向登记；不是经济试验失败 | 最终组合测试待campaign接入合并后执行 |
| 三lane原件回读 | 合入0b38677；33项相关测试通过，16份中央文档、2个NAS包、4个FIRE账户、14个FSTA账户回读核验。FSTA provider成功；FIRE重复权益及2019—2021覆盖阻断，股票无认证Base | FSTA最小补充真实research Base角色；其他缺口保留独立实机验收与Round6依据，未伪造初始化 |
| 重试边界检查 | 实际fixture首个候选账户落地后注入transient失败，第二次合法token的新目录被原comparison登记拒绝，问题可复现 | 补attempt定位和同冻结cohort恢复；旧失败/账户仍须复盘，多cohort不能被重试语义豁免 |
| FSTA现金数值边界 | 1亿元、10bps、满仓输入产生-1.4901161193847656e-08元舍入差。134eb36只对会触发原约束失败且位于浮点舍入上界内的买入略减成交数量，原现金容差/借款限制不变；2项边界测试及6项FSTA迁移测试通过 | 原14角色满仓campaign回归待完成；70%仓位接线测试不能替代该边界验收 |
| 原生campaign完成 | 合入5c2ac78/4019ea7；真实Base准备/等价证明、FIRE提款、FSTA原生角色、描述性比较与归档恢复接通。固定组合77项通过，最终加强原生测试13项通过；FSTA已恢复1亿元100%仓位，14原生角色+5Base路径通过 | 正式跨attempt与接入补丁合并后组合验证 |
| 正式重试与迁移 | 同token不能另开账户根；合法新token或同合同显式repair可补齐原比较，各次账户都须复盘，改变cohort不能抹去旧缺口。第一轮最终组合103项通过；独立审查随后发现跨workspace相对评价路径与多次中断账户恢复遗漏，已补实际回归 | 最终受影响组合重跑，不以先前通过数字替代最终源码验证 |
| EMN独立实机验收 | 中央为空且有15项旧关闭决策；完整行情核验后，旧EMN42的500标的有213个非主板缺当前快照，50目标/12槽及交易单位不兼容。v2重复权益异常保留；父任务已验证仓库原有v3可正常构造股票adapter | **未通过，N/M/R=0/0/0。** 需有原件支持的研究Base及完整来源/执行桥；research_base已支持，不能仅因无部署权限或旧短窗而阻断。详见[报告](../reports/round5-emn-acceptance-20260919/README.md)和[整合Round6](research-efficiency-round6-requirements.md) |
| FSTA角色及资格核对 | 合入7d65570；新增research_base及历史/合同草案，原15项曝光保留。复核发现资格桥将first_vintage推断为全lane硬门，原POLICY不支持，已删除该新增推断；具体候选仍核对自身PIT来源限制 | 最终main重生成并初始化合同；1亿元原生模型保持研究用途，不能自动取得确认/部署资格 |

实施初次观测日志使用不受支持的`known_gap`事件名称被拒，任务开始钟已创建；未重开时钟。建钟前读取/环境准备时间保持未知，此工程观察错误没有产生经济试验、账户或预算扣账。

以下保留各阶段当时的观测；后续更正和真实策略结果追加于第8.1节以后。工程fixture始终不计新候选。

2026-09-19最终实施组合验证：14个相关测试文件共**105 passed，96.63秒**，覆盖新任务5lane门槛、AER描述性协议、原生campaign、真实Base、正式retry/repair、多cohort、所有attempt复盘、退休目录恢复、换workspace后继续新trial、旧publication恢复、FSTA资格角色和现金舍入。该数字不包含任何真实市场候选；五lane实机验收仍单独判定。

### 8.1 实机验收派发与接手

真实验收从`8d32021`创建五个独立worktree，资金、旧历史与资格按各自合同保留。下表是过程状态，不是最终研究验收表。

| lane | 实际责任subagent / worktree | 已观察进展 |
| --- | --- | --- |
| AER | `/root/round5_aer_implementation`；`quant-research-r5-acceptance-aer` | 已创建`research-29693e0b47e345f1996b9d23d489f48f`；先修订同一mandate的运行时身份，565份既有行情SHA核验，代表交付进行中 |
| FIRE | `/root/round5_fire_acceptance`；`quant-research-r5-acceptance-fire` | 中央空账本实测；发现原50,000元无法满足必需债券部位的交易单位要求，正在独立固定阻塞证据 |
| 股票 | `/root/round5_emn_acceptance`；`quant-research-r5-acceptance-emn` | 中央空账本实测；旧EMN42研究Base可查，但213只非主板缺当前快照，另有重复权益与50持仓/12槽冲突，正在固定证据 |
| 趋势 | `/root/round5_aer_implementation/read_only_delivery_review`；`quant-research-r5-acceptance-trend` | 已启动`research-e95c0f500c7c4071bcb04c102fc1939e`，10万元、原部署Base及5/100%条件保持 |
| FSTA | `/root/round3_acceptance`；`quant-research-r5-acceptance-fsta` | 已启动`research-8ef0d833e7d749808dce7ce10e0007a9`，原1亿元研究Base合同和15项旧决策保持，未重复init |

FSTA初始化[回执](../reports/research-efficiency-round5/receipts/fsta-init.json)：seq2，research_base身份，旧曝光/未知历史用量继续保留，`history_complete=false`不强行改真，确认0且无lease；稳定输入在main的`artifacts/research-inputs/round5/fsta`，不依赖开发worktree。初始化与研究候选回测分开计数。

过程纠错：最初嵌套FIRE/股票agent没有出现在工具的agent清单中，对其路径发送消息也返回`not found`，父任务据此重派；后收到嵌套agent消息与同工作区新文件，确认实际发生重复只读验收。已冻结两份证据并指定上述可协调agent统一整合，暂停并发提交；没有把重复探针计为候选或重写中央经济账本。后续派发以实际工作区回执及父子消息核对，不能只凭一方口头派发声明或不完整清单。

**后续事实更正**：暂停协调通知到达前，嵌套FIRE实际执行了init/import-history并创建`research-45483c7bfbbf429a84db1d2fe63ee8b1`。因此前述“只读、中央空账本”仅适用于较早独立探针时点，不能作为末态。尚无trial/候选账户/收益；其provider.prepare通过不代表真实Base preflight通过。父任务已保留初始化失败，设置`waiting_data`并关闭原history_reading阶段，未删除历史、重置时钟或标记研究完成，见[纠错回执](../reports/research-efficiency-round5/receipts/fire-onboarding-block.json)。这个未完成研究任务不获得成功closeout；Base入口修复后仍须补足5候选及全部复盘。

### 8.2 已产生的真实研究进展（最终数值以逐候选归档复核为准）

AER首个候选“加速度选择”已完成9个账户并获公共交付N/M/R=1/1/1；普通路径年化-3.721%，同cohort Base +0.624%，匹配控制-3.430%，四项原功效均失败。该结果证明“可执行描述性回测与晋级资格分开”已用于真实研究，但1/5仍不合格，agent继续后续候选。完整cohort、波动、回撤、费用归因与后续候选会在各自报告交付后统一追加，当前不以不完整快报充作最终经济复盘表。


### 8.3 FIRE与股票验收结论及工程归档

| lane | 正式候选 / 完整比较 / 已回测 / 经济复盘 | 收益风险与cohort | 结论 |
| --- | --- | --- | --- |
| FIRE | 0 / 0 / 0 / 0；另有5个未预登记财务特征草案，均不计候选 | 未生成新账户，收益、波动、回撤未计算；原2019—2025及2022—2025 Base准入均有整手失败证据 | 未达5/100%。原50,000元/8%储备与两国债整手门冲突；不得自行增资或豁免。误初始化记录保留，中央waiting_data且无trial/lease。见[报告](../reports/round5-fire-acceptance/README.md) |
| 股票 | 0 / 0 / 0 / 0 | 未生成新账户，收益风险未计算。旧EMN42的2024-03-26—2026-04-21账户仅作历史参照，不算本轮 | 未达5/100%。真实Base输入与原执行模型尚未完整恢复；213只非主板、50目标/12槽等缺口保留。见[报告](../reports/round5-emn-acceptance-20260919/README.md) |

两lane均因全候选共用Base入口失败而未完成，不是某个策略亏损后停止；0/0复盘不称100%。FIRE原四个Base账户的现金/来源审计通过、必需持仓审计失败分开记录，不能借旧审计passed放行。源v3已解决的权益裁决不再列为待重做工程。

工程实施72份材料、两开发worktree历史版本23/51份材料已NAS/MySQL回读；两个开发目录已完整移至`D:/quant-research-cleanup/20260919/round5/development`并撤销worktree登记，branch保留。当前五条中央mandate无这两个退休目录依赖，旧round3目录仍被Base引用而保留。见[实施归档](../reports/research-efficiency-round5/receipts/implementation-archive.json)、[开发原版](../reports/research-efficiency-round5/receipts/dev-worktree-archives.json)、[清理回执](../reports/research-efficiency-round5/receipts/dev-worktree-cleanup.json)。FIRE验收89份原件/失败/代码草案已回读，股票原验收17份工作证据与4份报告已回读；父任务最终修订另行保全，不覆盖旧版本。剩余研究worktree待有效产物归档并核对可恢复后再清理。

整改统一进入[Round6优化文档](research-efficiency-round6-requirements.md)：真实Base执行检查、FIRE实施合同及桥、股票Base恢复、适用来源修订和单责任者验收；不新增调度系统、数据库或自动经济评分器。
